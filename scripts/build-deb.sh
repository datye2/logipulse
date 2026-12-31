#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-1.0.0}"
ARCH="amd64"
PKG_NAME="logipulse"
OUT_DIR="$ROOT_DIR/dist"
OUT_DEB="$OUT_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"

STAGE="$(mktemp -d /tmp/logipulse-deb-XXXXXX)"
chmod 755 "$STAGE"
trap 'rm -rf "$STAGE"' EXIT

echo "==> Staging ${PKG_NAME}_${VERSION}_${ARCH}.deb..."

mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/opt/logipulse/app/node_modules/electron" \
  "$STAGE/opt/logipulse/daemon" \
  "$STAGE/opt/logipulse/assets" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps" \
  "$STAGE/usr/lib/systemd/user" \
  "$STAGE/etc/udev/rules.d"

# 1. Copy daemon (exclude __pycache__)
cp -a "$ROOT_DIR/daemon/"*.py "$STAGE/opt/logipulse/daemon/"

# 2. Copy assets
cp -a "$ROOT_DIR/assets/." "$STAGE/opt/logipulse/assets/"
cp -a "$ROOT_DIR/assets/logipulse.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/logipulse.svg"

# 3. Copy Electron app + bundled Electron runtime
cp -a "$ROOT_DIR/app/main.js" "$ROOT_DIR/app/preload.js" "$ROOT_DIR/app/package.json" "$STAGE/opt/logipulse/app/"
cp -a "$ROOT_DIR/app/renderer" "$STAGE/opt/logipulse/app/"
cp -a "$ROOT_DIR/app/node_modules/electron/dist" "$STAGE/opt/logipulse/app/node_modules/electron/"
chmod 755 "$STAGE/opt/logipulse/app/node_modules/electron/dist/electron"

# 4. /usr/bin/logipulse launcher
cat > "$STAGE/usr/bin/logipulse" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
# Ensure user daemon is running before opening UI
systemctl --user start logipulse-daemon.service >/dev/null 2>&1 || true
exec /opt/logipulse/app/node_modules/electron/dist/electron \
  --no-sandbox \
  --ozone-platform-hint=auto \
  /opt/logipulse/app "$@"
EOF
chmod 755 "$STAGE/usr/bin/logipulse"

# 5. /usr/bin/logipulse-flow-agent (optional headless CLI)
cat > "$STAGE/usr/bin/logipulse-flow-agent" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cd /opt/logipulse
exec /usr/bin/python3 -m daemon.flow_agent "$@"
EOF
chmod 755 "$STAGE/usr/bin/logipulse-flow-agent"

# 6. udev rules for HID++ (/dev/hidraw*) & virtual input (/dev/uinput)
cat > "$STAGE/etc/udev/rules.d/99-logipulse.rules" <<'EOF'
KERNEL=="hidraw*", SUBSYSTEM=="hidraw", MODE="0660", GROUP="plugdev", TAG+="uaccess"
KERNEL=="uinput", MODE="0660", GROUP="input", TAG+="uaccess"
EOF
chmod 644 "$STAGE/etc/udev/rules.d/99-logipulse.rules"

# 7. Systemd user unit
cat > "$STAGE/usr/lib/systemd/user/logipulse-daemon.service" <<'EOF'
[Unit]
Description=LogiPulse Pure-Python HID++ 2.0 Daemon
After=graphical-session.target network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/logipulse
ExecStart=/usr/bin/python3 -m daemon.main
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
chmod 644 "$STAGE/usr/lib/systemd/user/logipulse-daemon.service"

# 8. Desktop entry
cat > "$STAGE/usr/share/applications/logipulse.desktop" <<'EOF'
[Desktop Entry]
Name=LogiPulse
Comment=Logi Options+ for Linux (MX Master 3S, Smart Actions & Flow)
Exec=/usr/bin/logipulse
Icon=logipulse
Terminal=false
Type=Application
Categories=Utility;Settings;HardwareSettings;
StartupWMClass=logipulse
EOF
chmod 644 "$STAGE/usr/share/applications/logipulse.desktop"

# 9. DEBIAN/control
INSTALLED_KB="$(du -sk "$STAGE/opt" "$STAGE/usr" "$STAGE/etc" | awk '{s+=$1} END {print s}')"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_KB}
Maintainer: LogiPulse <logipulse@local>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, libnss3, libxss1, libgbm1
Description: Logi Options+ clone for Linux (HID++ 2.0, Smart Actions & Flow)
 Pure-Python HID++ 2.0 daemon and desktop UI for Logitech MX Master mice on
 Linux with button remapping, 4-way gestures, Smart Actions, MagSpeed
 SmartShift, DPI Shift, per-app profiles, and multi-PC Flow with clipboard sync.
EOF

# 10. DEBIAN/postinst
cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e

# Reload udev rules for immediate hidraw/uinput access
if command -v udevadm >/dev/null 2>&1; then
  udevadm control --reload-rules || true
  udevadm trigger --subsystem-match=hidraw || true
  udevadm trigger --subsystem-match=misc || true
fi

# Enable user daemon globally for all desktop users
if command -v systemctl >/dev/null 2>&1; then
  systemctl --global enable logipulse-daemon.service >/dev/null 2>&1 || true
fi

# If installed via sudo, add installing user to plugdev/input and start daemon right away
if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
  usermod -aG plugdev,input "$SUDO_USER" >/dev/null 2>&1 || true
  USER_UID="$(id -u "$SUDO_USER" 2>/dev/null || true)"
  if [ -n "$USER_UID" ] && [ -S "/run/user/$USER_UID/bus" ]; then
    su - "$SUDO_USER" -c "XDG_RUNTIME_DIR=/run/user/$USER_UID DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$USER_UID/bus systemctl --user daemon-reload && XDG_RUNTIME_DIR=/run/user/$USER_UID DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$USER_UID/bus systemctl --user enable --now logipulse-daemon.service" >/dev/null 2>&1 || true
  fi
fi

# Refresh desktop launcher & icon cache
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi

echo "LogiPulse installed! Launch from the app menu or run: logipulse"
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

# 11. DEBIAN/prerm
cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/usr/bin/env bash
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --global disable logipulse-daemon.service >/dev/null 2>&1 || true
  fi
fi
EOF
chmod 755 "$STAGE/DEBIAN/prerm"

mkdir -p "$OUT_DIR"
echo "==> Building $OUT_DEB (zstd compression)..."
dpkg-deb --root-owner-group -Zzstd -z6 --build "$STAGE" "$OUT_DEB"
ls -lh "$OUT_DEB"
