# PROGRESS: IG Ban Monitor

## Current state (2026-12-19)
Free headless-browser version built and pushed to https://github.com/Johnyhuyrr/ig-monitor-bot (public).
(natgeo/nasa → alive, fake username → missing). Telegram secrets set + test message works from GitHub (chat id 7502731984). **ACCOUNTS secret still missing** (scheduled runs fail until set).

## Done
- `monitor.py`: Playwright logged-out profile check → alive/missing/unknown → miss streaks → Telegram
- `test_monitor.py`: 6 logic tests pass (classify, ban+recovery, unknown≠ban, block≠ban, hashed state, heartbeat)
- `.github/workflows/monitor.yml`: every 30 min, commits `state.json` when changed (daily commit = keepalive)
- Chromium for local runs in `D:\Programs\ms-playwright` (use Python 3.12: `py -3.12`)

## Next step
Set ACCOUNTS secret via `/d/Programs/gh/bin/gh.exe secret set ACCOUNTS -R Johnyhuyrr/ig-monitor-bot`, then trigger a real run.
Then first real run: confirm GitHub's datacenter IPs aren't login-walled (log should say `alive`).

## Open issues / unverified
- GitHub Actions IPs may get Instagram's login wall → all `unknown` → ⚠️ alert. Fallback: PC + Task Scheduler.
- Renamed account looks like a ban → alert text says update ACCOUNTS.
- Detection relies on page titles: "Name (@user) • Instagram" vs "Profile isn't available • Instagram".

## Key decisions
- Personal accounts → no official API. Plain HTTP can't tell real vs missing (tested); headless browser can.
- Dropped Apify (~$37/mo) for free headless check. Never logs in, so can't get watched accounts banned.
- Usernames only in GitHub secret; state.json keyed by sha256 hashes; public repo for free minutes.
- Alert after 2 consecutive misses; nothing-alive-at-once = checker problem, not mass ban.
