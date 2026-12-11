# Ryan McCone - 40403535
#!/usr/bin/env bash
# Runs on the university server. It deploys prebuilt images only; it never builds source.
set -Eeuo pipefail
umask 077

APP_DIR="${APP_DIR:-/opt/email-triage}"
COMPOSE_FILE="${COMPOSE_FILE:-$APP_DIR/docker-compose.yml}"
: "${IMAGE_TAG:?IMAGE_TAG must be a full commit SHA}"
: "${IMAGE_PREFIX:?IMAGE_PREFIX must point to the approved GHCR repository}"

if [[ ! "$IMAGE_TAG" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Refusing non-immutable image tag: expected a full commit SHA" >&2
  exit 2
fi
if [[ ! -f "$COMPOSE_FILE" ]]; then
  echo "Compose file not found: $COMPOSE_FILE" >&2
  exit 2
fi
cd "$APP_DIR"
export APP_VERSION="$IMAGE_TAG" IMAGE_PREFIX

# Validate configuration and require core persistence services to be healthy.
docker compose -f "$COMPOSE_FILE" config --quiet
docker compose -f "$COMPOSE_FILE" up -d postgres redis
for service in postgres redis; do
  status="$(docker compose -f "$COMPOSE_FILE" ps --status running --services | grep -Fx "$service" || true)"
  if [[ -z "$status" ]]; then
    echo "Required persistence service is not running: $service" >&2
    exit 1
  fi
done

# Production migrations are intentionally explicit. If the release requires a schema
# migration, the operator must back up and apply the reviewed migration before this step.
if [[ "${REQUIRE_MIGRATION_ACK:-false}" == "true" && "${MIGRATION_ACK:-}" != "$IMAGE_TAG" ]]; then
  echo "Migration acknowledgement required for this release. Back up and apply reviewed migrations first." >&2
  exit 3
fi

# Pull the exact SHA-tagged artifacts. Compose must not build images on production.
docker compose -f "$COMPOSE_FILE" pull classifier ingestor worker backup
docker compose -f "$COMPOSE_FILE" up -d --no-build --remove-orphans

# Wait for ingestor health. Compose health status is authoritative for its DB readiness endpoint.
for attempt in $(seq 1 30); do
  state="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
    "$(docker compose -f "$COMPOSE_FILE" ps -q ingestor)" 2>/dev/null || true)"
  if [[ "$state" == "healthy" ]]; then
    echo "Deployment healthy: $IMAGE_TAG"
    exit 0
  fi
  sleep 5
done

echo "Ingestor did not become healthy. Inspect logs and perform the documented recovery procedure." >&2
docker compose -f "$COMPOSE_FILE" logs --tail=100 ingestor >&2 || true
exit 1
