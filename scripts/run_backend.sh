#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

HOST="${IFE_HOST:-127.0.0.1}"
PORT="${IFE_PORT:-8000}"

export PYTHONPATH="$REPO_ROOT"
exec python3 -m uvicorn backend.app.main:app --host "$HOST" --port "$PORT" --reload
