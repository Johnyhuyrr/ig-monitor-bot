"""Telegram button UI + 30-min scheduler for the IG ban monitor. Run:  python bot.py

Buttons (private chat with the bot, admins only):
  📋 Status    live / banned / confirming for every account
  🔄 Check now run a full check immediately
  ➕ Add       send usernames, they're checked straight away
  ➖ Remove    tap an account, confirm
Alerts still go to every chat in TELEGRAM_CHAT_ID (you + agency channel).
ADMIN_IDS (comma-separated Telegram user ids) = who may use the buttons.
Defaults to the numeric ids in TELEGRAM_CHAT_ID (your private chat).
"""
import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.request
from datetime import datetime, timezone

import monitor as m

INTERVAL = 30 * 60
VALID = re.compile(r"^[a-z0-9._]{1,30}$")
OFFSET_FILE = os.path.join(m.HERE, "tg_offset.txt")
check_lock = threading.Lock()
pending = {}  # chat_id -> "add" while waiting for usernames

MENU = {"keyboard": [[{"text": "📋 Status"}, {"text": "🔄 Check now"}],
                     [{"text": "➕ Add"}, {"text": "➖ Remove"}]],
        "resize_keyboard": True, "is_persistent": True}


def tg(method, _timeout=40, **params):
    url = "https://api.telegram.org/bot%s/%s" % (os.environ["TELEGRAM_BOT_TOKEN"], method)
    req = urllib.request.Request(url, json.dumps(params).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=_timeout) as r:
        return json.load(r).get("result")


def say(chat, text, markup=MENU):
    try:
        tg("sendMessage", chat_id=chat, text=text, reply_markup=markup, disable_web_page_preview=True)
    except Exception as e:  # noqa: BLE001
        print("reply failed:", e)


def admins():
    raw = os.environ.get("ADMIN_IDS") or os.environ.get("TELEGRAM_CHAT_ID", "")
    return {int(x) for x in raw.replace(" ", "").split(",") if x.lstrip("-").isdigit() and not x.startswith("-")}


# ---------- views ----------

def status_text():
    accounts, state = m.load_accounts(), m.load_state()
    accs, now = state.get("accounts", {}), datetime.now(timezone.utc)
    if not accounts:
        return "No accounts yet. Tap ➕ Add."
    rows, live = [], 0
    for n in accounts:
        a = accs.get(m.key(n), {})
        if a.get("down"):
            since = a.get("down_since")
            rows.append("🔴 @%s banned%s" % (n, " (%s)" % m.fmt_duration(now - datetime.fromisoformat(since)) if since else ""))
        elif a.get("last") == m.MISSING:
            rows.append("🟠 @%s not found, confirming" % n)
        elif a.get("last") == m.ALIVE:
            rows.append("🟢 @%s" % n)
            live += 1
        else:
            rows.append("⚪ @%s not checked yet" % n)
    last = state.get("last_check")
    when = m.fmt_time(datetime.fromisoformat(last)) if last else "never"
    return "📋 %d/%d live\n\n%s\n\nLast check: %s" % (live, len(accounts), "\n".join(rows), when)


def remove_markup(accounts):
    rows = [[{"text": "❌ @" + n, "callback_data": "rm?" + n}] for n in accounts]
    return {"inline_keyboard": rows + [[{"text": "Cancel", "callback_data": "cancel"}]]}


# ---------- actions ----------

def full_check(chat=None):
    if not check_lock.acquire(blocking=False):
        if chat:
            say(chat, "⏳ A check is already running, results in a minute.")
        return
    try:
        if chat:
            say(chat, "🔄 Checking all accounts…")
        m.run_check()
        if chat:
            say(chat, status_text())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        if chat:
            say(chat, "⚠️ Check failed, see monitor.log on the phone.")
    finally:
        check_lock.release()


def add_accounts(chat, text):
    names = [m.clean_name(x) for x in re.split(r"[,\s]+", text) if x.strip()]
    good = [n for n in names if VALID.match(n)]
    bad = [n for n in names if not VALID.match(n)]
    accounts = m.load_accounts()
    new = [n for n in good if n not in accounts]
    if new:
        m.save_accounts(accounts + new)
    lines = []
    if new:
        lines.append("➕ Added, checking now:")
        for n, s in m.check_profiles(new).items():  # quick look; streaks start on the next full check
            icon = {"alive": "🟢 live", "missing": "🟠 not found right now"}.get(s, "⚪ couldn't check")
            lines.append("@%s %s" % (n, icon))
    dup = [n for n in good if n not in new]
    if dup:
        lines.append("Already watching: " + ", ".join("@" + n for n in dup))
    if bad:
        lines.append("Not valid usernames: " + ", ".join(bad))
    say(chat, "\n".join(lines) or "Nothing added.")


def on_callback(q):
    chat, data = q["message"]["chat"]["id"], q.get("data", "")
    mid = q["message"]["message_id"]
    tg("answerCallbackQuery", callback_query_id=q["id"])
    if q["from"]["id"] not in admins():
        return
    if data == "cancel":
        tg("editMessageText", chat_id=chat, message_id=mid, text="Cancelled.")
    elif data.startswith("rm?"):
        n = data[3:]
        tg("editMessageText", chat_id=chat, message_id=mid, text="Stop watching @%s?" % n,
           reply_markup={"inline_keyboard": [[{"text": "Yes, remove", "callback_data": "rm!" + n},
                                              {"text": "No", "callback_data": "cancel"}]]})
    elif data.startswith("rm!"):
        n = data[3:]
        m.save_accounts([a for a in m.load_accounts() if a != n])
        tg("editMessageText", chat_id=chat, message_id=mid, text="➖ Removed @%s." % n)


def on_message(msg):
    chat, uid = msg["chat"]["id"], msg.get("from", {}).get("id")
    text = (msg.get("text") or "").strip()
    if msg["chat"].get("type") != "private":
        return  # alerts only in groups/channels; buttons work in your private chat
    if uid not in admins():
        say(chat, "This bot is private.", markup={"remove_keyboard": True})
        return
    if text in ("/start", "/menu", "menu"):
        pending.pop(chat, None)
        say(chat, "👋 IG ban monitor. Use the buttons below.")
    elif text == "📋 Status":
        say(chat, status_text())
    elif text == "🔄 Check now":
        threading.Thread(target=full_check, args=(chat,), daemon=True).start()
    elif text == "➕ Add":
        pending[chat] = "add"
        say(chat, "Send the username(s) to add.\nSeveral at once is fine: name1, name2 (links work too).",
            markup={"force_reply": True, "input_field_placeholder": "username"})
    elif text == "➖ Remove":
        accounts = m.load_accounts()
        if accounts:
            say(chat, "Tap the account to stop watching:", markup=remove_markup(accounts))
        else:
            say(chat, "No accounts to remove.")
    elif pending.pop(chat, None) == "add":
        threading.Thread(target=add_accounts, args=(chat, text), daemon=True).start()
    else:
        say(chat, "Use the buttons below 👇")


# ---------- loops ----------

def trim_log(path=os.path.join(m.HERE, "monitor.log"), keep=200_000):
    """Keep monitor.log small (truncate in place so the shell's >> redirect keeps working)."""
    try:
        if os.path.getsize(path) > 1_000_000:
            with open(path, "r+b") as f:
                f.seek(-keep, 2)
                tail = f.read()
                f.seek(0)
                f.write(tail)
                f.truncate()
    except OSError:
        pass


def scheduler():
    while True:
        full_check()
        trim_log()
        time.sleep(INTERVAL)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    m.load_config()
    m.load_accounts()  # seed accounts.txt from config.env on first run
    tg("setMyCommands", commands=[{"command": "menu", "description": "Show the buttons"}])
    threading.Thread(target=scheduler, daemon=True).start()
    offset = int(open(OFFSET_FILE).read()) if os.path.exists(OFFSET_FILE) else 0
    print("bot running; admins:", len(admins()))
    while True:
        try:
            updates = tg("getUpdates", _timeout=60, offset=offset, timeout=50,
                         allowed_updates=["message", "callback_query"])
            for u in updates or []:
                offset = u["update_id"] + 1
                with open(OFFSET_FILE, "w") as f:
                    f.write(str(offset))
                try:
                    if "callback_query" in u:
                        on_callback(u["callback_query"])
                    elif "message" in u:
                        on_message(u["message"])
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        except Exception as e:  # noqa: BLE001 - network drop etc.
            print("poll error:", type(e).__name__)
            time.sleep(10)


if __name__ == "__main__":
    main()
