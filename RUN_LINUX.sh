#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
. .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'import server;server.init_db()'
echo 'Create an administrator if needed: .venv/bin/python server.py create-admin'
echo 'Open http://127.0.0.1:8000/'
python server.py
