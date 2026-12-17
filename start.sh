#!/usr/bin/env bash
# Run the bot on Linux/macOS: create a virtual environment, install deps and start.
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt
python bot.py
