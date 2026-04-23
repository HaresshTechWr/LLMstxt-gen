#!/usr/bin/env bash
set -e

BOLD='\033[1m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
DIM='\033[2m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Load .env from the project root if it exists (e.g. GITHUB_TOKEN)
if [ -f "$SCRIPT_DIR/.env" ]; then
  set -a
  # shellcheck disable=SC1090
  source "$SCRIPT_DIR/.env"
  set +a
fi

echo ""
echo -e "${BOLD}  llms.txt generator${NC}"
echo -e "${DIM}  ────────────────────────────────${NC}"
echo ""

# ── Check prerequisites ───────────────────────────────────────────────────────

check_python() {
  if ! command -v python3 &>/dev/null; then
    echo -e "${RED}  ✗ Python 3 not found.${NC}"
    echo "    Install it from https://python.org/downloads and re-run this script."
    exit 1
  fi

  PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
  MAJOR=$(echo "$PYTHON_VERSION" | cut -d. -f1)
  MINOR=$(echo "$PYTHON_VERSION" | cut -d. -f2)

  if [ "$MAJOR" -lt 3 ] || { [ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 11 ]; }; then
    echo -e "${RED}  ✗ Python 3.11+ required (you have $PYTHON_VERSION).${NC}"
    echo "    Install it from https://python.org/downloads and re-run this script."
    exit 1
  fi

  echo -e "${GREEN}  ✓ Python $PYTHON_VERSION${NC}"
}

check_node() {
  if ! command -v node &>/dev/null; then
    echo -e "${RED}  ✗ Node.js not found.${NC}"
    echo "    Install it from https://nodejs.org and re-run this script."
    exit 1
  fi

  NODE_VERSION=$(node --version | sed 's/v//')
  MAJOR=$(echo "$NODE_VERSION" | cut -d. -f1)

  if [ "$MAJOR" -lt 20 ]; then
    echo -e "${RED}  ✗ Node.js 20+ required (you have $NODE_VERSION).${NC}"
    echo "    Install it from https://nodejs.org and re-run this script."
    exit 1
  fi

  echo -e "${GREEN}  ✓ Node.js $NODE_VERSION${NC}"
}

check_port() {
  local port=$1
  if lsof -iTCP:"$port" -sTCP:LISTEN &>/dev/null 2>&1; then
    echo -e "${RED}  ✗ Port $port is already in use.${NC}"
    echo "    Stop the process using that port and re-run this script."
    echo "    To find it: lsof -iTCP:$port -sTCP:LISTEN"
    exit 1
  fi
}

check_python
check_node
check_port 8000
check_port 3000

echo ""

# ── Backend setup ─────────────────────────────────────────────────────────────

cd "$SCRIPT_DIR/backend"

if [ ! -d ".venv" ]; then
  echo -e "  ${DIM}Creating Python virtual environment...${NC}"
  python3 -m venv .venv
fi

source .venv/bin/activate

if ! python3 -c "import fastapi" &>/dev/null 2>&1; then
  echo -e "  ${DIM}Installing backend dependencies (first run only)...${NC}"
  pip install -q --disable-pip-version-check -r requirements.txt
fi

echo -e "${GREEN}  ✓ Backend ready${NC}"

# ── Frontend setup ────────────────────────────────────────────────────────────

cd "$SCRIPT_DIR/frontend"

if [ ! -f ".env.local" ]; then
  cp .env.local.example .env.local
fi

if [ ! -d "node_modules" ]; then
  echo -e "  ${DIM}Installing frontend dependencies (first run only, may take a minute)...${NC}"
  npm install --silent
fi

echo -e "${GREEN}  ✓ Frontend ready${NC}"
echo ""
echo -e "  ${DIM}Starting servers...${NC}"
echo ""

# ── Start backend ─────────────────────────────────────────────────────────────

cd "$SCRIPT_DIR/backend"
source .venv/bin/activate
uvicorn main:app --host 127.0.0.1 --port 8000 > /tmp/llmstxt-backend.log 2>&1 &
BACKEND_PID=$!

# Wait up to 10s for backend to be healthy
READY=false
for i in $(seq 1 20); do
  if curl -sf http://localhost:8000/health &>/dev/null; then
    READY=true
    break
  fi
  sleep 0.5
done

if [ "$READY" = false ]; then
  echo -e "${RED}  ✗ Backend failed to start. Check /tmp/llmstxt-backend.log for details.${NC}"
  kill "$BACKEND_PID" 2>/dev/null
  exit 1
fi

echo -e "${GREEN}  ✓ Backend  →  http://localhost:8000${NC}"

# ── Start frontend ────────────────────────────────────────────────────────────

cd "$SCRIPT_DIR/frontend"
npm run dev -- --port 3000 > /tmp/llmstxt-frontend.log 2>&1 &
FRONTEND_PID=$!

# Wait up to 30s for frontend to respond
READY=false
for i in $(seq 1 30); do
  if curl -sf -o /dev/null http://localhost:3000; then
    READY=true
    break
  fi
  sleep 1
done

if [ "$READY" = false ]; then
  echo -e "${RED}  ✗ Frontend failed to start. Check /tmp/llmstxt-frontend.log for details.${NC}"
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
  exit 1
fi

echo -e "${GREEN}  ✓ Frontend →  http://localhost:3000${NC}"

# ── Open browser ──────────────────────────────────────────────────────────────

if command -v open &>/dev/null; then
  open http://localhost:3000          # macOS
elif command -v xdg-open &>/dev/null; then
  xdg-open http://localhost:3000 &   # Linux
fi

echo ""
echo -e "${BOLD}  Ready. Press Ctrl+C to stop.${NC}"
echo ""

# ── Cleanup on exit ───────────────────────────────────────────────────────────

cleanup() {
  echo ""
  echo -e "  ${DIM}Stopping servers...${NC}"
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
  wait "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
  echo -e "  ${DIM}Done.${NC}"
  echo ""
}

trap cleanup INT TERM

wait "$BACKEND_PID" "$FRONTEND_PID"
