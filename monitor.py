"""Instagram ban monitor (free version).

Every run: loads each watched profile page logged-out (plain HTTP by default,
or headless Chromium with CHECK_MODE=browser) and reads the page title:
  "Name (@username) • Instagram"    -> alive
  "Instagram" / "isn't available"   -> missing
  login page / anything else        -> unknown (ignored, never counts as a ban)
Works from home/mobile internet; Instagram blocks data-center IPs (GitHub).
An account missing FAIL_THRESHOLD runs in a row -> Telegram alert.

State goes in state.json, keyed by a hash of each username, so the public repo
never shows which accounts you watch.

Settings come from env vars or a local config.env (KEY=value lines, never committed):
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ACCOUNTS (comma-separated usernames).
Optional: HEARTBEAT_HOUR_UTC (default 3), CHECK_MODE (http | browser).

Usage:  python monitor.py            normal check
        python monitor.py --test     send a Telegram test message only
        python monitor.py --dry      check + print, no Telegram, no state write
"""
import hashlib
import html
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

FAIL_THRESHOLD = 2          # consecutive misses before alerting (2 x 30 min)
SCRAPER_FAIL_THRESHOLD = 3  # consecutive blind runs before "monitor can't check"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
ALIVE, MISSING, UNKNOWN = "alive", "missing", "unknown"


# ---------- pure logic (tested in test_monitor.py) ----------

def key(name):
    return hashlib.sha256(name.encode()).hexdigest()[:16]


def classify(username, title, body="", url=""):
    t = html.unescape(title or "").strip().lower()
    if "/accounts/login" in (url or "") or "/challenge" in (url or ""):
        return UNKNOWN
    if "(@%s)" % username.lower() in t:
        return ALIVE
    if t == "instagram" or "isn't available" in t or "isn’t available" in t or "page isn't available" in (body or "").lower():
        return MISSING
    return UNKNOWN


def evaluate(state, accounts, statuses, now):
    """Update state in place; return list of Telegram messages to send."""
    msgs = []
    accs = state.setdefault("accounts", {})
    statuses = statuses or {}
    seen = [statuses.get(n, UNKNOWN) for n in accounts]

    # Couldn't see anything, or every account "gone" at once -> monitor problem, not 10 bans.
    if accounts and (ALIVE not in seen):
        state["scraper_fails"] = state.get("scraper_fails", 0) + 1
        if state["scraper_fails"] == SCRAPER_FAIL_THRESHOLD:
            msgs.append("⚠️ IG monitor: Instagram blocked or failed the last %d checks. Accounts are "
                        "NOT being checked right now." % SCRAPER_FAIL_THRESHOLD)
        return msgs
    if state.get("scraper_fails", 0) >= SCRAPER_FAIL_THRESHOLD:
        msgs.append("✅ IG monitor: checks working again.")
    state["scraper_fails"] = 0

    for name in accounts:
        a = accs.setdefault(key(name), {"fails": 0, "down": False})
        s = statuses.get(name, UNKNOWN)
        if s == ALIVE:
            if a["down"]:
                msgs.append("✅ @%s is back online." % name)
            a["fails"], a["down"] = 0, False
        elif s == MISSING:
            a["fails"] += 1
            if a["fails"] == FAIL_THRESHOLD:
                a["down"] = True
                msgs.append("🚨 @%s looks BANNED / disabled: \"Profile isn't available\" in the last %d "
                            "checks.\n(If you renamed it, update the ACCOUNTS secret.)" % (name, FAIL_THRESHOLD))
        # UNKNOWN: leave streak untouched

    wanted = {key(n) for n in accounts}
    for gone in set(accs) - wanted:  # removed from watch list
        del accs[gone]

    hour = int(os.environ.get("HEARTBEAT_HOUR_UTC", "3"))
    today = now.strftime("%Y-%m-%d")
    if now.hour >= hour and state.get("last_heartbeat") != today:
        state["last_heartbeat"] = today
        down = [n for n in accounts if accs[key(n)]["down"]]
        unk = sum(1 for s in seen if s == UNKNOWN)
        msgs.append("💓 IG monitor daily: %d/%d accounts alive.%s%s" % (
            len(accounts) - len(down), len(accounts),
            (" Down: " + ", ".join("@" + d for d in down)) if down else "",
            (" (%d couldn't be checked this run)" % unk) if unk else ""))
    return msgs


# ---------- I/O ----------

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none", "Sec-Fetch-User": "?1", "Upgrade-Insecure-Requests": "1",
}


def check_profiles_http(accounts):
    import re
    out = {}
    for i, name in enumerate(accounts, 1):
        out[name] = UNKNOWN
        for _ in range(2):  # one retry on network hiccups
            try:
                req = urllib.request.Request("https://www.instagram.com/%s/" % name, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=30) as r:
                    page = r.read(400000).decode("utf-8", "replace")
                    m = re.search(r"<title[^>]*>([^<]*)", page)
                    out[name] = classify(name, m.group(1) if m else "", url=r.geturl())
                break
            except Exception as e:  # noqa: BLE001
                print("net error on account #%d:" % i, type(e).__name__)
                time.sleep(5)
        print("account #%d: %s" % (i, out[name]))
        time.sleep(4)  # be gentle
    return out


def check_profiles(accounts):
    if os.environ.get("CHECK_MODE", "http") != "browser":
        return check_profiles_http(accounts)
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(locale="en-US", viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        for i, name in enumerate(accounts, 1):
            title, body = "", ""
            for _ in range(2):  # one retry on navigation hiccups
                try:
                    page.goto("https://www.instagram.com/%s/" % name, wait_until="domcontentloaded", timeout=30000)
                    try:  # title settles after JS runs
                        page.wait_for_function(
                            "() => /\\(@|available/i.test(document.title)", timeout=12000)
                    except Exception:  # noqa: BLE001
                        pass
                    title = page.title()
                    body = page.inner_text("body")[:2000]
                    break
                except Exception as e:  # noqa: BLE001
                    print("nav error on account #%d:" % i, type(e).__name__)
                    time.sleep(3)
            out[name] = classify(name, title, body)
            print("account #%d: %s" % (i, out[name]))  # no usernames: repo logs are public
            time.sleep(4)  # be gentle
        browser.close()
    return out


def telegram(text):
    url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TELEGRAM_BOT_TOKEN"]
    data = json.dumps({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30).read()


def load_config():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # emoji-safe on Windows consoles
    load_config()
    if "--test" in sys.argv:
        telegram("👋 IG ban monitor test message: Telegram works.")
        print("sent")
        return
    dry = "--dry" in sys.argv
    accounts = [a.strip().lstrip("@").lower() for a in os.environ["ACCOUNTS"].split(",") if a.strip()]
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    statuses = check_profiles(accounts)
    msgs = evaluate(state, accounts, statuses, datetime.now(timezone.utc))
    for m in msgs:
        print("MSG:", m) if dry else telegram(m)
    if not dry:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
