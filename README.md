# IG Ban Monitor (free, runs on a spare Android phone)

Checks your Instagram accounts every 30 min (logged out, plain HTTP) and alerts on Telegram
if one disappears (banned/disabled). Needs home/mobile internet: Instagram blocks
cloud servers like GitHub Actions (tested 2026-12-20: all "unknown").

## What you get on Telegram
- 🚨 `BANNED: @name`: missing 2 checks in a row (~1 h worst case), with link + time
- ✅ `UNBANNED: @name`: back online, with how long it was down
- ⚠️ Instagram blocked the checker 3 runs in a row (accounts not being checked)
- 💓 daily "10/10 accounts alive", so if it stops arriving, the phone/loop is down

## Buttons (in your private chat with the bot)
📋 Status · 🔄 Check now · ➕ Add (send names/links, checked instantly) · ➖ Remove (tap + confirm).
Send `/menu` if the buttons are hidden. Only ADMIN_IDS can use them (default: the numeric ids in
TELEGRAM_CHAT_ID). The account list lives in `accounts.txt` on the phone (seeded from ACCOUNTS once).

Can't detect: shadowbans / action blocks (profile looks normal from outside).
A login wall or block counts as "unknown", never as a ban.

## Phone setup (Android)
1. Install **Termux** and **Termux:Boot** from **F-Droid** (the Play Store Termux is outdated).
   Open Termux:Boot once so it can auto-start the monitor after reboots.
2. Android settings → Apps → Termux (and Termux:Boot) → Battery → **Unrestricted / don't optimize**.
3. In Termux:
   ```
   pkg update -y && pkg install -y python git && git clone https://github.com/Johnyhuyrr/ig-monitor-bot ~/ig-monitor-bot
   ```
4. Create `~/ig-monitor-bot/config.env` (never committed):
   ```
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...            (comma-separated: you, a group, a channel @name or -100...)
   ACCOUNTS=acc1,acc2,acc3
   ```
5. `bash ~/ig-monitor-bot/phone/setup.sh`: sends a Telegram test and starts the bot.

Status: `bash ~/ig-monitor-bot/phone/status.sh`
Update / after editing config.env: `cd ~/ig-monitor-bot && git pull && bash phone/restart.sh`
Keep the phone on a charger and on Wi-Fi.

## Send to an agency channel
1. Create a Telegram channel (or group) → Administrators → add the bot → allow "Post messages".
2. Add the channel to `TELEGRAM_CHAT_ID`: `@yourchannel` for a public channel, or its `-100…` id
   for a private one (post anything in it, then open `https://api.telegram.org/bot<TOKEN>/getUpdates`).
3. Optional `TZ_OFFSET=+05:30` sets the timezone shown in messages (default IST).

## Offline alert (dead man's switch, free)
healthchecks.io → new check, period 30 min, grace 30 min → Integrations → Telegram.
Put its ping URL in config.env as `HEALTHCHECK_URL=https://hc-ping.com/...` and restart.
If the phone/bot stops pinging, healthchecks.io messages you.

## PC run (optional)
```
py -3.12 monitor.py --dry      (uses config.env or env vars; prints, no Telegram, no state)
py -3.12 test_monitor.py       (logic tests)
```
`CHECK_MODE=browser` uses headless Chromium (Playwright) instead of plain HTTP.
