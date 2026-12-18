#!/usr/bin/env bash
# One-command start: creates a virtualenv, installs dependencies and runs the app on http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt
echo "Starting TREKVERSE on http://localhost:8000  (first start trains the demo model, ~20 s)"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
