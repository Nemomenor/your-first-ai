@echo off
rem Запуск бота на Windows: создаёт виртуальное окружение, ставит зависимости и стартует.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Создаю виртуальное окружение...
    python -m venv .venv
)

call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
python bot.py
