#!/data/data/com.termux/files/usr/bin/bash
# Stop everything and start fresh (use after git pull or editing config.env).
cd "$(dirname "$0")/.." || exit 1
[ -f loop.pid ] && kill "$(cat loop.pid)" 2>/dev/null
rm -f loop.pid
pkill -f "python bot.py" 2>/dev/null
pkill -f "python monitor.py" 2>/dev/null
sleep 1
nohup bash phone/run_loop.sh >/dev/null 2>&1 &
echo "Restarted. Open your bot in Telegram and send /menu"
