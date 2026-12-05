#!/usr/bin/env bash
# install.sh – Installeert rooster-ics als systemd-dienst op Debian/Ubuntu
# Gebruik: sudo bash install.sh [--port 8765]

set -euo pipefail

PORT=${1:-8765}
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_FILE=/etc/systemd/system/rooster-ics.service

# Zoek Python met pymupdf
PYTHON=""
for py in python3.14 python3.13 python3.12 python3; do
  if command -v "$py" &>/dev/null && "$py" -c "import pymupdf" 2>/dev/null; then
    PYTHON=$(command -v "$py")
    break
  fi
done

if [ -z "$PYTHON" ]; then
  echo "⚠  Geen Python met pymupdf gevonden. Installeer via: pip install pymupdf"
  echo "   Of gebruik het Hermes-python: /home/hermes/.hermes/tools/python-3.14.9+20261021-linux-x64/bin/python3"
  PYTHON=$(command -v python3)
fi

echo "Gebruik Python: $PYTHON"
echo "App map: $APP_DIR"
echo "Poort:   $PORT"

cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Rooster-ICS – PDF naar agenda
After=network.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
ExecStart=$PYTHON $APP_DIR/server.py --port $PORT --host 0.0.0.0
Restart=on-failure
RestartSec=5
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now rooster-ics

echo ""
echo "✓ Dienst gestart. Open: http://$(hostname -I | awk '{print $1}'):$PORT"
echo "  Logs: journalctl -u rooster-ics -f"
