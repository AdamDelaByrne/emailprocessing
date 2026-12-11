#Harry Duncan - 40402546
#Harry Duncan was responsilbe for coding this entire file
import json
import logging
import os
import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

import msal
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

# ============================================================
# 1. CONFIGURATION #Harry Duncan - 40402546
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

GRAPH_URL = "https://graph.microsoft.com/v1.0"
AUTH_MODE = os.getenv("AUTH_MODE", "delegated").strip().lower()
CLIENT_ID = os.getenv("OUTLOOK_CLIENT_ID", "").strip()
TENANT_ID = os.getenv("OUTLOOK_TENANT_ID", "common").strip()
SCREENS = ["User.Read", "Mail.Read"]  # Delegated permission; application mode uses .default.

if AUTH_MODE not in {"delegated", "application"}:
    raise RuntimeError("AUTH_MODE must be either 'delegated' or 'application'.")

if not CLIENT_ID:
    raise RuntimeError("Missing OUTLOOK_CLIENT_ID in .env.")

if AUTH_MODE == "application" and (
    not TENANT_ID or TENANT_ID.lower() in {"common", "consumers", "organizations"}
):
    raise RuntimeError(
        "Application authentication requires the university's specific "
        "Microsoft Entra tenant ID in OUTLOOK_TENANT_ID."
    )

AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"

def load_advisor_mailboxes():#Harry Duncan - 40402546
    """Read semicolon-separated mailbox|display-name entries."""
    configured = os.getenv("ADVISOR_MAILBOXES", "").strip()
    advisors = {}

    for entry in configured.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        if "|" in entry:
            mailbox, display_name = entry.split("|", 1)
        else:
            mailbox = entry
            display_name = mailbox.split("@", 1)[0].replace(".", " ").replace("_", " ").title()

        mailbox = mailbox.strip().lower()
        display_name = display_name.strip()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", mailbox):
            raise RuntimeError(f"Invalid mailbox address in ADVISOR_MAILBOXES: {mailbox}")
        if not display_name:
            display_name = mailbox.split("@", 1)[0].replace(".", " ").title()
        if mailbox in advisors:
            raise RuntimeError(f"Duplicate mailbox in ADVISOR_MAILBOXES: {mailbox}")
        advisors[mailbox] = display_name

    if not advisors:
        raise RuntimeError("Configure at least one mailbox in ADVISOR_MAILBOXES.")

    if AUTH_MODE == "delegated" and len(advisors) != 1:
        raise RuntimeError(
            "Delegated testing mode supports one signed-in mailbox. "
            "Configure exactly one entry in ADVISOR_MAILBOXES. "
            "Use AUTH_MODE=application for multiple university mailboxes."
        )
    return advisors

ADVISOR_MAILBOXES = load_advisor_mailboxes()
SCRAPE_INTERVAL_MINUTES = int(os.getenv("SCRAPE_INTERVAL_MINUTES", "5"))
if SCRAPE_INTERVAL_MINUTES < 1:
    raise RuntimeError("SCRAPE_INTERVAL_MINUTES must be at least 1.")

# Inbox sender filtering is configurable. Use false for personal-account demos
# where test senders are not from the university's approved domains.
ENFORCE_SENDER_DOMAIN_FILTER = os.getenv(
    "ENFORCE_SENDER_DOMAIN_FILTER", "false"
).strip().lower() in {"1", "true", "yes", "on"}

ALLOWED_EMAIL_DOMAINS = {
    item.strip().lower()
    for item in os.getenv("ALLOWED_EMAIL_DOMAINS", "").split(",")
    if item.strip()
}

VERIFY_DELEGATED_MAILBOX = os.getenv(
    "VERIFY_DELEGATED_MAILBOX", "true"
).strip().lower() in {"1", "true", "yes", "on"}

# ============================================================
# 2. FILE STORAGE #Harry Duncan - 40402546
# ============================================================

EXPORT_DIR = Path(os.getenv("EXPORT_DIR", str(BASE_DIR / "exports")))
EMAIL_FILE = EXPORT_DIR / "emails.json"
PROCESSED_FILE = EXPORT_DIR / "processed_email_ids.json"
TOKEN_CACHE_FILE = EXPORT_DIR / "msal_token_cache.bin"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

def initialise_files():#Harry Duncan - 40402546
    for path in (EMAIL_FILE, PROCESSED_FILE):
        if not path.exists():
            path.write_text("[]", encoding="utf-8")

initialise_files()
scrape_lock = threading.Lock()

def load_json(file_path):#Harry Duncan - 40402546
    try:
        with file_path.open("r", encoding="utf-8") as file:
            value = json.load(file)
            return value if isinstance(value, list) else []
    except (json.JSONDecodeError, FileNotFoundError):
        return []

def save_json(file_path, data):#Harry Duncan - 40402546
    temporary_file = file_path.with_suffix(file_path.suffix + ".tmp")
    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
    os.replace(temporary_file, file_path)

# ============================================================
# 3. AUTHENTICATION PROVIDERS #Harry Duncan - 40402546
# ============================================================

class AuthenticationManager:#Harry Duncan - 40402546
    """Provides one token interface for delegated and app-only environments."""

    def __init__(self):#Harry Duncan - 40402546
        self.app = None
        self.cache = None

        if AUTH_MODE == "delegated":
            self.cache = msal.SerializableTokenCache()
            if TOKEN_CACHE_FILE.exists():
                try:
                    self.cache.deserialize(TOKEN_CACHE_FILE.read_text(encoding="utf-8"))
                except Exception:
                    logger.warning("Could not read token cache; a new sign-in may be required.")
            self.app = msal.PublicClientApplication(
                CLIENT_ID,
                authority=AUTHORITY,
                token_cache=self.cache,
            )
        else:
            cert_path = os.getenv("OUTLOOK_CERTIFICATE_PATH", "").strip()
            thumbprint = os.getenv("OUTLOOK_CERTIFICATE_THUMBPRINT", "").strip()
            if not cert_path or not thumbprint:
                raise RuntimeError(
                    "Application mode requires OUTLOOK_CERTIFICATE_PATH and "
                    "OUTLOOK_CERTIFICATE_THUMBPRINT."
                )
            private_key_path = Path(cert_path)
            if not private_key_path.is_absolute():
                private_key_path = BASE_DIR / private_key_path
            if not private_key_path.is_file():
                raise RuntimeError(f"Certificate private key file not found: {private_key_path}")

            private_key = private_key_path.read_text(encoding="utf-8")
            self.app = msal.ConfidentialClientApplication(
                CLIENT_ID,
                authority=AUTHORITY,
                client_credential={
                    "private_key": private_key,
                    "thumbprint": thumbprint,
                },
            )

    def get_access_token(self):#Harry Duncan - 40402546
        if AUTH_MODE == "delegated":
            accounts = self.app.get_accounts()
            result = None
            if accounts:
                result = self.app.acquire_token_silent(
                    SCREENS,
                    account=accounts[0],
                )
            if not result:
                flow = self.app.initiate_device_flow(scopes=SCREENS)
                if "user_code" not in flow:
                    raise RuntimeError(
                        flow.get("error_description", "Unable to start Microsoft device login.")
                    )
                logger.info("%s", flow["message"])
                result = self.app.acquire_token_by_device_flow(flow)

            if not result or "access_token" not in result:
                description = (result or {}).get(
                    "error_description", "Microsoft delegated authentication failed."
                )
                raise RuntimeError(description)

            if self.cache.has_state_changed:
                TOKEN_CACHE_FILE.write_text(self.cache.serialize(), encoding="utf-8")
                try:
                    TOKEN_CACHE_FILE.chmod(0o600)
                except OSError:
                    pass
            return result["access_token"]

        result = self.app.acquire_token_for_client(
            scopes=["https://graph.microsoft.com/.default"]
        )
        if "access_token" not in result:
            description = result.get(
                "error_description", result.get("error", "Microsoft app authentication failed.")
            )
            raise RuntimeError(description)
        return result["access_token"]

auth_manager = AuthenticationManager()

def get_headers():#Harry Duncan - 40402546
    return {
        "Authorization": f"Bearer {auth_manager.get_access_token()}",
        "Content-Type": "application/json",
        "Prefer": 'outlook.body-content-type="html", IdType="ImmutableId"',
    }

# ============================================================
# 4. MICROSOFT GRAPH REQUESTS #Harry Duncan - 40402546
# ============================================================

def graph_request(url, params=None):#Harry Duncan - 40402546
    if not url.startswith("https://"):
        url = f"{GRAPH_URL}{url}"

    response = requests.get(url, headers=get_headers(), params=params, timeout=45)

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After", "a short period")
        raise RuntimeError(
            f"Microsoft Graph throttled the request (HTTP 429). Retry after {retry_after}."
        )
    if not response.ok:
        # Include Graph's response for diagnosis, but never log or return access tokens.
        raise RuntimeError(
            f"Microsoft Graph request failed (HTTP {response.status_code}): {response.text[:1500]}"
        )
    return response.json()

def validate_delegated_mailbox():#Harry Duncan - 40402546
    """Ensure the configured test mailbox is the account that signed in."""
    if AUTH_MODE != "delegated" or not VERIFY_DELEGATED_MAILBOX:
        return

    profile = graph_request("/me", params={"$select": "displayName,mail,userPrincipalName"})
    configured = next(iter(ADVISOR_MAILBOXES))
    possible_addresses = {
        str(profile.get("mail") or "").strip().lower(),
        str(profile.get("userPrincipalName") or "").strip().lower(),
    }
    possible_addresses.discard("")

    if configured not in possible_addresses:
        raise RuntimeError(
            "The signed-in Microsoft account does not match the configured "
            f"ADVISOR_MAILBOXES address ({configured}). Graph returned "
            f"mail={profile.get('mail')!r} and "
            f"userPrincipalName={profile.get('userPrincipalName')!r}. "
            "Check the mailbox address or set VERIFY_DELEGATED_MAILBOX=false "
            "if the account uses an alias that Graph does not expose here."
        )

# ============================================================
# 5. EMAIL RETRIEVAL #Harry Duncan - 40402546
# ============================================================

def get_all_emails(mailbox_email, folder):#Harry Duncan - 40402546
    if AUTH_MODE == "delegated":
        endpoint = f"/me/mailFolders/{folder}/messages"
    else:
        encoded_mailbox = quote(mailbox_email, safe="")
        endpoint = f"/users/{encoded_mailbox}/mailFolders/{folder}/messages"

    params = {
        "$top": 100,
        "$select": (
            "id,conversationId,subject,from,toRecipients,"
            "receivedDateTime,body,isRead,hasAttachments"
        ),
        "$orderby": "receivedDateTime desc",
    }

    emails = []
    while endpoint:
        data = graph_request(endpoint, params=params)
        emails.extend(data.get("value", []))
        endpoint = data.get("@odata.nextLink")
        params = None

    logger.info("Retrieved %s emails from %s (%s)", len(emails), folder, mailbox_email)
    return emails

# ============================================================
# 6. EMAIL CLEANING AND METADATA EXTRACTION #Harry Duncan - 40402546
# ============================================================

class HTMLTextExtractor(HTMLParser):#Harry Duncan - 40402546
    def __init__(self):#Harry Duncan - 40402546
        super().__init__(convert_charrefs=True)
        self.text = []
        self.ignore_tags = {"script", "style"}
        self.ignored = 0

    def handle_starttag(self, tag, attrs):#Harry Duncan - 40402546
        if tag in self.ignore_tags:
            self.ignored += 1
        elif tag in {"p", "div", "br", "tr", "li", "h1", "h2", "h3"} and self.text:
            self.text.append("\n")

    def handle_endtag(self, tag):#Harry Duncan - 40402546
        if tag in self.ignore_tags and self.ignored:
            self.ignored -= 1
        elif tag in {"p", "div", "tr", "li", "h1", "h2", "h3"}:
            self.text.append("\n")

    def handle_data(self, data):#Harry Duncan - 40402546
        if not self.ignored:
            self.text.append(data)

    def get_text(self):#Harry Duncan - 40402546
        text = unescape("".join(self.text))
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n[ \t]+", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

def clean_email_body(body):#Harry Duncan - 40402546
    if not body:
        return ""
    content = body.get("content", "")
    if body.get("contentType", "").lower() == "html":
        parser = HTMLTextExtractor()
        parser.feed(content)
        return parser.get_text()
    return unescape(content).strip()

def extract_student_id(text):#Harry Duncan - 40402546
    if not text:
        return None
    patterns = [
        r"student\s*(?:id|number|no\.?)\s*[:#-]?\s*(\d{8})\b",
        r"\b(\d{8})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)
    return None

def is_allowed_sender(email):#Harry Duncan - 40402546
    sender = email.get("from", {}).get("emailAddress", {})
    address = (sender.get("address") or "").lower().strip()
    if not address or "@" not in address:
        logger.info("REJECTED: Invalid sender address: %s", address)
        return False

    if not ALLOWED_EMAIL_DOMAINS:
        logger.warning(
            "Sender-domain filtering is enabled but ALLOWED_EMAIL_DOMAINS is empty; rejecting."
        )
        return False

    sender_domain = address.rsplit("@", 1)[1]
    allowed = sender_domain in ALLOWED_EMAIL_DOMAINS
    logger.info("%s sender: %s", "ACCEPTED" if allowed else "REJECTED", address)
    return allowed

def get_sender(email):#Harry Duncan - 40402546
    sender = email.get("from", {}).get("emailAddress", {})
    return {"name": sender.get("name"), "address": sender.get("address")}

def get_recipients(email):#Harry Duncan - 40402546
    recipients = []
    for recipient in email.get("toRecipients", []):
        details = recipient.get("emailAddress", {})
        recipients.append({"name": details.get("name"), "address": details.get("address")})
    return recipients

def extract_module_code(subject, body):#Harry Duncan - 40402546
    text = f"{subject or ''} {body or ''}"
    match = re.search(r"\b[A-Z]{2,5}\d{3,5}\b", text.upper())
    return match.group(0) if match else None

# ============================================================
# 7. OUTPUT FORMATTING AND DEDUPLICATION #Harry Duncan - 40402546
# ============================================================

def generate_email_id(existing_emails):#Harry Duncan - 40402546
    highest_number = 0
    for item in existing_emails:
        match = re.fullmatch(r"DEV-(\d+)", item.get("id", ""))
        if match:
            highest_number = max(highest_number, int(match.group(1)))
    return f"DEV-{highest_number + 1:04d}"

def format_email(email, folder, existing_emails, advisor_email, advisor_name):#Harry Duncan - 40402546
    sender = get_sender(email)
    recipients = get_recipients(email)
    body = clean_email_body(email.get("body"))
    subject = email.get("subject") or ""

    if folder.lower() == "inbox":
        student_name = sender.get("name")
    else:
        student_name = recipients[0]["name"] if recipients else None

    return {
        "id": generate_email_id(existing_emails),
        "student_name": student_name,
        "student_id": extract_student_id(subject + "\n" + body),
        "advisor_name": advisor_name,
        "advisor_email": advisor_email,
        "module_code": extract_module_code(subject, body),
        "subject": subject,
        "body": body,
        "requires_sso_referral": None,
        "category": None,
        "risk_level": None,
        "rationale": None,
        "ai_has_read" : False,
    }

# ============================================================
# 8. MAIN SCRAPING FUNCTION #Harry Duncan - 40402546
# ============================================================

def scheduled_email_scrape():#Harry Duncan - 40402546
    if not scrape_lock.acquire(blocking=False):
        logger.warning("Scraping already running; skipping this execution.")
        return {"status": "already_running"}

    try:
        logger.info(
            "Starting scrape in %s mode for %s configured mailbox(es).",
            AUTH_MODE, len(ADVISOR_MAILBOXES)
        )

        if AUTH_MODE == "delegated":
            validate_delegated_mailbox()

        existing_emails = load_json(EMAIL_FILE)
        processed_ids = set(load_json(PROCESSED_FILE))
        new_emails = []
        new_processed_ids = set()
        mailbox_errors = []

        for mailbox_email, advisor_name in ADVISOR_MAILBOXES.items():
            logger.info("Checking %s (%s)", advisor_name, mailbox_email)

            for folder in ("inbox", "sentitems"):
                try:
                    outlook_emails = get_all_emails(mailbox_email, folder)
                except Exception as exc:
                    logger.exception(
                        "Could not retrieve %s for %s: %s", folder, mailbox_email, exc
                    )
                    mailbox_errors.append({
                        "mailbox": mailbox_email,
                        "folder": folder,
                        "error": str(exc),
                    })
                    continue

                for outlook_email in outlook_emails:
                    graph_id = outlook_email.get("id")
                    if not graph_id:
                        continue

                    # Graph IDs are scoped to a mailbox. Include mailbox and folder.
                    processed_key = f"{mailbox_email.lower()}::{folder}::{graph_id}"
                    if (
                        processed_key in processed_ids
                        or graph_id in processed_ids  # legacy compatibility
                        or processed_key in new_processed_ids
                    ):
                        continue

                    if (
                        folder == "inbox"
                        and ENFORCE_SENDER_DOMAIN_FILTER
                        and not is_allowed_sender(outlook_email)
                    ):
                        continue

                    formatted = format_email(
                        outlook_email,
                        folder,
                        existing_emails + new_emails,
                        mailbox_email,
                        advisor_name,
                    )
                    new_emails.append(formatted)
                    new_processed_ids.add(processed_key)
                    logger.info(
                        "Processed new message for %s: %s",
                        advisor_name, formatted["subject"]
                    )

        if new_emails:
            existing_emails.extend(new_emails)
            save_json(EMAIL_FILE, existing_emails)

        if new_processed_ids:
            processed_ids.update(new_processed_ids)
            save_json(PROCESSED_FILE, sorted(processed_ids))

        result = {
            "status": "success" if not mailbox_errors else "partial_success",
            "authentication_mode": AUTH_MODE,
            "mailboxes_checked": len(ADVISOR_MAILBOXES),
            "new_emails": len(new_emails),
            "total_emails": len(existing_emails),
            "mailbox_errors": mailbox_errors,
        }
        logger.info("Scrape completed: %s", result)
        return result

    finally:
        scrape_lock.release()

# ============================================================
# 9. SCHEDULER AND FASTAPI LIFESPAN #Harry Duncan - 40402546
# ============================================================

scheduler = BackgroundScheduler(timezone="UTC")
scheduler.add_job(
    scheduled_email_scrape,
    trigger="interval",
    minutes=SCRAPE_INTERVAL_MINUTES,
    id="outlook_email_scraper",
    max_instances=1,
    coalesce=True,
    next_run_time=datetime.now(timezone.utc),
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Outlook Email API in %s mode.", AUTH_MODE)
    scheduler.start()
    try:
        yield
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        logger.info("Outlook Email API stopped.")

app = FastAPI(
    title="Student Support Outlook Email API",
    description="Configurable Outlook email retrieval and preprocessing for student support.",
    version="4.0.0",
    lifespan=lifespan,
)

# ============================================================
# 10. API ENDPOINTS #Harry Duncan - 40402546
# ============================================================

@app.get("/")
def health_check():
    return {
        "status": "running",
        "authentication_mode": AUTH_MODE,
        "scheduler": "active" if scheduler.running else "not_started",
        "interval_minutes": SCRAPE_INTERVAL_MINUTES,
        "configured_mailboxes": len(ADVISOR_MAILBOXES),
    }

@app.post("/emails/scrape-now")
def scrape_now():
    try:
        return scheduled_email_scrape()
    except Exception as exc:
        logger.exception("Manual scrape failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/emails")
def get_saved_emails():
    return load_json(EMAIL_FILE)

@app.get("/emails/export")
def export_emails():
    return FileResponse(
        path=EMAIL_FILE,
        media_type="application/json",
        filename="outlook_emails.json",
    )

@app.get("/emails/{email_id}")
def get_email(email_id: str):
    for email in load_json(EMAIL_FILE):
        if email.get("id") == email_id:
            return email
    raise HTTPException(status_code=404, detail="Email not found")
