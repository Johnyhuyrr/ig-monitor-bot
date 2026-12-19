#!/data/data/com.termux/files/usr/bin/bash
# Quick status:  bash ~/ig-monitor-bot/phone/status.sh
cd "$(dirname "$0")/.." || exit 1
if [ -f loop.pid ] && kill -0 "$(cat loop.pid)" 2>/dev/null; then echo "RUNNING (pid $(cat loop.pid))"; else echo "NOT running -> bash phone/run_loop.sh &"; fi
tail -n 15 monitor.log 2>/dev/null
