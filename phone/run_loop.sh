#!/data/data/com.termux/files/usr/bin/bash
# Keeps bot.py (buttons + 30-min checks) running forever; restarts it if it crashes.
# Started by setup.sh / restart.sh and on boot (Termux:Boot).
cd "$(dirname "$0")/.." || exit 1
if [ -f loop.pid ] && kill -0 "$(cat loop.pid)" 2>/dev/null; then
  echo "monitor already running (pid $(cat loop.pid))"; exit 0
fi
echo $$ > loop.pid
termux-wake-lock 2>/dev/null   # keep CPU awake so Android doesn't freeze it
while true; do
  echo "--- bot start $(date)" >> monitor.log
  python bot.py >> monitor.log 2>&1
  echo "--- bot exited $(date), restarting in 15s" >> monitor.log
  sleep 15
done
