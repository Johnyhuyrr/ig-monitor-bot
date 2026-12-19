# IG Ban Monitor (free)

Checks your Instagram accounts every 30 min with a logged-out headless browser (GitHub Actions, free).
Telegram alert if one shows "Profile isn't available" twice in a row (banned/disabled).

## What you get on Telegram
- 🚨 `@name looks BANNED`: missing 2 checks in a row (~1 h worst case)
- ✅ `@name is back online`
- ⚠️ Instagram blocked the checker 3 runs in a row (accounts not being checked)
- 💓 daily "10/10 accounts alive", so if it stops arriving, the bot itself is down

Can't detect: shadowbans / action blocks (profile looks normal from outside).
A login wall or block counts as "unknown", never as a ban.

## Setup (one time, ~10 min)
1. **Telegram bot:** message @BotFather → `/newbot` → copy the token. Send your new bot any message,
   then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `"chat":{"id": ...}`.
2. **GitHub:** create a **public** repo (unlimited free Actions minutes) and push this folder.
   Your usernames are never in the repo: they live in a secret, and `state.json` only stores hashes.
3. Repo → Settings → Secrets and variables → Actions → add:
   `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `ACCOUNTS` (e.g. `acc1,acc2,acc3`).
4. Actions tab → ig-ban-monitor → Run workflow with **test** ticked → Telegram message arrives.
   Then run once without test and check the log: each account should say `alive`.

## Local run (PC)
```
set ACCOUNTS=acc1,acc2
set PLAYWRIGHT_BROWSERS_PATH=D:\Programs\ms-playwright
py -3.12 monitor.py --dry      (prints results, no Telegram, no state saved)
py -3.12 test_monitor.py       (logic tests)
```

## If GitHub's servers get blocked by Instagram
The log will show `unknown` for every account and you'll get the ⚠️ alert. Fallbacks:
run it on your PC with Task Scheduler (home IP works, tested), or swap in Apify (paid, see git history).
