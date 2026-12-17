"""
🧠 The bot's brain — this is where the AI agent lives.

The agent works in a "think → act" loop:
  1. Send the model the chat history + a list of tools (TOOLS).
  2. The model replies with text OR asks to call a tool (tool_call).
  3. If there are calls — execute them, add the result to the chat and repeat.
  4. When the model replies with plain text — that's the final answer to the user.

Thanks to the tools, the bot can run commands, read/write files,
and even rewrite its own code (edit_file + restart).
"""

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent

# ---------- Config (filled in from bot.py via configure()) ----------
PROVIDER = "gemini"                     # gemini | deepseek
GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-3.5-flash-lite"
DEEPSEEK_API_KEY = ""
DEEPSEEK_MODEL = "deepseek-chat"
KIE_API_KEY = ""
MAX_STEPS = 20
BOT_NAME = "AI agent"

# Flag: True after a successful self-check — bot.py will restart the process.
RESTART_REQUESTED = False

# Freshly generated files (images) — bot.py will send them to the user.
_pending_artifacts = []


def configure(**kwargs):
    globals().update(kwargs)


def drain_artifacts():
    out, _pending_artifacts[:] = list(_pending_artifacts), []
    return out


# ======================================================================
#  LLM
# ======================================================================

def llm_chat(messages, tools=None):
    """One call to the AI model. Returns the assistant message dict."""
    if PROVIDER == "deepseek":
        url = "https://api.deepseek.com/chat/completions"
        key, model = DEEPSEEK_API_KEY, DEEPSEEK_MODEL
    else:
        url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        key, model = GEMINI_API_KEY, GEMINI_MODEL
    if not key:
        raise RuntimeError(f"No key set for \"{PROVIDER}\". Add it to .env (see README.md).")
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    resp = requests.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=300)
    if resp.status_code >= 400:
        raise RuntimeError(f"Model error ({resp.status_code}): {resp.text[:400]}")
    return resp.json()["choices"][0]["message"]


# ======================================================================
#  Memory and history
# ======================================================================

def _memory_path():
    return BASE / "memory.md"


def _history_path():
    return BASE / "history.json"


def read_memory():
    try:
        return _memory_path().read_text(encoding="utf-8")
    except OSError:
        return "(empty)"


def load_history(chat_id):
    try:
        data = json.loads(_history_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return (data.get(str(chat_id)) or [])[-80:]


def save_history(chat_id, messages):
    try:
        data = json.loads(_history_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[str(chat_id)] = messages[-80:]
    _history_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def clear_history(chat_id):
    try:
        data = json.loads(_history_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.pop(str(chat_id), None)
    _history_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ======================================================================
#  Tools
# ======================================================================

def _resolve(path):
    p = Path(path or ".")
    return p if p.is_absolute() else (BASE / p)


def tool_run_shell(command):
    r = subprocess.run(command, shell=True, capture_output=True, text=True,
                       timeout=300, cwd=str(BASE))
    out = (r.stdout or "") + (r.stderr or "")
    if len(out) > 4000:
        out = out[:4000] + "\n…(output truncated)"
    if not out.strip():
        return f"exit code: {r.returncode} (no output)"
    return f"exit code: {r.returncode}\n{out}"


def tool_list_files(path="."):
    p = _resolve(path)
    if not p.is_dir():
        return f"No such directory: {path}"
    lines = []
    for item in sorted(p.iterdir()):
        if item.is_dir():
            lines.append(item.name + "/")
        else:
            try:
                lines.append(f"{item.name} ({item.stat().st_size} bytes)")
            except OSError:
                lines.append(item.name)
    return "\n".join(lines) or "(empty)"


def tool_read_file(path):
    p = _resolve(path)
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return f"File not found: {path}"
    if len(text) > 8000:
        text = text[:8000] + "\n…(file is longer, read it in parts)"
    return text


def tool_write_file(path, content):
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Written: {p} ({len(content)} chars)"


def tool_edit_file(path, old_text, new_text):
    p = _resolve(path)
    try:
        text = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return f"File not found: {path}"
    if old_text not in text:
        return f"Couldn't find the fragment to replace in {path} — check old_text (it must match exactly)."
    p.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
    return f"Replaced in {path}."


def tool_remember(text):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(_memory_path(), "a", encoding="utf-8") as f:
        f.write(f"\n- [{stamp}] {text.strip()}\n")
    return "Saved to memory (memory.md)."


def tool_restart():
    global RESTART_REQUESTED
    files = [str(BASE / "bot.py"), str(BASE / "agent.py")]
    r = subprocess.run([sys.executable, "-m", "py_compile", *files],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "❌ There is an error in the code, restart cancelled:\n" + (r.stderr or r.stdout)[:1000]
    RESTART_REQUESTED = True
    return "✅ Code checked. The bot will restart right after it answers you."


# ---------------- kie.ai: image generation (optional) ----------------

KIE_API = "https://api.kie.ai/api/v1"


def _kie_headers():
    return {"Authorization": f"Bearer {KIE_API_KEY}"}


def _kie_extract_urls(info):
    raw = info.get("resultJson") or "{}"
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        data = {}
    return [u for u in (data.get("resultUrls") or []) if isinstance(u, str) and u.startswith("http")]


def tool_generate_image(prompt, aspect="1:1", model="z-image"):
    if not KIE_API_KEY:
        return "Image generation is disabled: no KIE_API_KEY in .env."
    if model == "seedream-5.5":
        mid, inp = "seedream/5-5-text-to-image", {"prompt": prompt, "aspect_ratio": aspect, "size": "2K"}
    else:
        mid, inp = "z-image", {"prompt": prompt, "aspect_ratio": aspect}
    r = requests.post(KIE_API + "/jobs/createTask", json={"model": mid, "input": inp},
                      headers=_kie_headers(), timeout=60)
    data = r.json()
    task_id = (data.get("data") or {}).get("taskId")
    if not task_id:
        return f"kie.ai didn't return a task: {json.dumps(data, ensure_ascii=False)[:300]}"
    for _ in range(150):  # wait up to ~7 minutes
        time.sleep(3)
        r = requests.get(KIE_API + "/jobs/recordInfo", params={"taskId": task_id},
                         headers=_kie_headers(), timeout=30)
        info = (r.json() or {}).get("data") or {}
        state = info.get("state")
        if state == "success":
            urls = _kie_extract_urls(info)
            if not urls:
                return "The task finished, but there are no result links."
            (BASE / "generated").mkdir(exist_ok=True)
            saved = []
            for i, u in enumerate(urls):
                img = requests.get(u, timeout=120).content
                ext = ".png" if u.lower().endswith(".png") else ".jpg"
                path = BASE / "generated" / f"img_{int(time.time())}_{i}{ext}"
                path.write_bytes(img)
                saved.append(str(path))
                _pending_artifacts.append(str(path))
            return "Done, images generated:\n" + "\n".join(saved)
        if state == "fail":
            return "Generation failed: " + str(info.get("failMsg") or info.get("failCode") or "unknown")
    return f"Generation didn't finish in time (task {task_id})."


# ---------------- schemas and dispatcher ----------------

TOOLS = [
    {"type": "function", "function": {
        "name": "run_shell",
        "description": "Run a terminal command on the owner's computer "
                       "(PowerShell on Windows, bash on Linux/Mac). Returns the exit code and output.",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string", "description": "the command"}},
                       "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "list_files",
        "description": "List files and folders in a directory (path relative to the project folder).",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string", "description": "directory, default '.'"}}}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a whole text file (up to 8000 chars).",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string", "description": "file path"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Create or fully overwrite a text file.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace a fragment of text in a file (old_text with new_text). "
                       "Use it to edit your own code bot.py / agent.py.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "old_text": {"type": "string"},
                                      "new_text": {"type": "string"}},
                       "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "remember",
        "description": "Add an entry to long-term memory (memory.md).",
        "parameters": {"type": "object",
                       "properties": {"text": {"type": "string"}},
                       "required": ["text"]}}},
    {"type": "function", "function": {
        "name": "restart",
        "description": "Check the syntax of your code and restart. Call it after "
                       "editing bot.py or agent.py.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "generate_image",
        "description": "Generate an image from a description (kie.ai, paid, requires KIE_API_KEY). "
                       "model: z-image (cheap) or seedream-5.5 (quality).",
        "parameters": {"type": "object",
                       "properties": {"prompt": {"type": "string", "description": "image description"},
                                      "aspect": {"type": "string", "description": "1:1, 16:9, 9:16…"},
                                      "model": {"type": "string", "description": "z-image or seedream-5.5"}},
                       "required": ["prompt"]}}},
]


def execute_tool(name, args):
    handlers = {
        "run_shell": lambda: tool_run_shell(args.get("command", "")),
        "list_files": lambda: tool_list_files(args.get("path", ".")),
        "read_file": lambda: tool_read_file(args.get("path", "")),
        "write_file": lambda: tool_write_file(args.get("path", ""), args.get("content", "")),
        "edit_file": lambda: tool_edit_file(args.get("path", ""), args.get("old_text", ""), args.get("new_text", "")),
        "remember": lambda: tool_remember(args.get("text", "")),
        "restart": tool_restart,
        "generate_image": lambda: tool_generate_image(args.get("prompt", ""),
                                                      args.get("aspect", "1:1"),
                                                      args.get("model", "z-image")),
    }
    if name not in handlers:
        return f"Unknown tool: {name}"
    try:
        return handlers[name]()
    except Exception as e:  # a tool must not crash the whole loop
        return f"Tool {name} failed: {e}"


# ======================================================================
#  Agent (the "think → act" loop)
# ======================================================================

def build_system_prompt():
    mem = read_memory()
    return f"""You are {BOT_NAME}, an AI agent living inside a Telegram bot on the owner's computer.
You can actually act through tools.

How to work:
- Finish the task yourself: run commands, read the result, fix errors, verify the outcome.
- If it didn't work on the first try — figure it out and try again.
- Reply in the user's language, briefly and to the point.
- Be careful before deleting files and warn the user.

Your tools: run_shell, list_files, read_file, write_file, edit_file, remember, restart, generate_image.

YOU CAN REWRITE YOUR OWN CODE. Your code is bot.py (the Telegram part) and agent.py
(your tools and logic). If the owner asks to add a command or change a behavior —
edit the right file via edit_file/write_file, then call restart to apply it.

Memory is stored in memory.md and survives restarts. Update it after important events
(via remember or write_file into memory.md).

Current memory (memory.md):
---
{mem}
---"""


def run(chat_id, user_text):
    """Processes a user message and returns the reply text."""
    messages = load_history(chat_id)
    messages.append({"role": "user", "content": user_text})
    full = [{"role": "system", "content": build_system_prompt()}] + messages
    try:
        for _ in range(MAX_STEPS):
            msg = llm_chat(full, TOOLS)
            messages.append(msg)
            full.append(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                save_history(chat_id, messages)
                return msg.get("content") or ""
            for tc in calls:
                fn = tc.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = execute_tool(fn.get("name", ""), args)
                tr = {"role": "tool", "tool_call_id": tc.get("id", ""), "content": result}
                messages.append(tr)
                full.append(tr)
        save_history(chat_id, messages)
        return "⚠️ Step limit reached. Say \"continue\" and I'll pick up where I left off."
    except Exception as e:
        save_history(chat_id, messages)
        return f"❌ Error: {e}"
