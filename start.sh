#!/usr/bin/env bash
# Run the bot on Linux/macOS: create a virtual environment, install deps and start.
cd "$(dirname "$0")"

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    $PY -m venv .venv
fi

# shellcheck disable=SC1091
. .venv/bin/activate
pip install -q -r requirements.txt
python bot.py
