"""
🤖 Your First AI — a Telegram bot that can chat, run commands,
read/write files and REWRITE ITS OWN CODE.

This file is the "skin": Telegram commands and message forwarding to the
"brain" (agent.py). All the AI logic lives in agent.py.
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
    BOT_NAME=os.getenv("BOT_NAME", "AI agent").strip(),
)


def is_admin(user_id):
    ids = {x.strip() for x in ADMIN_ID.split(",") if x.strip()}
    return str(user_id) in ids


HELP = """🤖 *Your First AI* — a bot that can:

• chat with an AI model
• run terminal commands
• read and write files
• **rewrite its own code** and restart itself
• generate images (if a kie.ai key is set)

Just tell it what to do — it figures out the rest.

Commands:
/help — this message
/id — get your Telegram ID (for ADMIN_ID)
/model — switch model (gemini/deepseek)
/reset — clear the chat history
/memory — show the memory
/restart — restart the bot
"""


async def cmd_start(update, context):
    await update.message.reply_text(HELP, parse_mode="Markdown")


async def cmd_id(update, context):
    uid = update.effective_user.id
    await update.message.reply_text(f"Your Telegram ID: `{uid}`\n\nPut it into ADMIN_ID in the .env file",
                                    parse_mode="Markdown")


async def cmd_reset(update, context):
    agent.clear_history(str(update.effective_chat.id))
    await update.message.reply_text("Chat history cleared (memory.md was left untouched).")


async def cmd_memory(update, context):
    mem = agent.read_memory()
    await update.message.reply_text(mem or "(empty)")


async def cmd_model(update, context):
    args = context.args or []
    if args and args[0].lower() in ("gemini", "deepseek"):
        agent.PROVIDER = args[0].lower()
        await update.message.reply_text(f"Switched to: {agent.PROVIDER}")
    else:
        await update.message.reply_text(f"Current model: {agent.PROVIDER}\nSwitch: /model gemini or /model deepseek")


async def cmd_restart(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied.")
        return
    await update.message.reply_text("♻️ Restarting…")
    do_restart()


async def on_text(update: Update, context):
    uid = update.effective_user.id
    if not is_admin(uid):
        await update.message.reply_text(
            "⛔ The bot only listens to its owner.\n"
            "Send /id and add that id to ADMIN_ID in the .env file, then restart the bot.")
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
            await update.message.reply_text(f"Couldn't send file {path}: {e}")

    await send_reply(update, reply or "Empty model response.")

    if agent.RESTART_REQUESTED:
        await update.message.reply_text("♻️ Code changed — restarting…")
        do_restart()


async def send_reply(update, text):
    """Send the agent's reply with Markdown; fall back to plain text if parsing fails."""
    try:
        await update.message.reply_text(text, parse_mode="Markdown")
    except Exception:
        await update.message.reply_text(text)


def do_restart():
    """Replaces the current process with a fresh run of bot.py (works on Windows/macOS/Linux)."""
    python = sys.executable
    script = str(BASE / "bot.py")
    os.execv(python, [python, script])


def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN is not set in .env. Copy .env.example to .env and fill it in (see README.md).")
        sys.exit(1)
    if not ADMIN_ID:
        print("⚠️ ADMIN_ID is not set — the bot will answer everyone. Send /id to the bot and put it into .env.")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CommandHandler("memory", cmd_memory))
    app.add_handler(CommandHandler("model", cmd_model))
    app.add_handler(CommandHandler("restart", cmd_restart))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print(f"🤖 Bot started. Model: {agent.PROVIDER}. Waiting for messages…")
    app.run_polling()


if __name__ == "__main__":
    main()
