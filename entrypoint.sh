#!/usr/bin/env bash
set -euo pipefail

echo "==> [1/3] Rendering MCP Toolbox config from tools.template.yaml..."
python3 /app/toolbox/render_tools_yaml.py \
  --template /app/toolbox/tools.template.yaml \
  --output /tmp/tools.yaml

echo "==> [2/3] Starting MCP Toolbox for Databases on loopback 127.0.0.1:5000..."
toolbox --config /tmp/tools.yaml --address 127.0.0.1 --port 5000 --disable-reload \
  --allowed-origins "http://localhost:${PORT:-8080},http://127.0.0.1:${PORT:-8080}" &
TOOLBOX_PID=$!

cleanup() {
  if kill -0 "${TOOLBOX_PID}" 2>/dev/null; then
    kill "${TOOLBOX_PID}" || true
  fi
}
trap cleanup EXIT

python3 - <<'PY'
import socket
import sys
import time

deadline = time.monotonic() + 30.0
while time.monotonic() < deadline:
    try:
        with socket.create_connection(("127.0.0.1", 5000), timeout=1.0):
            print("    [OK] MCP Toolbox is accepting connections on 127.0.0.1:5000")
            sys.exit(0)
    except OSError:
        time.sleep(0.5)
sys.exit("ERROR: MCP Toolbox did not start on 127.0.0.1:5000 within 30s.")
PY

echo "==> [3/3] Launching DwellGuard Command Center on port ${PORT:-8080}..."
exec python3 -m streamlit run /app/app/command_center.py \
  --server.port="${PORT:-8080}" \
  --server.address="0.0.0.0" \
  --server.headless=true \
  --server.enableCORS=false \
  --server.enableXsrfProtection=false
