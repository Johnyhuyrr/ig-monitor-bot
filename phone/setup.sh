#!/data/data/com.termux/files/usr/bin/bash
# One-time phone setup. Run from Termux:  bash ~/ig-monitor-bot/phone/setup.sh
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
if [ ! -f config.env ]; then
  echo "config.env missing. Paste the config command from your Telegram bot first."; exit 1
fi
echo "Sending Telegram test..."
python monitor.py --test
echo "Test check (no alerts sent):"
python monitor.py --dry
# auto-start after phone reboot (needs the Termux:Boot app, opened once)
mkdir -p ~/.termux/boot
printf '#!/data/data/com.termux/files/usr/bin/bash\nbash %s/phone/run_loop.sh >/dev/null 2>&1 &\n' "$DIR" > ~/.termux/boot/start-ig-monitor
chmod +x ~/.termux/boot/start-ig-monitor phone/run_loop.sh
nohup bash phone/run_loop.sh >/dev/null 2>&1 &
echo "Monitor running. Checks every 30 min. Log: $DIR/monitor.log"
