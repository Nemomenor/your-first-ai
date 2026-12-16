#!/usr/bin/env bash
# Запуск бота на Linux/macOS: создаёт виртуальное окружение, ставит зависимости и стартует.
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "Создаю виртуальное окружение..."
    python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt
python bot.py
