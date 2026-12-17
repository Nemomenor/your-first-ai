<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Model-Gemini-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini">
  <img src="https://img.shields.io/badge/Telegram-Bot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Bot">
  <img src="https://img.shields.io/badge/License-MIT-brightgreen?style=for-the-badge" alt="MIT License">
</p>

<h1 align="center">🤖 Your First AI</h1>

<p align="center">
  <b>A minimal Telegram bot you can launch in 10 minutes — and hand to your friends.</b><br>
  It doesn't just chat. It <b>acts</b>: runs commands, reads and writes files,<br>
  and can even <b>rewrite its own code</b> and restart itself.
</p>

<p align="center">
  This is where the <a href="https://akivis.ai">Akivis AI</a> project started — distilled into a clean starting point.
</p>

---

## ✨ What it can do

| Capability | Try it |
|---|---|
| 💬 Chat with AI | *"write a poem about a cat"* |
| 🖥️ Run commands | *"show me the free disk space"* |
| 📁 Work with files | *"create a file hello.py with a program"* |
| 🔧 **Rewrite its own code** | *"add a /ping command that replies 'pong'"* |
| 🎨 Generate images *(optional)* | *"draw a cat in space"* |
| 🧠 Remember across restarts | saves to `memory.md` |

## 🧱 How it works

```
bot.py    — the "skin": Telegram commands, forwards messages
agent.py  — the "brain": LLM + tools + the "think → act" loop
```

The agent runs in a loop: the model replies with text **or** asks to call a tool
(`run_shell`, `read_file`, `write_file`, `edit_file`, `restart`, …). The bot executes it,
sends the result back to the model, and repeats until it reaches a final answer.

Under the hood: **Google Gemini** (free) by default, with optional **DeepSeek** and **kie.ai**.

---

## 💻 Minimum requirements

This bot is tiny: all the heavy lifting (the model) runs in the cloud, so the machine
only needs to hold a Python process and the Telegram connection.

| | Minimum | Recommended |
|---|---|---|
| **CPU** | any x86-64 / ARM64, 1 core | 2 cores |
| **RAM** | 256 MB free | 512 MB free |
| **Disk** | ~150 MB (Python venv + deps) | 500 MB |
| **OS** | Windows 10/11, macOS 12+, any Linux (Debian/Ubuntu, Fedora, Alpine, Raspberry Pi OS) | same |
| **Python** | **3.10+** (3.11 or 3.12 recommended) | 3.12 |
| **Network** | outbound HTTPS to `api.telegram.org` and `generativelanguage.googleapis.com` | — |
| **GPU** | not needed | — |

> ✅ Runs on a Raspberry Pi 4/5, a $5 VPS, or any old laptop. No GPU, no Docker, no database.
> The only thing that costs money is the optional paid models (DeepSeek, kie.ai images) —
> Gemini's free tier needs no card at all.

---

## 🚀 Quick Start

> **Prerequisites:** [Python 3.10+](https://python.org) (check **"Add to PATH"** during install on Windows) and [Git](https://git-scm.com/downloads).

### ⚡ One-command install (Linux / macOS)

Copy **one line** into a terminal and press Enter — it clones the repo, asks for your
tokens, installs everything and launches the bot:

```bash
git clone https://github.com/Nemomenor/your-first-ai.git && cd your-first-ai && chmod +x setup.sh start.sh && ./setup.sh
```

> On Debian/Ubuntu you may need the venv module once:
> `sudo apt install -y python3 python3-venv python3-pip`

The script checks your Python version, creates `.env`, asks for `BOT_TOKEN`, `ADMIN_ID`
and `GEMINI_API_KEY` (paste each and press Enter), installs dependencies into a
`.venv` and starts the bot. That's the whole setup — no manual steps.

**Running on a server / in the background (Linux):**

```bash
cd your-first-ai
nohup ./start.sh > bot.log 2>&1 &      # keeps running after you log out
tail -f bot.log                        # watch the log
```

Stop it with `pkill -f "python bot.py"` (or `Ctrl+C` if it runs in the foreground).
To auto-start on boot, add `./start.sh` to a systemd service or a cron `@reboot` line.

### ⚡ One-command install (Windows)

Copy **one line** into PowerShell and press Enter — it clones the repo, asks for your
tokens, installs everything and launches the bot:

```powershell
git clone https://github.com/Nemomenor/your-first-ai.git; cd your-first-ai; .\setup.ps1
```

> If PowerShell blocks scripts, allow them once for your user:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

The script walks you through it: it creates `.env`, asks for `BOT_TOKEN`, `ADMIN_ID`
and `GEMINI_API_KEY` (paste each and press Enter), installs dependencies into a
`.venv` and starts the bot. That's the whole setup — no manual steps.

### 🪜 Or step by step

### 1. Get a Telegram token

1. Open Telegram and find [@BotFather](https://t.me/BotFather).
2. Send `/newbot`, pick a display name and a username (must end in `bot`).
3. BotFather replies with a **token** — a string like `123456789:AAH...`. Copy it.

### 2. Get your Telegram ID

You'll need your numeric ID to be the bot's owner. Two options:

- Launch the bot (steps 4–5 below) and send it `/id` — it will print your ID, **or**
- Ask [@userinfobot](https://t.me/userinfobot).

### 3. Get a Gemini API key *(free, no card required)*

1. Open [Google AI Studio](https://aistudio.google.com/apikey).
2. Sign in with any Google account (a regular Gmail works).
3. Click **"Create API key"** → pick a project (it's created automatically) → **"Generate API key"**.
4. Copy the key (looks like `AIza...`).
5. The free tier includes `gemini-3.5-flash-lite` — already set as the default model.

> 💡 If Google asks for a card for the *paid* tier — don't worry:
> **the AI Studio API key works without a card**; nothing paid is enabled in `.env`.

### 4. Create your config

Copy the template and fill it in:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` in any editor and set at least these three values:

```ini
BOT_TOKEN=token_from_botfather
ADMIN_ID=your_telegram_id
GEMINI_API_KEY=key_from_ai_studio
```

### 5. Run it

- **Windows:** double-click `start.bat`
- **macOS / Linux:** `chmod +x start.sh && ./start.sh`
- **Or manually:**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python bot.py
```

That's it — open your bot in Telegram and say *"hi"*. 🎉

---

## 🎛️ Models

| Model | `.env` settings | Cost |
|---|---|---|
| **Gemini** *(default)* | `PROVIDER=gemini`, `GEMINI_API_KEY=...` | free |
| **DeepSeek** | `PROVIDER=deepseek`, `DEEPSEEK_API_KEY=...` | paid, cheap |
| **kie.ai** *(images)* | `KIE_API_KEY=...` | paid (~$0.004 / image) |

- **DeepSeek** key — [platform.deepseek.com](https://platform.deepseek.com) → API Keys.
- **kie.ai** key — [kie.ai](https://kie.ai) → settings after signup.

Switch models on the fly: `/model deepseek` or `/model gemini`.

---

## 🔧 Commands

| Command | What it does |
|---|---|
| `/help` | show help |
| `/id` | show your Telegram ID |
| `/model` | show / switch the model |
| `/reset` | clear conversation history |
| `/memory` | show the bot's memory |
| `/restart` | restart the bot |

---

## 🧪 See the magic: the bot rewrites itself

Send this to your bot:

> add a `/ping` command that replies "pong"

It will open `bot.py`, insert the command with `edit_file`, call `restart`,
and relaunch with the new command. A few seconds later `/ping` just works.

---

## ⚠️ Security

- The bot only obeys its **owner** (`ADMIN_ID` in `.env`).
- It has **full access to the machine** it runs on. Run it on your own computer
  and never share the token or API keys.
- `.env` is gitignored — never commit real keys to a public repository.

---

## 📁 Project structure

```
bot.py            Telegram glue and commands
agent.py          the brain: model + tools + agent loop
requirements.txt  dependencies
.env.example      config template (copy to .env)
setup.ps1         one-command installer (Windows)
setup.sh          one-command installer (Linux / macOS)
start.bat / .sh   one-click launchers
memory.md         long-term memory (created automatically)
history.json      conversation history (created automatically)
generated/        generated images (created automatically)
```

---

## 🛟 Troubleshooting

| Symptom | Fix |
|---|---|
| **"BOT_TOKEN is not set"** | `.env` is missing or empty |
| **Bot ignores your messages** | check `ADMIN_ID` (send the bot `/id`) |
| **Model error (429 / 503)** | Gemini free-tier limit — wait, or set `GEMINI_MODEL=gemini-3.5-flash-lite` |
| **Model error (404)** | unknown model — check the model name in `.env` |

---

## 📄 License

[MIT](./LICENSE) — take it, change it, share it with friends. © 2026 Ivan Akivis
