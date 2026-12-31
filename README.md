# LogiPulse — Logi Options+ for Linux

A native **Logi Options+** desktop app and background daemon for Linux (**Ubuntu / GNOME Wayland & X11**), built with a **Pure-Python HID++ 2.0 Daemon** (zero external Python dependencies) and an **Electron Frameless Studio UI + OSD HUD + Dynamic Battery Tray**.

Tested on **Logitech MX Master 3S** over Bluetooth & Logi Bolt (Ubuntu 24.04 LTS, GNOME 46 Wayland & X11).

---

## Features

- **Logi Options+ Studio UI**: Frameless dark Graphite interface with Top & Side views of MX Master 3S, floating callout pills, searchable Action Drawer, and step-by-step shortcut composer (`+ 1 Key` & manual typing for OS-reserved shortcuts like `Ctrl+Alt+T`).
- **Buttons, Thumb Wheel & 4-Way Gestures**: Customize Middle Click, Mode Shift, Thumb Wheel, Forward, Back, and Gesture Button with presets (*Workspaces*, *Media & Volume*, *Pan & Zoom*, *Arrow Keys*) in *On Release* or *Continuous* mode.
- **MagSpeed SmartShift & 8000 DPI**: Live DPI slider (`200–8000 DPI`), SmartShift sensitivity, Ratchet / Free-Spin toggle, Hi-Res smooth scrolling (`0x2121`), and invert toggles.
- **Smart Actions (Multi-Step Macros)**: Visual macro builder chaining keystrokes, typed text, delays (`ms`), and Linux shell commands with **Test Run**.
- **DPI Shift (Precision Hold)**: Hold a button to drop to precision DPI (e.g. `400 DPI` for KiCad / CAD) and auto-restore on release.
- **Per-App Auto-Profile Switching**: Automatically switches mouse profiles based on the focused window (includes bundled GNOME 45–48 Wayland extension `logipulse-focus@logipulse` + X11 fallback).
- **Logitech Flow (Multi-PC Edge Switch + Clipboard Sync)**:
  - Move cursor to screen edge (`Left` / `Right` / `Top` / `Bottom`) with anti-accidental dwell delay and optional `Ctrl` hold to switch MX Master 3S via HID++ `0x1814` (`ChangeHost`).
  - Automatic plain-text **Clipboard Sync** across LAN or Tailscale (uses `wl-clipboard` / `xclip` / `xsel`, or falls back automatically to Ubuntu's built-in GTK3).
  - Works on **GNOME Wayland** (via bundled extension) and **X11** (native zero-dependency `libX11.so.6` cursor monitor).
  - Includes a standalone **Headless Flow Agent** (`logipulse-flow-agent`) for secondary Linux PCs without Electron.
- **Floating OSD HUD & Dynamic Tray Icon**: Click-through HUD toast on DPI/SmartShift/Profile/Flow changes, low-battery desktop notifications, and live battery indicator in the system tray.
- **Backup & Migration**: Export/Import JSON config backups and 1-click export to `/etc/logid.cfg`.

---

## Quick Install (`.deb` Package — Recommended)

Download the latest `.deb` from [GitHub Releases](https://github.com/datye2/logipulse/releases) and install with one command on Ubuntu / Debian:

```bash
sudo apt install ./logipulse_1.0.0_amd64.deb
```

The `.deb` automatically sets up:
- App & daemon under `/opt/logipulse/` (Electron runtime bundled — no Node.js/npm needed)
- `/etc/udev/rules.d/99-logipulse.rules` for `/dev/hidraw*` and `/dev/uinput` permissions
- `logipulse-daemon.service` (`systemd --user`, auto-started on login)
- Desktop menu entry **LogiPulse** + CLI commands `logipulse` and `logipulse-flow-agent`

> If you previously installed `logiops` (`logid`), disable it to avoid button remap conflicts:
> ```bash
> sudo systemctl disable --now logid
> ```

---

## Multi-PC Flow & Clipboard Sync Setup

**Prerequisites:**
- Pair your MX Master 3S on **Channel 1** (PC 1) and **Channel 2** (PC 2).
- Both PCs can reach each other over **LAN** or **Tailscale** on TCP port `47623`.

### Option A — Full LogiPulse on Both PCs (Recommended)
1. Install `logipulse_1.0.0_amd64.deb` on both PCs.
2. Open **LogiPulse → Flow** tab on both PCs and configure:
   - **Shared Token**: Set the **same token** on both PCs.
   - **Peer IP**: Enter PC 2's IP on PC 1, and PC 1's IP on PC 2 (Port `47623`).
   - **Target Easy-Switch Channel**: `Channel 2 (Host 1)` on PC 1, `Channel 1 (Host 0)` on PC 2.
   - **Screen Arrangement**: Opposite edges (`Right ↔ Left` or `Top ↔ Bottom`).
3. Click **Save Flow Config** → **Test Ping Peer** → enable **Flow**.

### Option B — Headless Agent on Secondary Linux PC
If the second PC doesn't need the GUI:
```bash
logipulse-flow-agent \
  --edge left \
  --target-host 0 \
  --dwell-ms 250 \
  --peer <PC1_IP> \
  --port 47623 \
  --peer-port 47623 \
  --token <SHARED_TOKEN>
```

> **GNOME Wayland note**: Click **Enable GNOME Bridge** in the **Flow** tab. On first installation, log out and log back in once so GNOME Shell loads `logipulse-focus@logipulse`. On **X11**, edge detection works immediately via `libX11`.

---

## Build from Source & Package `.deb`

```bash
git clone https://github.com/datye2/logipulse.git
cd logipulse

# Install Electron dependencies
cd app && npm install && cd ..

# Run locally
./scripts/install-desktop.sh
systemctl --user enable --now logipulse-daemon
./scripts/launch-app.sh

# Build self-contained .deb package (outputs to dist/logipulse_1.0.0_amd64.deb)
./scripts/build-deb.sh 1.0.0
```

---

## Architecture

- **`daemon/`** (Pure Python 3 stdlib):
  - `hidpp.py` — HID++ 2.0 protocol (`0x1814` ChangeHost, `0x1B04` SpecialKeys, `0x2111` SmartShift, `0x2121` HiResWheel, `0x2150` ThumbWheel, `0x2201` DPI, `0x1004` UnifiedBattery).
  - `uinput_emitter.py` & `actions.py` — Virtual keyboard/mouse injection, 4-way gestures, DPI Shift, and Smart Actions macro runner.
  - `flow.py` & `flow_agent.py` — Screen-edge monitor (GNOME Wayland extension + native X11 `libX11`), token-authenticated peer API (`0.0.0.0:47623`), LAN UDP discovery (`47622`), and clipboard sync.
  - `api_server.py` — Local-only (`127.0.0.1:47621`) REST & SSE event bus for the Electron UI.
- **`app/`** (Electron): Frameless main window, floating click-through OSD HUD, and dynamic battery system tray.

---

## Troubleshooting

- **Firewall (`ufw`) blocking Flow / Clipboard**: `sudo ufw allow 47623/tcp`
- **Daemon logs**: `journalctl --user -u logipulse-daemon -f`
- **Uninstall `.deb`**: `sudo apt remove logipulse`
