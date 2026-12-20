#!/usr/bin/env bash
# Start SmartLogistics locally after scripts/setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
cd backend && python -m smartlogistics.manage run
