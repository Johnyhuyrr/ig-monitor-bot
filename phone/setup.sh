#!/data/data/com.termux/files/usr/bin/bash
# One-time phone setup. Run from Termux:  bash ~/ig-monitor-bot/phone/setup.sh
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
if [ ! -f config.env ]; then
  echo "config.env missing. Paste the config command from your Telegram bot first."; exit 1
fi
pkg install -y procps >/dev/null 2>&1 || true   # for pkill in restart.sh
echo "Sending Telegram test..."
python monitor.py --test
# auto-start after phone reboot (needs the Termux:Boot app, opened once)
mkdir -p ~/.termux/boot
printf '#!/data/data/com.termux/files/usr/bin/bash\nbash %s/phone/run_loop.sh >/dev/null 2>&1 &\n' "$DIR" > ~/.termux/boot/start-ig-monitor
chmod +x ~/.termux/boot/start-ig-monitor phone/*.sh
bash phone/restart.sh
echo "Monitor running: checks every 30 min. Log: $DIR/monitor.log"
