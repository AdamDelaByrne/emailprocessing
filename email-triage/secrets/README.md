# Secrets

Create these files before `docker compose up`. They must NOT be committed (see .gitignore).

```bash
# Ryan McCone - 40403535
cd email-triage/secrets
openssl rand -base64 32 > db_password.txt
openssl rand -base64 32 > app_db_password.txt
openssl rand -base64 32 > redis_password.txt
openssl rand -base64 24 > grafana_admin_password.txt

# Certificate for Microsoft Graph auth
openssl req -x509 -newkey rsa:4096 -sha256 -days 365 -nodes \
  -keyout graph_key.pem -out graph_cert.pem -subj "/CN=email-triage"
# Give graph_cert.pem to university IT to upload to the Entra app registration.
# Get the thumbprint for .env:
openssl x509 -in graph_cert.pem -noout -fingerprint -sha1 | sed 's/.*=//; s/://g'
```

## Permissions
The containers that read secrets run under different non-root UIDs. For local Compose file
secrets, use a dedicated host group whose numeric GID matches `10001` (the application group),
and ensure only the deploying administrator and that group can read the files. Create the files
first, then apply the following on a Linux deployment host:

```bash
sudo chgrp 10001 email-triage/secrets/*.txt email-triage/secrets/*.pem
chmod 750 email-triage/secrets
chmod 640 email-triage/secrets/*.txt email-triage/secrets/*.pem
```

Compose adds GID `10001` to the non-root services that need to read local-file secrets. Verify
permissions on the actual deployment host before startup; do not use `chmod 644` for private keys.
For production, prefer the university's managed secret store where available.

## Certificate expiry
The Graph certificate expires (365 days above). Put the renewal date in a calendar and keep the
"no emails ingested" alert enabled; an expired cert looks like "no emails today".

## Changing the DB password
`app_db_password` is applied only when the Postgres volume is first created. To rotate it later, run
`ALTER ROLE triage_app PASSWORD '...'` and update the file.
