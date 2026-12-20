#!/usr/bin/env bash
# One-command local setup (macOS / Linux / Git Bash): backend deps, frontend deps, build, demo data.
# Usage: bash scripts/setup.sh        then:  bash scripts/run.sh
set -euo pipefail
cd "$(dirname "$0")/.."

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1. $2"; exit 1; }; }
need python3 "Install Python 3.13 from https://www.python.org/downloads/"
need node "Install Node.js 22 from https://nodejs.org/"
need npm "npm comes with Node.js"

[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
pip install -r backend/requirements-dev.txt

( cd frontend && npm install && npm run build )

[ -f .env ] || cp .env.example .env
( cd backend && python -m smartlogistics.manage init-db --reset --seed )
echo
echo "Done. Start the app with:  bash scripts/run.sh   then open http://127.0.0.1:8000"
