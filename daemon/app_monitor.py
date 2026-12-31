"""
Active Application Window Monitor + GNOME Wayland Screen-Edge Detector for LogiFlow.
Supports:
1. GNOME Wayland (45/46/47/48) via lightweight bundled extension `logipulse-focus@logipulse`:
   - Writes focused window class to `$XDG_RUNTIME_DIR/logipulse-active-app.json` (event-driven, 0% idle CPU).
   - When `$XDG_RUNTIME_DIR/logipulse-flow-edge.cfg` exists (Flow enabled), monitors pointer edge dwell
     at 12.5 Hz using `global.get_pointer()` and writes `$XDG_RUNTIME_DIR/logipulse-flow-trigger.json`
     only after cursor stays at the target edge for `dwell_ms` (default 250ms) with 1.5s cooldown.
2. X11 / XWayland fallback via `xprop`.
"""

import json
import logging
import os
import re
import subprocess
from typing import Dict, Optional, Tuple

log = logging.getLogger("logipulse.appmon")

EXT_UUID = "logipulse-focus@logipulse"
EXT_DIR = os.path.expanduser(f"~/.local/share/gnome-shell/extensions/{EXT_UUID}")

EXT_METADATA = {
    "uuid": EXT_UUID,
    "name": "LogiPulse Active App & Flow Edge Bridge",
    "description": "Reports focused application and screen-edge dwell locally for LogiPulse per-app profiles and LogiFlow",
    "shell-version": ["45", "46", "47", "48"],
    "version": 2,
}

EXT_JS = """import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class LogiPulseFocusExtension extends Extension {
    enable() {
        const rdir = GLib.get_user_runtime_dir();
        this._appPath = GLib.build_filenamev([rdir, 'logipulse-active-app.json']);
        this._flowCfgPath = GLib.build_filenamev([rdir, 'logipulse-flow-edge.cfg']);
        this._flowTrigPath = GLib.build_filenamev([rdir, 'logipulse-flow-trigger.json']);

        this._sig = global.display.connect('notify::focus-window', () => this._syncApp());
        this._syncApp();

        this._flowCfg = null;
        this._lastCfgCheck = 0;
        this._edgeStartMs = 0;
        this._lastTriggerMs = 0;
        this._seq = 0;

        // Lightweight 80ms timer; does nothing when Flow is disabled (cfg file absent)
        this._flowTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 80, () => {
            this._tickFlow();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _syncApp() {
        try {
            const win = global.display.focus_window;
            const payload = JSON.stringify({
                wm_class: win ? (win.get_wm_class() || '') : '',
                app_id: win ? (win.get_gtk_application_id() || '') : '',
                title: win ? (win.get_title() || '') : '',
                ts: Date.now(),
            });
            GLib.file_set_contents(this._appPath, payload);
        } catch (_) {}
    }

    _reloadFlowCfg(nowMs) {
        if (nowMs - this._lastCfgCheck < 1000) return;
        this._lastCfgCheck = nowMs;
        try {
            const [ok, bytes] = GLib.file_get_contents(this._flowCfgPath);
            if (ok && bytes) {
                const txt = new TextDecoder().decode(bytes);
                this._flowCfg = JSON.parse(txt);
                return;
            }
        } catch (_) {}
        this._flowCfg = null;
        this._edgeStartMs = 0;
    }

    _getBounds() {
        const n = global.display.get_n_monitors();
        let minX = 0, minY = 0, maxX = 1920, maxY = 1080;
        if (n > 0) {
            minX = 1e9; minY = 1e9; maxX = -1e9; maxY = -1e9;
            for (let i = 0; i < n; i++) {
                const g = global.display.get_monitor_geometry(i);
                if (g.x < minX) minX = g.x;
                if (g.y < minY) minY = g.y;
                if (g.x + g.width > maxX) maxX = g.x + g.width;
                if (g.y + g.height > maxY) maxY = g.y + g.height;
            }
        }
        return { minX, minY, maxX, maxY };
    }

    _tickFlow() {
        const nowMs = Date.now();
        this._reloadFlowCfg(nowMs);
        const cfg = this._flowCfg;
        if (!cfg || !cfg.enabled) return;

        const cooldown = cfg.cooldown_ms || 1500;
        if (nowMs - this._lastTriggerMs < cooldown) {
            this._edgeStartMs = 0;
            return;
        }

        const [x, y, mods] = global.get_pointer();
        if (cfg.require_ctrl && !(mods & Clutter.ModifierType.CONTROL_MASK)) {
            this._edgeStartMs = 0;
            return;
        }

        const b = this._getBounds();
        const edge = cfg.edge || 'right';
        let atEdge = false;
        if (edge === 'left') atEdge = (x <= b.minX + 1);
        else if (edge === 'right') atEdge = (x >= b.maxX - 2);
        else if (edge === 'top') atEdge = (y <= b.minY + 1);
        else if (edge === 'bottom') atEdge = (y >= b.maxY - 2);

        if (!atEdge) {
            this._edgeStartMs = 0;
            return;
        }

        if (this._edgeStartMs === 0) {
            this._edgeStartMs = nowMs;
            return;
        }

        const dwell = cfg.dwell_ms || 250;
        if (nowMs - this._edgeStartMs >= dwell) {
            this._edgeStartMs = 0;
            this._lastTriggerMs = nowMs;
            this._seq += 1;
            try {
                GLib.file_set_contents(
                    this._flowTrigPath,
                    JSON.stringify({ seq: this._seq, edge, x, y, ts: nowMs })
                );
            } catch (_) {}
        }
    }

    disable() {
        if (this._sig) {
            global.display.disconnect(this._sig);
            this._sig = null;
        }
        if (this._flowTimer) {
            GLib.source_remove(this._flowTimer);
            this._flowTimer = 0;
        }
    }
}
"""


def runtime_app_file() -> str:
    rdir = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(rdir, "logipulse-active-app.json")


def install_gnome_extension_files() -> str:
    """Install the lightweight GNOME 45+ focus & Flow edge bridge extension files into ~/.local."""
    os.makedirs(EXT_DIR, exist_ok=True)
    meta_path = os.path.join(EXT_DIR, "metadata.json")
    js_path = os.path.join(EXT_DIR, "extension.js")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(EXT_METADATA, f, indent=2)
    with open(js_path, "w", encoding="utf-8") as f:
        f.write(EXT_JS)
    return EXT_DIR


def get_gnome_extension_status() -> Dict[str, object]:
    installed = os.path.exists(os.path.join(EXT_DIR, "extension.js"))
    enabled = False
    active_bridge = os.path.exists(runtime_app_file())
    try:
        res = subprocess.run(
            ["gnome-extensions", "info", EXT_UUID],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if res.returncode == 0 and ("STATE: ACTIVE" in res.stdout or "STATE: ENABLED" in res.stdout or "Enabled: Yes" in res.stdout):
            enabled = True
    except Exception:
        pass
    return {
        "uuid": EXT_UUID,
        "installed": installed,
        "enabled": enabled or active_bridge,
        "bridge_active": active_bridge,
        "note": "Active" if active_bridge else "Enable via button (or re-login once on Wayland if newly installed)",
    }


def enable_gnome_extension() -> Tuple[bool, str]:
    install_gnome_extension_files()
    try:
        # Disable + enable ensures updated v2 extension code reloads cleanly if already indexed
        subprocess.run(["gnome-extensions", "disable", EXT_UUID], capture_output=True, timeout=2.0, check=False)
        res = subprocess.run(
            ["gnome-extensions", "enable", EXT_UUID],
            capture_output=True,
            text=True,
            timeout=2.5,
            check=False,
        )
        if res.returncode == 0:
            return True, "Enabled logipulse-focus@logipulse (App Focus + Flow Edge Detection)"
        err = (res.stderr or res.stdout or "").strip()
        return False, err or "Extension files installed; GNOME Wayland requires re-login once to load new extensions."
    except Exception as exc:
        return False, str(exc)


def get_focused_app() -> Optional[str]:
    """Return lowercase active application identifier (wm_class or app_id), or None."""
    fpath = runtime_app_file()
    if os.path.exists(fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            wm_class = (data.get("wm_class") or "").strip()
            app_id = (data.get("app_id") or "").strip()
            combined = f"{wm_class} {app_id}".strip().lower()
            if combined:
                return combined
        except Exception:
            pass

    try:
        r1 = subprocess.run(
            ["xprop", "-root", "_NET_ACTIVE_WINDOW"],
            capture_output=True,
            text=True,
            timeout=0.4,
            check=False,
        )
        m = re.search(r"0x[0-9a-fA-F]+", r1.stdout or "")
        if m and m.group(0) != "0x0":
            wid = m.group(0)
            r2 = subprocess.run(
                ["xprop", "-id", wid, "WM_CLASS"],
                capture_output=True,
                text=True,
                timeout=0.4,
                check=False,
            )
            if r2.returncode == 0 and "=" in r2.stdout:
                rhs = r2.stdout.split("=", 1)[1].replace('"', "").strip().lower()
                if rhs:
                    return rhs
    except Exception:
        pass

    return None
