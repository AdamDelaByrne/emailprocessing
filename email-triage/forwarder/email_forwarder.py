"""
SSO referral forwarder.

Forwards a student's original email from a lecturer's / Advisor of Studies'
mailbox to the Student Support Officer (SSO), *as that member of staff*, once
they have approved the referral the triage system recommended.

How it authenticates
--------------------
1. The Outlook add-in signs the member of staff in with their university SSO
   (Nested App Authentication) and requests an access token for this API
   (scope ``api://<OUTLOOK_CLIENT_ID>/access_as_user``).
2. The add-in calls ``POST /referrals`` with that token as a Bearer token.
3. This service validates the token (signature, issuer, audience, tenant,
   scope), then exchanges it via the OAuth 2.0 On-Behalf-Of (OBO) flow for a
   Microsoft Graph token carrying the user's *delegated* Mail.Send permission.
4. It calls ``POST /me/messages/{id}/forward``. The forward is sent from the
   lecturer's own address and is saved in their Sent Items.

The service therefore holds no standing right to send mail as anyone: it can
only act while a signed-in member of staff is asking it to.

Environment variables
---------------------
    OUTLOOK_TENANT_ID          University Entra tenant ID
    OUTLOOK_CLIENT_ID          This API's app registration (client) ID
    Credential, either (preferred) a certificate:
      OUTLOOK_CERT_THUMBPRINT  SHA-1 thumbprint of the uploaded certificate
      OUTLOOK_CERT_KEY_FILE    PEM file holding its private key (Docker secret)
    or a client secret:
      OUTLOOK_CLIENT_SECRET    secret value, or OUTLOOK_CLIENT_SECRET_FILE
    SUPPORT_OFFICER_ADDRESS    SSO (shared) mailbox that referrals go to
    API_APP_ID_URI             optional, default api://<OUTLOOK_CLIENT_ID>
    REQUIRED_SCOPE             optional, default access_as_user
    ALLOWED_ORIGINS            optional, comma-separated CORS origins (the
                               add-in's host, e.g. https://addin.example.ac.uk)

App registration (set up by the tenant admins)
----------------------------------------------
* Expose an API: Application ID URI api://<client-id>, scope access_as_user.
* Manifest: api.requestedAccessTokenVersion = 2 (this service expects v2
  tokens).
* API permissions: Microsoft Graph, *delegated* Mail.Send, admin consent
  granted for the tenant.
* Certificates & secrets: upload a certificate (or create a secret).
* Enterprise application: "Assignment required" = Yes, assigned to the
  lecturers / Advisors of Studies group, so nobody else can get a token.
* The add-in's own (SPA) registration requests api://<client-id>/access_as_user.

Endpoints
---------
    GET  /            health check
    POST /referrals   forward a message to the SSO on the caller's behalf
"""
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

import jwt
import msal
import requests
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

load_dotenv()

# Uvicorn configures this logger, so messages appear in the container logs.
logger = logging.getLogger("uvicorn.error")

GRAPH_URL = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPES = ["https://graph.microsoft.com/Mail.Send"]

# Retry Graph throttling / transient errors a few times, honouring Retry-After.
GRAPH_RETRY_STATUSES = {429, 503, 504}
GRAPH_MAX_ATTEMPTS = 3
GRAPH_MAX_RETRY_WAIT = 10  # seconds


def _read_secret(name):
    """Read NAME_FILE (Docker secret) if set, otherwise the NAME env var."""
    secret_file = os.getenv(f"{name}_FILE")

    if secret_file:
        with open(secret_file, encoding="utf-8") as f:
            return f.read().strip()

    return os.getenv(name, "")


TENANT_ID = os.getenv("OUTLOOK_TENANT_ID", "")
CLIENT_ID = os.getenv("OUTLOOK_CLIENT_ID", "")
CERT_THUMBPRINT = os.getenv("OUTLOOK_CERT_THUMBPRINT", "")
CERT_KEY_FILE = os.getenv("OUTLOOK_CERT_KEY_FILE", "")
CLIENT_SECRET = _read_secret("OUTLOOK_CLIENT_SECRET")
SUPPORT_OFFICER_ADDRESS = os.getenv("SUPPORT_OFFICER_ADDRESS", "")
API_APP_ID_URI = os.getenv("API_APP_ID_URI") or f"api://{CLIENT_ID}"
REQUIRED_SCOPE = os.getenv("REQUIRED_SCOPE", "access_as_user")
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

_missing = [
    name for name, value in {
        "OUTLOOK_TENANT_ID": TENANT_ID,
        "OUTLOOK_CLIENT_ID": CLIENT_ID,
        "OUTLOOK_CERT_THUMBPRINT + OUTLOOK_CERT_KEY_FILE "
        "(or OUTLOOK_CLIENT_SECRET / OUTLOOK_CLIENT_SECRET_FILE)":
            (CERT_THUMBPRINT and CERT_KEY_FILE) or CLIENT_SECRET,
        "SUPPORT_OFFICER_ADDRESS": SUPPORT_OFFICER_ADDRESS
    }.items()
    if not value
]

if _missing:
    raise RuntimeError(
        f"Missing environment variable(s): {', '.join(_missing)}"
    )

AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
TOKEN_ISSUER = f"{AUTHORITY}/v2.0"
JWKS_URL = f"{AUTHORITY}/discovery/v2.0/keys"
# v2 access tokens carry the client ID as "aud"; accept the App ID URI too.
TOKEN_AUDIENCES = [CLIENT_ID, API_APP_ID_URI]


def _client_credential():
    """Prefer a certificate; fall back to a client secret."""
    if CERT_THUMBPRINT and CERT_KEY_FILE:
        with open(CERT_KEY_FILE, encoding="utf-8") as f:
            return {"private_key": f.read(), "thumbprint": CERT_THUMBPRINT}

    return CLIENT_SECRET


class GraphAuthError(RuntimeError):
    """Raised when this service cannot authenticate to Microsoft Entra."""


# Both are created on first use (at startup, in lifespan): MSAL contacts the
# authority when it is constructed, and the JWKS client fetches signing keys.
_msal_app = None
_jwks_client = None


def get_msal_app():
    global _msal_app

    if _msal_app is None:
        try:
            _msal_app = msal.ConfidentialClientApplication(
                CLIENT_ID,
                authority=AUTHORITY,
                client_credential=_client_credential()
            )
        except ValueError as exc:  # e.g. tenant not found
            raise GraphAuthError(str(exc)) from exc

    return _msal_app


def get_jwks_client():
    global _jwks_client

    if _jwks_client is None:
        # Caches the key set and refetches it when it sees an unknown key ID,
        # so Entra's routine key rotation needs no restart.
        _jwks_client = jwt.PyJWKClient(JWKS_URL, cache_keys=True)

    return _jwks_client


def verify_app_credential():
    """Fail fast at boot if the certificate / secret is wrong.

    OBO can't be exercised without a user, so request an app-only token
    instead: Entra issues one (with no roles) only if the credential is valid.
    """
    result = get_msal_app().acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    ) or {}

    if "access_token" not in result:
        raise GraphAuthError(
            f"{result.get('error', 'unknown_error')}: "
            f"{result.get('error_description', 'Microsoft sign-in failed')}"
        )


@asynccontextmanager
async def lifespan(_app):
    verify_app_credential()
    get_jwks_client().get_jwk_set()
    logger.info(
        "Forwarder ready: app %s, tenant %s, referrals go to %s",
        CLIENT_ID,
        TENANT_ID,
        SUPPORT_OFFICER_ADDRESS
    )
    yield


app = FastAPI(
    title="SSO Referral Forwarder API",
    description=(
        "Forwards a student's email to the Student Support Officer on behalf "
        "of the signed-in lecturer / Advisor of Studies"
    ),
    version="0.3.0",
    lifespan=lifespan
)

if ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["POST"],
        allow_headers=["Authorization", "Content-Type"]
    )


# ---------------------------------------------------------------- caller auth

_bearer = HTTPBearer(auto_error=False)


class Caller(BaseModel):
    oid: str
    username: str
    name: str
    token: str  # the raw access token, needed as the OBO user assertion


def _unauthorised(detail):
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"}
    )


def get_caller(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)
):
    """Validate the add-in's access token for this API."""
    if credentials is None:
        raise _unauthorised("Missing bearer token")

    token = credentials.credentials

    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=TOKEN_AUDIENCES,
            issuer=TOKEN_ISSUER,
            options={"require": ["exp", "iat", "aud", "iss", "oid", "tid"]}
        )
    except jwt.PyJWKClientError as exc:
        logger.warning("Could not get token signing key: %s", exc)
        raise _unauthorised("Invalid token")
    except jwt.InvalidTokenError as exc:
        raise _unauthorised(f"Invalid token: {exc}")

    if claims["tid"] != TENANT_ID:
        raise _unauthorised("Token is from another tenant")

    # Delegated tokens carry "scp"; app-only tokens don't and are rejected,
    # because there must be a real member of staff behind every referral.
    if REQUIRED_SCOPE not in claims.get("scp", "").split():
        raise HTTPException(
            status_code=403,
            detail=f"Token lacks the '{REQUIRED_SCOPE}' scope"
        )

    username = claims.get("preferred_username", "")

    return Caller(
        oid=claims["oid"],
        username=username,
        name=claims.get("name") or username or "A member of staff",
        token=token
    )


def get_graph_token_for(caller):
    """Exchange the caller's token for a delegated Graph token (OBO)."""
    try:
        result = get_msal_app().acquire_token_on_behalf_of(
            user_assertion=caller.token,
            scopes=GRAPH_SCOPES
        ) or {}
    except (GraphAuthError, requests.RequestException) as exc:
        logger.error("OBO token request failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Could not reach Microsoft sign-in"
        )

    if "access_token" in result:
        return result["access_token"]

    error = result.get("error", "unknown_error")
    logger.warning(
        "OBO failed for user %s: %s %s",
        caller.oid,
        error,
        result.get("error_description", "")
    )

    # Consent missing, MFA / Conditional Access step-up, etc. The add-in has
    # to sign the user in again, passing "claims" (if any) to MSAL.js.
    if error in ("invalid_grant", "interaction_required", "consent_required"):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "interaction_required",
                "suberror": result.get("suberror"),
                "claims": result.get("claims")
            }
        )

    raise HTTPException(
        status_code=502,
        detail="Microsoft sign-in rejected the token exchange"
    )


# ------------------------------------------------------------------- referral


class ReferralRequest(BaseModel):
    message_id: str = Field(
        min_length=1,
        max_length=512,
        description="Immutable Graph ID of the student's email, as stored "
                    "by the ingestor (Prefer: IdType=\"ImmutableId\")"
    )
    triage_id: Optional[str] = Field(
        None,
        max_length=128,
        description="ID of the triage result, linking this to the audit log"
    )
    note: Optional[str] = Field(
        None,
        max_length=2000,
        description="Optional note from the lecturer to the SSO"
    )


def build_comment(caller, note):
    lines = [
        f"{caller.name} ({caller.username}) is referring this student's "
        "email to Student Support.",
        "",
        "It was flagged by the automated student wellbeing triage system, "
        f"and {caller.name} reviewed it before forwarding.",
    ]

    if note and note.strip():
        lines += ["", f"Note from {caller.name}:", note.strip()]

    return "\n".join(lines)


def forward_message(graph_token, message_id, comment):
    url = f"{GRAPH_URL}/me/messages/{quote(message_id, safe='')}/forward"
    headers = {
        "Authorization": f"Bearer {graph_token}",
        "Content-Type": "application/json",
        # The ingestor stores immutable IDs, which survive the lecturer moving
        # the email between folders; tell Graph that's what we're sending.
        "Prefer": 'IdType="ImmutableId"'
    }
    body = {
        "comment": comment,
        "toRecipients": [
            {"emailAddress": {"address": SUPPORT_OFFICER_ADDRESS}}
        ]
    }

    for attempt in range(1, GRAPH_MAX_ATTEMPTS + 1):
        try:
            response = requests.post(url, headers=headers, json=body, timeout=30)
        except requests.RequestException as exc:
            logger.error("Graph forward request failed: %s", exc)
            raise HTTPException(
                status_code=503,
                detail="Could not reach Microsoft Graph"
            )

        if (
            response.status_code not in GRAPH_RETRY_STATUSES
            or attempt == GRAPH_MAX_ATTEMPTS
        ):
            break

        try:
            wait = int(response.headers.get("Retry-After", "2"))
        except ValueError:
            wait = 2
        time.sleep(min(max(wait, 1), GRAPH_MAX_RETRY_WAIT))

    # Graph returns 202 Accepted with an empty body on success.
    if response.status_code == 202:
        return

    try:
        graph_error = response.json().get("error", {})
    except ValueError:
        graph_error = {}

    code = graph_error.get("code", "unknown")
    logger.warning(
        "Graph forward failed: HTTP %s %s", response.status_code, code
    )

    if response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="That email was not found in your mailbox"
        )

    if response.status_code in (400, 403):
        raise HTTPException(
            status_code=response.status_code,
            detail={"graph_error": code, "message": graph_error.get("message")}
        )

    raise HTTPException(
        status_code=502,
        detail={"graph_error": code, "message": "Microsoft Graph error"}
    )


def audit(event, caller, request, **extra):
    """One structured line per referral attempt.

    Logs who referred what and when, never the email's content or the note.
    In the full system this goes to the audit table as well.
    """
    logger.info(json.dumps({
        "event": event,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "user_oid": caller.oid,
        "user": caller.username,
        "message_id": request.message_id,
        "triage_id": request.triage_id,
        "to": SUPPORT_OFFICER_ADDRESS,
        **extra
    }))


@app.get("/")
def health_check():
    return {"status": "running"}


@app.post("/referrals", status_code=202)
def create_referral(
    request: ReferralRequest,
    caller: Caller = Depends(get_caller)
):
    try:
        graph_token = get_graph_token_for(caller)
        forward_message(
            graph_token,
            request.message_id,
            build_comment(caller, request.note)
        )
    except HTTPException as exc:
        audit("referral_failed", caller, request, status=exc.status_code)
        raise

    audit("referral_forwarded", caller, request)

    return {
        "status": "forwarded",
        "message_id": request.message_id,
        "triage_id": request.triage_id,
        "to": SUPPORT_OFFICER_ADDRESS,
        "referred_by": caller.username
    }
