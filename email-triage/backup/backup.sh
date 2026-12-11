#Ryan McCone - 40403535
#!/bin/sh
# Periodic pg_dump to /backups with retention. Exits cleanly on SIGTERM.
set -eu
trap 'exit 0' TERM INT
PGPASSWORD="$(cat /run/secrets/db_password)"
export PGPASSWORD

while true; do
    ts="$(date -u +%Y%m%dT%H%M%SZ)"
    out="/backups/triage_${ts}.dump"
    echo "[backup] starting ${out}"
    if pg_dump -Fc -f "${out}.tmp"; then
        mv "${out}.tmp" "${out}"          # rename only on success: no half-written "good" backups
        echo "[backup] ok"
        find /backups -name 'triage_*.dump' -mtime +"${RETENTION_DAYS:-14}" -delete
    else
        echo "[backup] FAILED" >&2
        rm -f "${out}.tmp"
    fi
    sleep "${BACKUP_INTERVAL_SECONDS:-86400}" &
    wait $!
done
