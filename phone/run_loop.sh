#!/data/data/com.termux/files/usr/bin/bash
# Runs a check every 30 min forever. Started by setup.sh and on boot (Termux:Boot).
cd "$(dirname "$0")/.." || exit 1
if [ -f loop.pid ] && kill -0 "$(cat loop.pid)" 2>/dev/null; then
  echo "monitor already running (pid $(cat loop.pid))"; exit 0
fi
echo $$ > loop.pid
termux-wake-lock 2>/dev/null   # keep CPU awake so Android doesn't freeze the loop
while true; do
  echo "--- $(date)" >> monitor.log
  python monitor.py >> monitor.log 2>&1
  tail -n 400 monitor.log > monitor.log.tmp && mv monitor.log.tmp monitor.log
  sleep 1800
done
