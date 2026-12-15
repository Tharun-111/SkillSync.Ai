#!/bin/sh
set -eu
export SKILLSYNC_DEMO=1 EVAL_MODE=simulated TOKEN_MINUTES=360
export DATABASE_URL="sqlite:///$(mktemp /tmp/skillsync-demo-XXXXXX.db)"
cd "$(dirname "$0")/../backend"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
