#Ryan McCone - 40403535
#!/bin/sh
# Creates the least-privilege application role. Runs after 01_schema.sql.
set -eu
APP_PW="$(cat /run/secrets/app_db_password)"

psql -v ON_ERROR_STOP=1 -v app_pw="$APP_PW" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE triage_app LOGIN PASSWORD :'app_pw';

GRANT CONNECT ON DATABASE triage TO triage_app;
GRANT USAGE ON SCHEMA public TO triage_app;

GRANT SELECT, INSERT, UPDATE ON messages, message_content, predictions, ingest_state TO triage_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO triage_app;

-- Audit log: the app can append and read, never modify or delete.
GRANT SELECT, INSERT ON audit_log TO triage_app;
GRANT EXECUTE ON FUNCTION verify_audit_chain() TO triage_app;
SQL
