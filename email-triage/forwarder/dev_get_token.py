"""
Development helper: sign in as a test lecturer and print an access token for
the forwarder API, standing in for the Outlook add-in until it exists.

    python dev_get_token.py
    curl -X POST http://localhost:8080/referrals \
         -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
         -d '{"message_id": "<immutable Graph message ID>"}'

Uses the device-code flow, so DEV_CLIENT_ID must be a registration with
"Allow public client flows" enabled and the delegated permission
api://<OUTLOOK_CLIENT_ID>/access_as_user. Use a separate dev registration;
don't enable public client flows on the forwarder's own registration in
production. Not copied into the Docker image.
"""
import os
import sys

import msal
from dotenv import load_dotenv

load_dotenv()

tenant_id = os.getenv("OUTLOOK_TENANT_ID", "")
api_client_id = os.getenv("OUTLOOK_CLIENT_ID", "")
dev_client_id = os.getenv("DEV_CLIENT_ID", "")
app_id_uri = os.getenv("API_APP_ID_URI") or f"api://{api_client_id}"
scope = os.getenv("REQUIRED_SCOPE", "access_as_user")

if not (tenant_id and api_client_id and dev_client_id):
    sys.exit("Set OUTLOOK_TENANT_ID, OUTLOOK_CLIENT_ID and DEV_CLIENT_ID")

app = msal.PublicClientApplication(
    dev_client_id,
    authority=f"https://login.microsoftonline.com/{tenant_id}"
)

flow = app.initiate_device_flow(scopes=[f"{app_id_uri}/{scope}"])
if "user_code" not in flow:
    sys.exit(f"Could not start sign-in: {flow.get('error_description', flow)}")

print(flow["message"], file=sys.stderr)
result = app.acquire_token_by_device_flow(flow)

if "access_token" not in result:
    sys.exit(f"Sign-in failed: {result.get('error_description', result)}")

print(result["access_token"])
