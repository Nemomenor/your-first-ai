#!/usr/bin/env bash
# ============================================================
#  Your First AI — one-command setup (Linux / macOS)
#
#  Run it INSIDE the project folder:
#    git clone https://github.com/Nemomenor/your-first-ai.git
#    cd your-first-ai
#    ./setup.sh
#
#  It will: create .env, ask for your tokens, install deps
#  into a virtual environment, and start the bot.
# ============================================================
set -e

cd "$(dirname "$0")"

echo ""
echo "============================================="
echo "   Your First AI  -  one-command setup"
echo "============================================="
echo ""

# ---------- 0) check Python ----------
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "ERROR: Python 3.10+ not found."
    echo "  Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"
    echo "  macOS:         brew install python"
    exit 1
fi

if ! $PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "ERROR: Python 3.10+ is required, found: $($PY --version 2>&1)"
    exit 1
fi

# ---------- 1) .env ----------
if [ ! -f ".env" ]; then
    cp ".env.example" ".env"
    echo "[1/4] Created .env from .env.example"
else
    echo "[1/4] .env already exists - keeping it"
fi

set_env() {
    $PY - "$1" "$2" <<'PY'
import pathlib, sys
key, val = sys.argv[1], sys.argv[2]
p = pathlib.Path(".env")
lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
out, found = [], False
for ln in lines:
    if ln.startswith(key + "="):
        out.append(f"{key}={val}")
        found = True
    else:
        out.append(ln)
if not found:
    out.append(f"{key}={val}")
p.write_text("\n".join(out) + "\n", encoding="utf-8")
PY
}

get_env() {
    grep -E "^$1=" .env | head -n 1 | cut -d= -f2-
}

ask_value() {
    local name="$1" hint="$2" current val
    current="$(get_env "$name")"
    case "$current" in
        ""|your_token*|your_*|change_me*) ;;
        *) echo "  $name : already set"; return ;;
    esac
    echo ""
    echo "  $hint"
    printf "  %s: " "$name"
    read -r val || val=""
    if [ -n "$val" ]; then
        set_env "$name" "$val"
        echo "  saved"
    else
        echo "  skipped (you can edit .env later)"
    fi
}

# ---------- 2) prompt for required values ----------
echo ""
echo "[2/4] Now I need three values (leave empty to skip and edit .env later):"
ask_value "BOT_TOKEN"      "BOT_TOKEN - from @BotFather: send /newbot, copy the token"
ask_value "ADMIN_ID"       "ADMIN_ID  - your Telegram numeric ID (ask @userinfobot)"
ask_value "GEMINI_API_KEY" "GEMINI_API_KEY - from https://aistudio.google.com/apikey"

# ---------- 3) Python environment + dependencies ----------
echo ""
echo "[3/4] Setting up Python environment..."
if [ ! -d ".venv" ]; then
    $PY -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "  dependencies installed"

# ---------- 4) sanity check + run ----------
echo ""
echo "[4/4] Starting the bot..."

token="$(get_env BOT_TOKEN)"
case "$token" in
    ""|your_token*|your_*|change_me*)
        echo ""
        echo "  BOT_TOKEN is not set yet."
        echo "  Open .env, fill in BOT_TOKEN (and ADMIN_ID, GEMINI_API_KEY),"
        echo "  then run:  ./start.sh   (or re-run ./setup.sh)"
        exit 1
        ;;
esac

exec python bot.py
