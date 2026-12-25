#!/usr/bin/env bash
# Runs MCP Toolbox for Databases + the Google-colored DwellGuard Command Center
# locally on a loopback-only SQLite data layer (ideal for Cloud Shell Web
# Preview on port 8080). Auto-detects Linux/macOS and amd64/arm64.
set -euo pipefail

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

TOOLBOX_VERSION="${TOOLBOX_VERSION:-1.19.0}"
PORT="${PORT:-8080}"
AS_OF="${DWELLGUARD_AS_OF:-2026-12-25}"

# 1) Build the deterministic synthetic dataset only if it is missing.
#    To reset the demo to a pristine snapshot, delete data/*.db and rerun.
if [[ ! -f "data/dwellguard_ops.db" || ! -f "data/dwellguard_wh.db" || ! -f "data/dwellguard_policy.db" ]]; then
  echo "==> Generating deterministic DwellGuard dataset (as of ${AS_OF})..."
  python3 data/generate_dwellguard_data.py --as-of "${AS_OF}"
fi

# 2) Download the official MCP Toolbox binary for this OS/arch if needed.
OS_NAME="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH_RAW="$(uname -m)"
case "${ARCH_RAW}" in
  x86_64|amd64) ARCH_NAME="amd64" ;;
  arm64|aarch64) ARCH_NAME="arm64" ;;
  *) echo "Unsupported architecture: ${ARCH_RAW}" >&2; exit 1 ;;
esac

TOOLBOX_BIN="toolbox/toolbox"
if [[ ! -x "${TOOLBOX_BIN}" ]]; then
  echo "==> Downloading MCP Toolbox v${TOOLBOX_VERSION} (${OS_NAME}/${ARCH_NAME})..."
  curl -fsSL -o "${TOOLBOX_BIN}" \
    "https://storage.googleapis.com/mcp-toolbox-for-databases/v${TOOLBOX_VERSION}/${OS_NAME}/${ARCH_NAME}/toolbox"
  chmod +x "${TOOLBOX_BIN}"
fi

echo "==> Rendering toolbox/tools.yaml (data directory resolved at startup)..."
python3 toolbox/render_tools_yaml.py \
  --template toolbox/tools.template.yaml \
  --output toolbox/tools.yaml

echo "==> Starting MCP Toolbox on 127.0.0.1:5000..."
"./${TOOLBOX_BIN}" --config toolbox/tools.yaml --address 127.0.0.1 --port 5000 --disable-reload &
TOOLBOX_PID=$!

cleanup() {
  if kill -0 "${TOOLBOX_PID}" 2>/dev/null; then
    echo ""
    echo "==> Stopping MCP Toolbox (pid=${TOOLBOX_PID})..."
    kill "${TOOLBOX_PID}" || true
  fi
}
trap cleanup EXIT

python3 - <<'PY'
import socket, sys, time
deadline = time.monotonic() + 30.0
while time.monotonic() < deadline:
    try:
        with socket.create_connection(("127.0.0.1", 5000), timeout=1.0):
            print("    [OK] MCP Toolbox listening on http://127.0.0.1:5000")
            sys.exit(0)
    except OSError:
        time.sleep(0.5)
sys.exit("ERROR: MCP Toolbox did not become ready within 30s.")
PY

echo "==> Launching DwellGuard Command Center on http://localhost:${PORT}"
echo "    (In Cloud Shell, click Web Preview -> Preview on port ${PORT}!)"
python3 -m streamlit run app/command_center.py \
  --server.port="${PORT}" \
  --server.address="0.0.0.0" \
  --server.headless=true \
  --server.enableCORS=false \
  --server.enableXsrfProtection=false
