#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

mkdir -p "$HOME/.local/share/applications"
mkdir -p "$HOME/.config/systemd/user"

cat > "$HOME/.local/share/applications/logipulse.desktop" <<EOF
[Desktop Entry]
Name=LogiPulse
Comment=Logi Options+ for Linux (MX Master 3S & Logitech HID++ 2.0)
Exec=$ROOT_DIR/scripts/launch-app.sh
Icon=$ROOT_DIR/assets/logipulse.svg
Terminal=false
Type=Application
Categories=Utility;Settings;HardwareSettings;
StartupWMClass=logipulse
EOF

cat > "$HOME/.config/systemd/user/logipulse-daemon.service" <<EOF
[Unit]
Description=LogiPulse Pure-Python HID++ 2.0 Daemon
After=graphical-session.target

[Service]
Type=simple
WorkingDirectory=$ROOT_DIR
ExecStart=/usr/bin/python3 -m daemon.main
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

chmod +x "$ROOT_DIR/scripts/"*.sh
systemctl --user daemon-reload || true
echo "Installed desktop launcher: $HOME/.local/share/applications/logipulse.desktop"
echo "Installed user systemd service: $HOME/.config/systemd/user/logipulse-daemon.service"
echo "To auto-start the daemon on login: systemctl --user enable --now logipulse-daemon"
