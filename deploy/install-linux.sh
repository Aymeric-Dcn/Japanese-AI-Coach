#!/bin/sh
# Installs Japanese Coach as a service on any Linux with systemd (old PC, Raspberry Pi…).
#   sh deploy/install-linux.sh                  the app on http://127.0.0.1:8000 (reach it with « tailscale serve »)
#   PORT=8080 sh deploy/install-linux.sh        another port
#   AUTO_UPDATE=0 sh deploy/install-linux.sh    without the nightly update from GitHub
# The service starts with the computer and restarts if it stops. Logs: journalctl -u japanese-coach -f
# Every night at 4:30 (or at the next start if it was off), « git pull »; the app restarts only if something changed.
set -e
DIR=$(cd "$(dirname "$0")/.." && pwd)
PORT=${PORT:-8000}
PYTHON=$(command -v python3 || true)
if [ -z "$PYTHON" ] || ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
    echo "Python 3.8 or newer is needed (python3 --version). On an old Raspberry Pi OS, install a recent one." >&2
    exit 1
fi
mkdir -p "$DIR/data"
sudo tee /etc/systemd/system/japanese-coach.service >/dev/null <<UNIT
[Unit]
Description=Japanese Coach
After=network-online.target
Wants=network-online.target

[Service]
User=$(id -un)
WorkingDirectory=$DIR
ExecStart=$PYTHON $DIR/server.py --port $PORT
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
if [ "${AUTO_UPDATE:-1}" != "0" ]; then
    USER_NAME=$(id -un)
    sudo tee /etc/systemd/system/japanese-coach-update.service >/dev/null <<UNIT
[Unit]
Description=Japanese Coach: update from GitHub
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$DIR
ExecStart=/bin/sh -c 'old=\$(runuser -u $USER_NAME -- git rev-parse HEAD); runuser -u $USER_NAME -- git pull --ff-only -q && [ "\$(runuser -u $USER_NAME -- git rev-parse HEAD)" != "\$old" ] && systemctl restart japanese-coach; true'
UNIT
    sudo tee /etc/systemd/system/japanese-coach-update.timer >/dev/null <<UNIT
[Unit]
Description=Japanese Coach: nightly update

[Timer]
OnCalendar=*-*-* 04:30
Persistent=true

[Install]
WantedBy=timers.target
UNIT
fi
sudo systemctl daemon-reload
sudo systemctl enable --now japanese-coach
if [ "${AUTO_UPDATE:-1}" != "0" ]; then
    sudo systemctl enable --now japanese-coach-update.timer
fi
sleep 2
systemctl --no-pager --lines=5 status japanese-coach || true
echo
echo "Japanese Coach runs on http://127.0.0.1:$PORT"
echo "To open it from your phone and PC (HTTPS, inside your tailnet only):  sudo tailscale serve --bg $PORT"
