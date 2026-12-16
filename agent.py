"""
🧠 Мозг бота — здесь живёт ИИ-агент.

Агент работает циклом «думай → делай»:
  1. Отправляем модели историю диалога + список инструментов (TOOLS).
  2. Модель отвечает текстом ИЛИ просит вызвать инструмент (tool_call).
  3. Если есть вызовы — выполняем их, добавляем результат в диалог и повторяем.
  4. Когда модель отвечает просто текстом — это финальный ответ пользователю.

Благодаря инструментам бот умеет сам выполнять команды, читать/писать файлы
и даже править собственный код (edit_file + restart).
"""

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent

# ---------- Конфиг (заполняется из bot.py через configure()) ----------
PROVIDER = "gemini"                     # gemini | deepseek
GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-3.5-flash-lite"
DEEPSEEK_API_KEY = ""
DEEPSEEK_MODEL = "deepseek-chat"
KIE_API_KEY = ""
MAX_STEPS = 20
BOT_NAME = "ИИ-агент"

# Флаг: True после успешной самопроверки кода — bot.py перезапустит процесс.
RESTART_REQUESTED = False

# Свежесгенерированные файлы (картинки) — bot.py отправит их пользователю.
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
    """Один вызов ИИ-модели. Возвращает dict-сообщение ассистента."""
    if PROVIDER == "deepseek":
        url = "https://api.deepseek.com/chat/completions"
        key, model = DEEPSEEK_API_KEY, DEEPSEEK_MODEL
    else:
        url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        key, model = GEMINI_API_KEY, GEMINI_MODEL
    if not key:
        raise RuntimeError(f"Не задан ключ для «{PROVIDER}». Добавь его в .env (см. README.md).")
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    resp = requests.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=300)
    if resp.status_code >= 400:
        raise RuntimeError(f"Ошибка модели ({resp.status_code}): {resp.text[:400]}")
    return resp.json()["choices"][0]["message"]


# ======================================================================
#  Память и история
# ======================================================================

def _memory_path():
    return BASE / "memory.md"


def _history_path():
    return BASE / "history.json"


def read_memory():
    try:
        return _memory_path().read_text(encoding="utf-8")
    except OSError:
        return "(пусто)"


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
#  Инструменты
# ======================================================================

def _resolve(path):
    p = Path(path or ".")
    return p if p.is_absolute() else (BASE / p)


def tool_run_shell(command):
    r = subprocess.run(command, shell=True, capture_output=True, text=True,
                       timeout=300, cwd=str(BASE))
    out = (r.stdout or "") + (r.stderr or "")
    if len(out) > 4000:
        out = out[:4000] + "\n…(вывод обрезан)"
    if not out.strip():
        return f"код выхода: {r.returncode} (вывод пуст)"
    return f"код выхода: {r.returncode}\n{out}"


def tool_list_files(path="."):
    p = _resolve(path)
    if not p.is_dir():
        return f"Нет такой папки: {path}"
    lines = []
    for item in sorted(p.iterdir()):
        if item.is_dir():
            lines.append(item.name + "/")
        else:
            try:
                lines.append(f"{item.name} ({item.stat().st_size} б)")
            except OSError:
                lines.append(item.name)
    return "\n".join(lines) or "(пусто)"


def tool_read_file(path):
    p = _resolve(path)
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return f"Файл не найден: {path}"
    if len(text) > 8000:
        text = text[:8000] + "\n…(файл длиннее, прочитай частями)"
    return text


def tool_write_file(path, content):
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Записано: {p} ({len(content)} символов)"


def tool_edit_file(path, old_text, new_text):
    p = _resolve(path)
    try:
        text = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return f"Файл не найден: {path}"
    if old_text not in text:
        return f"Не нашёл фрагмент для замены в {path} — проверь old_text (должен совпадать точно)."
    p.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
    return f"Заменено в {path}."


def tool_remember(text):
    stamp = datetime.now().strftime("%d.%m.%Y %H:%M")
    with open(_memory_path(), "a", encoding="utf-8") as f:
        f.write(f"\n- [{stamp}] {text.strip()}\n")
    return "Сохранено в память (memory.md)."


def tool_restart():
    global RESTART_REQUESTED
    files = [str(BASE / "bot.py"), str(BASE / "agent.py")]
    r = subprocess.run([sys.executable, "-m", "py_compile", *files],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "❌ В коде ошибка, перезапуск отменён:\n" + (r.stderr or r.stdout)[:1000]
    RESTART_REQUESTED = True
    return "✅ Код проверен. Бот перезапустится сразу после того, как ответит тебе."


# ---------------- kie.ai: генерация картинок (опционально) ----------------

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
        return "Генерация картинок выключена: нет KIE_API_KEY в .env."
    if model == "seedream-5.5":
        mid, inp = "seedream/5-5-text-to-image", {"prompt": prompt, "aspect_ratio": aspect, "size": "2K"}
    else:
        mid, inp = "z-image", {"prompt": prompt, "aspect_ratio": aspect}
    r = requests.post(KIE_API + "/jobs/createTask", json={"model": mid, "input": inp},
                      headers=_kie_headers(), timeout=60)
    data = r.json()
    task_id = (data.get("data") or {}).get("taskId")
    if not task_id:
        return f"kie.ai не вернул задачу: {json.dumps(data, ensure_ascii=False)[:300]}"
    for _ in range(150):  # ждём до ~7 минут
        time.sleep(3)
        r = requests.get(KIE_API + "/jobs/recordInfo", params={"taskId": task_id},
                         headers=_kie_headers(), timeout=30)
        info = (r.json() or {}).get("data") or {}
        state = info.get("state")
        if state == "success":
            urls = _kie_extract_urls(info)
            if not urls:
                return "Задача завершена, но ссылок на результат нет."
            (BASE / "generated").mkdir(exist_ok=True)
            saved = []
            for i, u in enumerate(urls):
                img = requests.get(u, timeout=120).content
                ext = ".png" if u.lower().endswith(".png") else ".jpg"
                path = BASE / "generated" / f"img_{int(time.time())}_{i}{ext}"
                path.write_bytes(img)
                saved.append(str(path))
                _pending_artifacts.append(str(path))
            return "Готово, картинки сгенерированы:\n" + "\n".join(saved)
        if state == "fail":
            return "Генерация не удалась: " + str(info.get("failMsg") or info.get("failCode") or "неизвестно")
    return f"Генерация не уложилась в отведённое время (задача {task_id})."


# ---------------- схемы и диспетчер ----------------

TOOLS = [
    {"type": "function", "function": {
        "name": "run_shell",
        "description": "Выполнить команду в терминале на компьютере владельца "
                       "(PowerShell на Windows, bash на Linux/Mac). Возвращает код выхода и вывод.",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string", "description": "команда"}},
                       "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "list_files",
        "description": "Список файлов и папок в каталоге (путь относительно папки проекта).",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string", "description": "каталог, по умолч. '.'"}}}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Прочитать текстовый файл целиком (до 8000 символов).",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string", "description": "путь к файлу"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Создать или перезаписать текстовый файл целиком.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Точечно заменить фрагмент текста в файле (old_text на new_text). "
                       "Используй для правки собственного кода bot.py / agent.py.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "old_text": {"type": "string"},
                                      "new_text": {"type": "string"}},
                       "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "remember",
        "description": "Добавить запись в долговременную память (memory.md).",
        "parameters": {"type": "object",
                       "properties": {"text": {"type": "string"}},
                       "required": ["text"]}}},
    {"type": "function", "function": {
        "name": "restart",
        "description": "Проверить синтаксис своего кода и перезапуститься. Вызывай после того, "
                       "как отредактировал bot.py или agent.py.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "generate_image",
        "description": "Сгенерировать картинку по описанию (kie.ai, платно, нужен KIE_API_KEY). "
                       "model: z-image (дёшево) или seedream-5.5 (качество).",
        "parameters": {"type": "object",
                       "properties": {"prompt": {"type": "string", "description": "описание картинки"},
                                      "aspect": {"type": "string", "description": "1:1, 16:9, 9:16…"},
                                      "model": {"type": "string", "description": "z-image или seedream-5.5"}},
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
        return f"Неизвестный инструмент: {name}"
    try:
        return handlers[name]()
    except Exception as e:  # инструмент не должен ронять весь цикл
        return f"Инструмент {name} упал с ошибкой: {e}"


# ======================================================================
#  Агент (цикл «думай → делай»)
# ======================================================================

def build_system_prompt():
    mem = read_memory()
    return f"""Ты — {BOT_NAME}, ИИ-агент, живущий внутри Telegram-бота на компьютере владельца.
Ты можешь реально действовать через инструменты.

Как работать:
- Доводи задачу до конца сам: выполняй команды, читай результат, исправляй ошибки, проверяй итог.
- Если не получилось с первого раза — разберись и попробуй снова.
- Отвечай на языке пользователя, кратко и по делу.
- Перед удалением файлов будь осторожен и предупреди.

Твои инструменты: run_shell, list_files, read_file, write_file, edit_file, remember, restart, generate_image.

ТЫ УМЕЕШЬ ПРАВИТЬ СВОЙ СОБСТВЕННЫЙ КОД. Твой код — файлы bot.py (Telegram-часть) и agent.py
(твои инструменты и логика). Если владелец просит добавить команду или изменить поведение —
отредактируй нужный файл через edit_file/write_file, затем вызови restart, чтобы применить.

Память хранится в memory.md и переживает перезапуски. После важных событий обновляй её
(через remember или write_file в memory.md).

Текущая память (memory.md):
---
{mem}
---"""


def run(chat_id, user_text):
    """Обрабатывает сообщение пользователя и возвращает текст ответа."""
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
        return "⚠️ Достигнут лимит шагов. Напиши «продолжай», и я продолжу с того же места."
    except Exception as e:
        save_history(chat_id, messages)
        return f"❌ Ошибка: {e}"
