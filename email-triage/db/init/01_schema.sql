-- Ryan McCone - 40403535
-- Runs once, on first start of an empty pgdata volume.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Message lifecycle metadata is stored separately from sensitive email content.
CREATE TABLE ingest_state (
    key        text PRIMARY KEY,            -- e.g. 'inbox_delta_link'
    value      text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE messages (
    id                  bigserial PRIMARY KEY,
    graph_message_id    text NOT NULL,          -- Graph ImmutableId, scoped to a mailbox
    mailbox_address     text NOT NULL DEFAULT 'unknown',
    source_folder       text NOT NULL DEFAULT 'inbox' CHECK (source_folder IN ('inbox','sentitems')),
    internet_message_id text,
    correlation_id      uuid NOT NULL DEFAULT gen_random_uuid(),
    received_at         timestamptz,
    status              text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','processing','forwarded','human_review','not_flagged','failed')),
    attempts            int NOT NULL DEFAULT 0,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (mailbox_address, graph_message_id)
);

-- Sensitive email payload is separated from operational state to support tighter
-- permissions and independent retention policies.
CREATE SEQUENCE email_external_id_seq;
CREATE TABLE message_content (
    message_id              bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
    external_id             text NOT NULL UNIQUE DEFAULT ('DEV-' || lpad(nextval('email_external_id_seq')::text, 4, '0')),
    student_name            text,
    student_id              text,
    advisor_name            text,
    advisor_email           text,
    module_code             text,
    subject                 text NOT NULL DEFAULT '',
    body                    text NOT NULL DEFAULT '',
    requires_sso_referral   boolean,
    category                text,
    risk_level              text,
    rationale               text,
    ai_has_read             boolean NOT NULL DEFAULT false,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_status_created_idx ON messages (status, created_at);
CREATE INDEX messages_received_at_idx ON messages (received_at DESC);

CREATE TABLE predictions (
    id            bigserial PRIMARY KEY,
    message_id    bigint NOT NULL REFERENCES messages(id),
    model_version text NOT NULL,
    score         numeric NOT NULL,
    threshold     numeric NOT NULL,
    decision      text NOT NULL,
    shadow        boolean NOT NULL DEFAULT false,   -- shadow-mode predictions are logged, not acted on
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- ---------- append-only, hash-chained audit log ----------
CREATE TABLE audit_log (
    id             bigint PRIMARY KEY,          -- assigned in the trigger (gapless, in chain order)
    ts             timestamptz NOT NULL,
    correlation_id uuid,
    message_ref    text,                        -- graph id or internal ref; never content
    event          text NOT NULL,               -- ingested | classified | forwarded | human_review | override | failed ...
    actor          text NOT NULL,               -- 'system' or a person's identifier
    model_version  text,
    score          numeric,
    threshold      numeric,
    decision       text,
    details        jsonb,
    prev_hash      bytea NOT NULL,
    row_hash       bytea NOT NULL
);

CREATE FUNCTION audit_compute_hash(r audit_log) RETURNS bytea AS $$
    SELECT digest(
        r.prev_hash || convert_to(concat_ws('|',
            r.id,
            to_char(r.ts AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US'),
            r.correlation_id, r.message_ref, r.event, r.actor,
            r.model_version, r.score, r.threshold, r.decision, r.details::text
        ), 'UTF8'),
        'sha256')
$$ LANGUAGE sql STABLE;

CREATE FUNCTION audit_log_chain() RETURNS trigger AS $$
DECLARE
    last_id   bigint;
    last_hash bytea;
BEGIN
    PERFORM pg_advisory_xact_lock(727001);   -- serialise inserts so the chain has no forks
    SELECT id, row_hash INTO last_id, last_hash FROM audit_log ORDER BY id DESC LIMIT 1;
    NEW.id        := COALESCE(last_id, 0) + 1;
    NEW.ts        := clock_timestamp();
    NEW.prev_hash := COALESCE(last_hash, '\x00'::bytea);
    NEW.row_hash  := audit_compute_hash(NEW);
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER audit_chain BEFORE INSERT ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_chain();

CREATE FUNCTION audit_log_immutable() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END $$ LANGUAGE plpgsql;

-- Blocks UPDATE/DELETE/TRUNCATE for everyone. Retention purges must be a deliberate,
-- documented admin action (disable trigger, purge, re-anchor the chain, re-enable).
CREATE TRIGGER audit_no_mutate BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_immutable();
CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_immutable();

-- Returns NULL if the chain is intact, otherwise the id of the first bad row.
-- Run it on a schedule:  SELECT verify_audit_chain();
CREATE FUNCTION verify_audit_chain() RETURNS bigint AS $$
DECLARE
    r    audit_log;
    prev bytea := '\x00'::bytea;
BEGIN
    FOR r IN SELECT * FROM audit_log ORDER BY id LOOP
        IF r.prev_hash <> prev OR r.row_hash <> audit_compute_hash(r) THEN
            RETURN r.id;
        END IF;
        prev := r.row_hash;
    END LOOP;
    RETURN NULL;
END $$ LANGUAGE plpgsql STABLE;
