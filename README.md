# csc4008-2627-team-08
CSC4008 2026/27 — Team 8: SSO

# Email triage infrastructure

```bash
# Ryan McCone - 40403535
cp .env.example .env            # fill in values from university IT
# create secrets: see secrets/README.md
docker compose build
docker compose up -d
docker compose ps             
```

Useful commands:
```bash
docker compose logs -f worker
docker compose up -d --scale worker=2
docker compose exec postgres psql -U postgres -d triage -c "SELECT verify_audit_chain();"   # NULL = intact
```

Restore test: `pg_restore -U postgres -d triage_restore /backups/triage_<timestamp>.dump`

