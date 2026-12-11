-- Ryan McCone - 40403535
-- Apply once to databases initialized with the previous 01_schema.sql.
-- Back up the database first. New installations get these changes from init/01_schema.sql.
BEGIN;

ALTER TABLE messages ADD COLUMN IF NOT EXISTS mailbox_address text DEFAULT 'unknown';
ALTER TABLE messages ADD COLUMN IF NOT EXISTS source_folder text DEFAULT 'inbox';
UPDATE messages SET mailbox_address = 'legacy-unknown' WHERE mailbox_address IS NULL;
UPDATE messages SET source_folder = 'inbox' WHERE source_folder IS NULL;
ALTER TABLE messages ALTER COLUMN mailbox_address SET DEFAULT 'unknown';
ALTER TABLE messages ALTER COLUMN mailbox_address SET NOT NULL;
ALTER TABLE messages ALTER COLUMN source_folder SET DEFAULT 'inbox';
ALTER TABLE messages ALTER COLUMN source_folder SET NOT NULL;
ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_graph_message_id_key;
ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_source_folder_check;
ALTER TABLE messages ADD CONSTRAINT messages_source_folder_check
    CHECK (source_folder IN ('inbox','sentitems'));
CREATE UNIQUE INDEX IF NOT EXISTS messages_mailbox_graph_id_uq
    ON messages (mailbox_address, graph_message_id);

CREATE SEQUENCE IF NOT EXISTS email_external_id_seq;
CREATE TABLE IF NOT EXISTS message_content (
    message_id bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
    external_id text NOT NULL UNIQUE DEFAULT ('DEV-' || lpad(nextval('email_external_id_seq')::text, 4, '0')),
    student_name text,
    student_id text,
    advisor_name text,
    advisor_email text,
    module_code text,
    subject text NOT NULL DEFAULT '',
    body text NOT NULL DEFAULT '',
    requires_sso_referral boolean,
    category text,
    risk_level text,
    rationale text,
    ai_has_read boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messages_status_created_idx ON messages (status, created_at);
CREATE INDEX IF NOT EXISTS messages_received_at_idx ON messages (received_at DESC);

GRANT SELECT, INSERT, UPDATE ON message_content TO triage_app;
GRANT USAGE, SELECT ON SEQUENCE email_external_id_seq TO triage_app;
COMMIT;
