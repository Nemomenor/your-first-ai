"""
🤖 Твой первый ИИ — Telegram-бот, который умеет общаться, выполнять команды,
читать/писать файлы и ПРАВИТЬ СОБСТВЕННЫЙ КОД.

Этот файл — «кожа»: Telegram-команды и пересылка сообщений в «мозг» (agent.py).
Вся логика ИИ живёт в agent.py.
"""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

import agent

load_dotenv()
BASE = Path(__file__).resolve().parent

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = os.getenv("ADMIN_ID", "").strip()

agent.configure(
    PROVIDER=os.getenv("PROVIDER", "gemini").strip().lower(),
    GEMINI_API_KEY=os.getenv("GEMINI_API_KEY", "").strip(),
    GEMINI_MODEL=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
    DEEPSEEK_API_KEY=os.getenv("DEEPSEEK_API_KEY", "").strip(),
    DEEPSEEK_MODEL=os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip(),
    KIE_API_KEY=os.getenv("KIE_API_KEY", "").strip(),
    MAX_STEPS=int(os.getenv("MAX_STEPS", "20") or 20),
    BOT_NAME=os.getenv("BOT_NAME", "ИИ-агент").strip(),
)


def is_admin(user_id):
    ids = {x.strip() for x in ADMIN_ID.split(",") if x.strip()}
    return str(user_id) in ids


HELP = """🤖 *Твой первый ИИ* — бот, который умеет:

• общаться с ИИ-моделью
• выполнять команды в терминале
• читать и писать файлы
• **править свой собственный код** и перезапускаться
• генерировать картинки (если задан ключ kie.ai)

Просто напиши, что нужно сделать — и он сам разберётся.

Команды:
/help — эта справка
/id — узнать свой Telegram ID (для ADMIN_ID)
/model — сменить модель (gemini/deepseek)
/reset — очистить историю диалога
/memory — показать память
/restart — перезапустить бота
"""


async def cmd_start(update, context):
    await update.message.reply_text(HELP, parse_mode="Markdown")


async def cmd_id(update, context):
    uid = update.effective_user.id
    await update.message.reply_text(f"Твой Telegram ID: `{uid}`\n\nВпиши его в ADMIN_ID в файле .env",
                                    parse_mode="Markdown")


async def cmd_reset(update, context):
    agent.clear_history(str(update.effective_chat.id))
    await update.message.reply_text("История диалога очищена (память memory.md не тронута).")


async def cmd_memory(update, context):
    mem = agent.read_memory()
    await update.message.reply_text(mem or "(пусто)")


async def cmd_model(update, context):
    args = context.args or []
    if args and args[0].lower() in ("gemini", "deepseek"):
        agent.PROVIDER = args[0].lower()
        await update.message.reply_text(f"Переключил на: {agent.PROVIDER}")
    else:
        await update.message.reply_text(f"Сейчас: {agent.PROVIDER}\nСменить: /model gemini или /model deepseek")


async def cmd_restart(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Нет доступа.")
        return
    await update.message.reply_text("♻️ Перезапускаюсь…")
    do_restart()


async def on_text(update: Update, context):
    uid = update.effective_user.id
    if not is_admin(uid):
        await update.message.reply_text(
            "⛔ Бот слушается только владельца.\n"
            "Напиши /id и добавь этот id в ADMIN_ID в файле .env, затем перезапусти бота.")
        return
    text = update.message.text.strip()
    chat_id = update.effective_chat.id

    await context.bot.send_chat_action(chat_id, "typing")
    reply = await asyncio.to_thread(agent.run, str(chat_id), text)

    for path in agent.drain_artifacts():
        try:
            if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
                await context.bot.send_photo(chat_id, open(path, "rb"))
            else:
                await context.bot.send_document(chat_id, open(path, "rb"))
        except Exception as e:
            await update.message.reply_text(f"Не смог отправить файл {path}: {e}")

    await update.message.reply_text(reply or "Пустой ответ модели.")

    if agent.RESTART_REQUESTED:
        await update.message.reply_text("♻️ Код изменён — перезапускаюсь…")
        do_restart()


def do_restart():
    """Заменяет текущий процесс на новый запуск bot.py (работает на Windows/macOS/Linux)."""
    python = sys.executable
    script = str(BASE / "bot.py")
    os.execv(python, [python, script])


def main():
    if not BOT_TOKEN:
        print("❌ В .env не задан BOT_TOKEN. Скопируй .env.example в .env и заполни (см. README.md).")
        sys.exit(1)
    if not ADMIN_ID:
        print("⚠️ ADMIN_ID не задан — бот будет отвечать всем. Напиши боту /id и впиши id в .env.")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CommandHandler("memory", cmd_memory))
    app.add_handler(CommandHandler("model", cmd_model))
    app.add_handler(CommandHandler("restart", cmd_restart))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print(f"🤖 Бот запущен. Модель: {agent.PROVIDER}. Ждём сообщений…")
    app.run_polling()


if __name__ == "__main__":
    main()
