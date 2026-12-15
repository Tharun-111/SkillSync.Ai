#!/bin/sh
# Start a restricted pilot only after operator verification. Do not use for the public demo.
set -eu
if [ "${SKILLSYNC_RESTRICTED_INGRESS_VERIFIED:-0}" != "1" ]; then
  echo "Verify restricted HTTPS ingress before starting the SkillSync pilot." >&2
  exit 1
fi
secret=${SECRET_KEY:-}
if [ "${#secret}" -lt 32 ]; then
  echo "Set a strong platform-generated SECRET_KEY of at least 32 characters." >&2
  exit 1
fi
case "${DATABASE_URL:-}" in
  postgresql+psycopg://*) ;;
  postgresql://*) DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgresql://}" ;;
  postgres://*) DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgres://}" ;;
  *) echo "Configure a dedicated PostgreSQL database before starting." >&2; exit 1 ;;
esac
export DATABASE_URL SKILLSYNC_HOSTED=1 SKILLSYNC_DEMO=0
cd "$(dirname "$0")/../backend"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
