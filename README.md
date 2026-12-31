<div align="center">

<img src="assets/logipulse.svg" width="96" height="96" alt="LogiPulse Logo" />

# LogiPulse

### The Native **Logi Options+** Experience for Linux

*Pure-Python HID++ 2.0 Daemon • Frameless Studio UI • 4-Way Gestures • Smart Actions • Multi-PC Flow & Clipboard Sync*

<p>
  <a href="https://github.com/datye2/logipulse/releases/latest">
    <img src="https://img.shields.io/github/v/release/datye2/logipulse?style=for-the-badge&color=00f5d4&labelColor=1b1d20" alt="Latest Release" />
  </a>
  <img src="https://img.shields.io/badge/Linux-Ubuntu%2024.04%2B-E95420?style=for-the-badge&logo=ubuntu&logoColor=white&labelColor=1b1d20" alt="Ubuntu Linux" />
  <img src="https://img.shields.io/badge/Display-Wayland%20%26%20X11-00d4ff?style=for-the-badge&labelColor=1b1d20" alt="Wayland and X11" />
  <img src="https://img.shields.io/badge/Protocol-HID%2B%2B%202.0-00f0b5?style=for-the-badge&labelColor=1b1d20" alt="HID++ 2.0" />
  <img src="https://img.shields.io/badge/Daemon-Pure%20Python%20Stdlib-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=1b1d20" alt="Pure Python" />
</p>

<p>
  <a href="#-quick-install-deb-package">Download .deb</a> •
  <a href="#-visual-tour">Screenshots</a> •
  <a href="#-multi-pc-flow--clipboard-sync">Multi-PC Flow</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-build-from-source">Build from Source</a>
</p>

<br />

<img src="docs/screenshots/ui-buttons.png" width="95%" alt="LogiPulse Buttons & Gestures Studio UI" />

</div>

---

## ✨ Why LogiPulse?

Logitech's official **Logi Options+** is only available on Windows and macOS. **LogiPulse** brings the complete studio experience natively to Linux — combining a lightweight, zero-dependency **Python HID++ 2.0 daemon** (`~0.1% CPU`, `~23 MB RAM`) with a sleek **Graphite dark UI**, floating **OSD HUD**, and **dynamic battery tray icon**.

Tested on **Logitech MX Master 3S** over Bluetooth LE & Logi Bolt (Ubuntu 24.04 LTS, GNOME 46 Wayland & X11).

---

## 📸 Visual Tour

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/ui-scroll.png" alt="Point & Scroll" />
      <br />
      <strong>Point &amp; Scroll — MagSpeed SmartShift &amp; 8000 DPI</strong>
      <br />
      <sub>Live 200–8000 DPI slider, SmartShift threshold, Ratchet/Free-Spin toggle &amp; Hi-Res scrolling</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/ui-smartactions.png" alt="Smart Actions Macro Builder" />
      <br />
      <strong>Smart Actions — Multi-Step Macro Builder</strong>
      <br />
      <sub>Chain keystrokes, typed text, delays &amp; Linux shell commands with 1-click Test Run</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/screenshots/ui-flow.png" width="88%" alt="Logitech Flow Multi-Computer" />
      <br />
      <strong>Flow (Multi-Computer) — Screen-Edge Easy-Switch &amp; Clipboard Sync</strong>
      <br />
      <sub>Visual screen arrangement (Left/Right/Top/Bottom), dwell delay, Ctrl guard, LAN/Tailscale peer sync &amp; headless Mini PC agent</sub>
    </td>
  </tr>
</table>

---

## 🚀 Feature Highlights

| Category | Capabilities |
| :--- | :--- |
| **Buttons & 4-Way Gestures** | Remap Middle Click, Top Mode-Shift, Thumb Wheel, Forward, Back & Gesture Button. Includes 1-click presets (*Workspaces*, *Media & Volume*, *Pan & Zoom*, *Arrows*), *On Release* or *Continuous* mode, plus a `+ 1 Key` step-by-step shortcut composer for OS-reserved combos like `Ctrl+Alt+T`. |
| **MagSpeed & 8000 DPI** | Hardware Darkfield DPI (`200–8000`, step `50`), SmartShift auto-disengage sensitivity (`0x2111`), Ratchet / Free-Spin toggle, Hi-Res smooth scrolling (`0x2121`), and independent invert toggles. |
| **DPI Shift (Precision Hold)** | Hold any assigned button to drop to precision DPI (e.g. `400 DPI` for KiCad / CAD routing) and auto-restore on release. |
| **Smart Actions** | Multi-step macro engine combining keypress chords, text typing, millisecond delays, and arbitrary Linux commands. |
| **Per-App Auto-Profiles** | Automatically switches mouse profiles based on the active window (VS Code, KiCad, Terminal, Browser...) via the bundled GNOME 45–48 Wayland extension (`logipulse-focus@logipulse`) + X11 fallback. |
| **Multi-PC Flow + Clipboard** | Move cursor to a screen edge to switch MX Master 3S via HID++ `0x1814` (`ChangeHost`) and push clipboard text over LAN or Tailscale. Works natively on both **GNOME Wayland** and **X11** (`libX11`). |
| **OSD HUD & Dynamic Tray** | Click-through translucent HUD toast on DPI / SmartShift / Profile / Flow events, low-battery notifications, and live battery icon in the system tray. |
| **Backup & Migration** | Export/Import full JSON config backups and 1-click export to `/etc/logid.cfg`. |

---

## 📦 Quick Install (`.deb` Package)

Install on any Ubuntu / Debian (amd64) laptop or PC with **2 commands** — no Node.js, npm, or Python pip packages required:

```bash
wget https://github.com/datye2/logipulse/releases/download/v1.0.0/logipulse_1.0.0_amd64.deb
sudo apt install ./logipulse_1.0.0_amd64.deb
```

**What the `.deb` sets up automatically:**
- Self-contained app & daemon in `/opt/logipulse/` (Electron runtime bundled)
- `/etc/udev/rules.d/99-logipulse.rules` for passwordless `/dev/hidraw*` & `/dev/uinput` access
- `logipulse-daemon.service` (`systemd --user`, auto-started on login)
- Desktop menu launcher **LogiPulse** + CLI commands `logipulse` and `logipulse-flow-agent`

> **Tip:** If you previously used `logiops` (`logid`), disable it so it doesn't fight over button remaps:
> ```bash
> sudo systemctl disable --now logid
> ```

---

## 🔀 Multi-PC Flow & Clipboard Sync

**Prerequisites:**
1. Pair your MX Master 3S on **Channel 1** (PC 1) and **Channel 2** (PC 2).
2. Ensure both PCs can reach each other over **LAN** or **Tailscale** on TCP port `47623`.

### Option A — Full LogiPulse on Both PCs *(Recommended)*
1. Install `logipulse_1.0.0_amd64.deb` on both PCs.
2. Open **LogiPulse → Flow** on both PCs:
   - **Shared Token**: Use the **exact same token** on both PCs.
   - **Peer IP**: Enter PC 2's IP on PC 1, and PC 1's IP on PC 2 (Port `47623`).
   - **Target Channel**: `Channel 2 (Host 1)` on PC 1, `Channel 1 (Host 0)` on PC 2.
   - **Screen Arrangement**: Opposite edges (`Right ↔ Left` or `Top ↔ Bottom`).
3. Click **Save Flow Config** → **Test Ping Peer** → toggle **Flow ON**.

### Option B — Headless Agent on Secondary Linux PC
For a lightweight secondary machine (e.g. Mini PC) without Electron:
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

> **Display server notes:**
> - **GNOME Wayland**: Click **Enable GNOME Bridge** in the **Flow** tab. On first install, log out & log back in once so GNOME Shell loads `logipulse-focus@logipulse`.
> - **X11**: Works immediately via native `libX11.so.6` cursor polling — no extension or logout needed.
> - **Clipboard**: Automatically uses `wl-clipboard` / `xclip` / `xsel` if installed, or falls back seamlessly to Ubuntu's built-in GTK3 (`PyGObject`).

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Mouse["MX Master 3S<br/>(Bluetooth LE / Logi Bolt)"]
    Daemon["Pure-Python Daemon<br/>HID++ 2.0 • uinput • Flow<br/>(127.0.0.1:47621)"]
    UI["Electron Studio UI<br/>OSD HUD • Battery Tray"]
    Edge["Edge Monitor<br/>GNOME Wayland Ext / X11 libX11"]
    Peer["Secondary Linux PC<br/>LogiPulse or Headless Agent<br/>(0.0.0.0:47623 + X-Flow-Token)"]

    Mouse <-->|"HID++ 2.0 (/dev/hidraw*)"| Daemon
    Daemon -->|"Virtual Keys / Clicks (/dev/uinput)"| OS["Linux Desktop"]
    Daemon <-->|"REST + SSE (Localhost Only)"| UI
    Edge -->|"Dwell + Ctrl Guard"| Daemon
    Daemon <-->|"Clipboard + Ping (LAN / Tailscale)"| Peer
```

- **Security Boundary**: The configuration & Smart Actions API is strictly bound to `127.0.0.1:47621`. Only the minimal `/flow/ping` and `/flow/clipboard` endpoints listen on `0.0.0.0:47623`, protected by `X-Flow-Token`.
- **Resource Footprint**: Verified over a 10-minute soak test — daemon idle **0.1% CPU / 23 MB RAM**, Electron main **0.1% CPU / 202 MB RAM**, flat SSE payload `< 2.4 KB`.

---

## 🛠️ Build from Source

```bash
git clone https://github.com/datye2/logipulse.git
cd logipulse

# Install Electron dependencies
cd app && npm install && cd ..

# Install user desktop launcher & systemd service
./scripts/install-desktop.sh
systemctl --user enable --now logipulse-daemon
./scripts/launch-app.sh

# Build self-contained .deb package -> dist/logipulse_1.0.0_amd64.deb
./scripts/build-deb.sh 1.0.0
```

---

## 🔧 Troubleshooting

- **Firewall (`ufw`) blocking Flow / Clipboard**: `sudo ufw allow 47623/tcp`
- **Live daemon logs**: `journalctl --user -u logipulse-daemon -f`
- **Restart daemon**: `systemctl --user restart logipulse-daemon`
- **Uninstall `.deb`**: `sudo apt remove logipulse`
