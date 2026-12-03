#!/usr/bin/env bash
# Start a repeatable local demo without touching the regular database.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"
CHECK_ONLY=false
case "${1:-}" in
    --check) CHECK_ONLY=true ;;
    "") ;;
    *) echo "Usage: ./present.sh [--check]"; exit 1 ;;
esac

for command in uv npm node curl lsof; do
    command -v "$command" >/dev/null || { echo "Missing prerequisite: $command"; exit 1; }
done
for port in 8000 3000; do
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
        echo "Port $port is already in use. Stop that server, then run ./present.sh again."
        exit 1
    fi
done

umask 077
mkdir -p .demo
DEMO_DIR="$PROJECT_DIR/.demo"
SERVER_PID=""
CLIENT_PID=""
cleanup() {
    trap - EXIT INT TERM
    for pid in "$CLIENT_PID" "$SERVER_PID"; do
        if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
    done
    for pid in "$CLIENT_PID" "$SERVER_PID"; do
        if [ -n "$pid" ]; then wait "$pid" 2>/dev/null || true; fi
    done
    echo "Demo servers stopped. Saved demo data is in .demo/."
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Preparing Baitlock demo (first run needs internet for dependencies)..."
uv sync --project server --frozen
if [ ! -d client/node_modules ]; then (cd client && npm ci); fi
export NEXT_PUBLIC_API_URL="http://localhost:8000"
export BACKEND_INTERNAL_URL="http://127.0.0.1:8000"
(cd client && npm run build) > "$DEMO_DIR/build.log" 2>&1 || {
    cat "$DEMO_DIR/build.log"; exit 1;
}

export ENVIRONMENT=development
export ENABLE_DEMO_FRAUD_MODEL=false
export DATABASE_URL="sqlite:///$DEMO_DIR/events.db"
export ALLOWED_ORIGINS="http://localhost:3000,http://127.0.0.1:3000"
if [ ! -s "$DEMO_DIR/secret.key" ]; then
    server/.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(64))' > "$DEMO_DIR/secret.key"
fi
export SECRET_KEY="$(cat "$DEMO_DIR/secret.key")"
(cd server && .venv/bin/alembic upgrade head) > "$DEMO_DIR/migrations.log" 2>&1 || {
    cat "$DEMO_DIR/migrations.log"; exit 1;
}

(cd server && exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000) > "$DEMO_DIR/server.log" 2>&1 &
SERVER_PID=$!
(cd client && exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000) > "$DEMO_DIR/client.log" 2>&1 &
CLIENT_PID=$!

READY=false
for ((attempt=0; attempt<60; attempt++)); do
    if ! kill -0 "$SERVER_PID" 2>/dev/null || ! kill -0 "$CLIENT_PID" 2>/dev/null; then break; fi
    if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8000/api/v1/ready >/dev/null 2>&1 &&
       curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:3000/login >/dev/null 2>&1; then
        READY=true; break
    fi
    sleep 1
done
if [ "$READY" != true ]; then
    echo "Startup failed. Backend/model and dashboard must both be ready."
    tail -40 "$DEMO_DIR/server.log" "$DEMO_DIR/client.log"
    exit 1
fi

server/.venv/bin/python scripts/prepare_demo.py "$DEMO_DIR/account.json"
echo ""
echo "READY: http://localhost:3000/login"
echo "Slides: $PROJECT_DIR/baitlock-presentation.html (arrow keys)"
echo "Demo guide: $PROJECT_DIR/DEMO.txt"
echo "Extension: load $PROJECT_DIR/extension at chrome://extensions"
echo "Logs: $DEMO_DIR/server.log and client.log"

if [ "$CHECK_ONLY" = true ]; then
    echo "Demo startup and account preparation passed."
    exit 0
fi
if command -v open >/dev/null; then
    open "$PROJECT_DIR/baitlock-presentation.html"
    open "http://localhost:3000/login"
fi
echo "Leave this terminal open. Press Ctrl+C after the demo to stop both servers."
while kill -0 "$SERVER_PID" 2>/dev/null && kill -0 "$CLIENT_PID" 2>/dev/null; do sleep 1; done
echo "A demo server stopped unexpectedly. Check .demo/ logs."
exit 1
