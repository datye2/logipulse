"""
Profile, Smart Actions & Configuration Store for LogiPulse (Schema v2).
Persists to ~/.config/logi-options-linux/config.json with automatic v1 -> v2 migration.
"""

import copy
import json
import os
import uuid
from typing import Any, Dict, List, Optional

CONFIG_DIR = os.path.expanduser("~/.config/logi-options-linux")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")


def default_smart_actions() -> List[Dict[str, Any]]:
    return [
        {
            "id": "sa-google-selection",
            "name": "Search Selection on Web",
            "icon": "globe",
            "description": "Copies selected text and opens a Google search tab",
            "steps": [
                {"type": "keypress", "keys": ["KEY_LEFTCTRL", "KEY_C"]},
                {"type": "delay", "ms": 90},
                {
                    "type": "command",
                    "command": 'q="$(wl-paste -n 2>/dev/null || xclip -o -selection clipboard 2>/dev/null || true)"; [ -n "$q" ] && xdg-open "https://www.google.com/search?q=$(python3 -c \'import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))\' "$q")"',
                },
            ],
        },
        {
            "id": "sa-copy-switch-paste",
            "name": "Copy -> Alt+Tab -> Paste",
            "icon": "copy",
            "description": "Copies current selection, switches to previous window, and pastes",
            "steps": [
                {"type": "keypress", "keys": ["KEY_LEFTCTRL", "KEY_C"]},
                {"type": "delay", "ms": 80},
                {"type": "keypress", "keys": ["KEY_LEFTALT", "KEY_TAB"]},
                {"type": "delay", "ms": 180},
                {"type": "keypress", "keys": ["KEY_LEFTCTRL", "KEY_V"]},
            ],
        },
        {
            "id": "sa-screenshot",
            "name": "Interactive Screenshot",
            "icon": "camera",
            "description": "Opens GNOME interactive screenshot overlay",
            "steps": [
                {"type": "keypress", "keys": ["KEY_SYSRQ"]},
            ],
        },
        {
            "id": "sa-quick-terminal",
            "name": "Open Terminal Here",
            "icon": "terminal",
            "description": "Launches your default Ubuntu terminal emulator",
            "steps": [
                {"type": "command", "command": "x-terminal-emulator || gnome-terminal"},
            ],
        },
    ]


def default_profiles() -> List[Dict[str, Any]]:
    return [
        {
            "id": "default",
            "name": "All Applications (Default)",
            "icon": "mouse",
            "description": "Balanced everyday setup across all desktop apps",
            "app_matches": [],
            "dpi": 1600,
            "dpi_presets": [800, 1200, 1600, 2400, 4000],
            "smartshift": {
                "enabled": True,
                "threshold": 15,
                "torque": 25,
                "fixed_mode": 2,
            },
            "hires_scroll": {
                "hires": True,
                "invert": False,
            },
            "thumbwheel": {
                "mode": "default",
                "invert": False,
                "threshold": 15,
                "left_keys": ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"],
                "right_keys": ["KEY_LEFTCTRL", "KEY_TAB"],
            },
            "buttons": {
                "0x00C4": {
                    "label": "Mode Shift Button",
                    "type": "ToggleSmartShift",
                },
                "0x00C3": {
                    "label": "Gesture Button",
                    "type": "Gestures",
                    "mode": "OnRelease",
                    "threshold": 50,
                    "click": {"type": "Keypress", "keys": ["KEY_LEFTMETA"]},
                    "gestures": {
                        "Up": {"type": "Keypress", "keys": ["KEY_UP"]},
                        "Down": {"type": "Keypress", "keys": ["KEY_DOWN"]},
                        "Left": {"type": "Keypress", "keys": ["KEY_LEFT"]},
                        "Right": {"type": "Keypress", "keys": ["KEY_RIGHT"]},
                    },
                },
                "0x0056": {
                    "label": "Forward Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_V"],
                },
                "0x0053": {
                    "label": "Back Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_C"],
                },
                "0x0052": {
                    "label": "Middle Click",
                    "type": "Default",
                },
            },
        },
        {
            "id": "coding",
            "name": "Coding & Terminal",
            "icon": "code",
            "description": "Auto-activates in VS Code, IDEs & Terminals — tab wheel & workspace gestures",
            "app_matches": ["code", "cursor", "vscodium", "jetbrains", "pycharm", "clion", "idea", "kitty", "alacritty", "gnome-terminal", "wezterm"],
            "dpi": 1800,
            "dpi_presets": [1000, 1400, 1800, 2600],
            "smartshift": {
                "enabled": True,
                "threshold": 18,
                "torque": 35,
                "fixed_mode": 2,
            },
            "hires_scroll": {
                "hires": True,
                "invert": False,
            },
            "thumbwheel": {
                "mode": "tabs",
                "invert": False,
                "threshold": 18,
                "left_keys": ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"],
                "right_keys": ["KEY_LEFTCTRL", "KEY_TAB"],
            },
            "buttons": {
                "0x00C4": {
                    "label": "Mode Shift Button",
                    "type": "ToggleSmartShift",
                },
                "0x00C3": {
                    "label": "Gesture Button",
                    "type": "Gestures",
                    "mode": "OnRelease",
                    "threshold": 55,
                    "click": {"type": "Keypress", "keys": ["KEY_LEFTMETA"]},
                    "gestures": {
                        "Up": {"type": "Keypress", "keys": ["KEY_LEFTMETA", "KEY_UP"]},
                        "Down": {"type": "Keypress", "keys": ["KEY_LEFTMETA", "KEY_DOWN"]},
                        "Left": {"type": "Keypress", "keys": ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_LEFT"]},
                        "Right": {"type": "Keypress", "keys": ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_RIGHT"]},
                    },
                },
                "0x0056": {
                    "label": "Forward Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_V"],
                },
                "0x0053": {
                    "label": "Back Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_C"],
                },
                "0x0052": {
                    "label": "Middle Click",
                    "type": "Default",
                },
            },
        },
        {
            "id": "creative",
            "name": "KiCad, CAD & Media",
            "icon": "palette",
            "description": "Precision DPI, zoom thumbwheel & media/CAD controls (KiCad, GIMP, Blender, VLC)",
            "app_matches": ["kicad", "pcbnew", "eeschema", "gimp", "inkscape", "blender", "freecad", "vlc", "mpv", "spotify"],
            "dpi": 1200,
            "dpi_presets": [500, 1200, 2000],
            "smartshift": {
                "enabled": False,
                "threshold": 25,
                "torque": 60,
                "fixed_mode": 2,
            },
            "hires_scroll": {
                "hires": True,
                "invert": False,
            },
            "thumbwheel": {
                "mode": "zoom",
                "invert": False,
                "threshold": 15,
                "left_keys": ["KEY_LEFTCTRL", "KEY_MINUS"],
                "right_keys": ["KEY_LEFTCTRL", "KEY_EQUAL"],
            },
            "buttons": {
                "0x00C4": {
                    "label": "Mode Shift Button",
                    "type": "DPIShift",
                    "shift_dpi": 450,
                },
                "0x00C3": {
                    "label": "Gesture Button",
                    "type": "Gestures",
                    "mode": "OnRelease",
                    "threshold": 55,
                    "click": {"type": "Keypress", "keys": ["KEY_PLAYPAUSE"]},
                    "gestures": {
                        "Up": {"type": "Keypress", "keys": ["KEY_VOLUMEUP"]},
                        "Down": {"type": "Keypress", "keys": ["KEY_VOLUMEDOWN"]},
                        "Left": {"type": "Keypress", "keys": ["KEY_PREVIOUSSONG"]},
                        "Right": {"type": "Keypress", "keys": ["KEY_NEXTSONG"]},
                    },
                },
                "0x0056": {
                    "label": "Forward Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_Z"],
                },
                "0x0053": {
                    "label": "Back Button",
                    "type": "Keypress",
                    "keys": ["KEY_LEFTCTRL", "KEY_Z"],
                },
                "0x0052": {
                    "label": "Middle Click",
                    "type": "Default",
                },
            },
        },
    ]


class ConfigStore:
    def __init__(self, path: str = CONFIG_PATH):
        self.path = path
        self.data: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict) and loaded.get("profiles"):
                    self.data = self._migrate(loaded)
                    self.save()
                    return
            except Exception:
                pass

        self.data = {
            "version": 2,
            "active_profile_id": "default",
            "settings": {
                "auto_switch_app": False,
                "osd_enabled": True,
                "low_battery_notify": True,
            },
            "flow": {
                "enabled": False,
                "edge": "right",
                "target_host": 1,
                "dwell_ms": 250,
                "require_ctrl": False,
                "sync_clipboard": True,
                "peer_host": "100.77.204.4",
                "peer_port": 47623,
                "token": uuid.uuid4().hex[:12],
            },
            "smart_actions": default_smart_actions(),
            "profiles": default_profiles(),
        }
        self.save()

    def _migrate(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        raw["version"] = 2
        raw.setdefault(
            "settings",
            {
                "auto_switch_app": False,
                "osd_enabled": True,
                "low_battery_notify": True,
            },
        )
        raw["settings"].setdefault("auto_switch_app", False)
        raw["settings"].setdefault("osd_enabled", True)
        raw["settings"].setdefault("low_battery_notify", True)

        flow = raw.setdefault("flow", {})
        flow.setdefault("enabled", False)
        flow.setdefault("edge", "right")
        flow.setdefault("target_host", 1)
        flow.setdefault("dwell_ms", 250)
        flow.setdefault("require_ctrl", False)
        flow.setdefault("sync_clipboard", True)
        flow.setdefault("peer_host", "100.77.204.4")
        flow.setdefault("peer_port", 47623)
        if not flow.get("token"):
            flow["token"] = uuid.uuid4().hex[:12]

        if "smart_actions" not in raw or not isinstance(raw["smart_actions"], list):
            raw["smart_actions"] = default_smart_actions()

        default_map = {p["id"]: p for p in default_profiles()}
        for p in raw.get("profiles", []):
            pid = p.get("id", "")
            tmpl = default_map.get(pid, {})
            if "app_matches" not in p:
                p["app_matches"] = copy.deepcopy(tmpl.get("app_matches", []))
            ss = p.setdefault("smartshift", {})
            ss.setdefault("enabled", True)
            ss.setdefault("threshold", 15)
            ss.setdefault("torque", 25)
            ss.setdefault("fixed_mode", 2)
            tw = p.setdefault("thumbwheel", {})
            tw.setdefault("mode", "default")
            tw.setdefault("invert", False)
            tw.setdefault("threshold", 15)
            tw.setdefault("left_keys", ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"])
            tw.setdefault("right_keys", ["KEY_LEFTCTRL", "KEY_TAB"])
        return raw

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.path)

    def update_settings(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        settings = self.data.setdefault("settings", {})
        for k in ("auto_switch_app", "osd_enabled", "low_battery_notify"):
            if k in patch:
                settings[k] = bool(patch[k])
        self.save()
        return settings

    def get_flow_config(self) -> Dict[str, Any]:
        return self.data.setdefault("flow", {})

    def update_flow_config(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        flow = self.data.setdefault("flow", {})
        if "enabled" in patch:
            flow["enabled"] = bool(patch["enabled"])
        if "edge" in patch and patch["edge"] in ("left", "right", "top", "bottom"):
            flow["edge"] = patch["edge"]
        if "target_host" in patch:
            flow["target_host"] = max(0, min(2, int(patch["target_host"])))
        if "dwell_ms" in patch:
            flow["dwell_ms"] = max(80, min(1500, int(patch["dwell_ms"])))
        if "require_ctrl" in patch:
            flow["require_ctrl"] = bool(patch["require_ctrl"])
        if "sync_clipboard" in patch:
            flow["sync_clipboard"] = bool(patch["sync_clipboard"])
        if "peer_host" in patch:
            flow["peer_host"] = str(patch["peer_host"]).strip()
        if "peer_port" in patch:
            flow["peer_port"] = max(1024, min(65535, int(patch["peer_port"])))
        if "token" in patch:
            flow["token"] = str(patch["token"]).strip()
        self.save()
        return flow

    def get_active_profile(self) -> Dict[str, Any]:
        active_id = self.data.get("active_profile_id", "default")
        for p in self.data.get("profiles", []):
            if p.get("id") == active_id:
                return p
        return self.data["profiles"][0]

    def set_active_profile(self, profile_id: str) -> Optional[Dict[str, Any]]:
        for p in self.data.get("profiles", []):
            if p.get("id") == profile_id:
                self.data["active_profile_id"] = profile_id
                self.save()
                return p
        return None

    def match_profile_for_app(self, app_identifier: str) -> str:
        """Find first profile whose app_matches substring matches app_identifier, else 'default'."""
        needle = (app_identifier or "").lower().strip()
        if needle:
            for p in self.data.get("profiles", []):
                matches = p.get("app_matches") or []
                for pat in matches:
                    p_clean = pat.strip().lower()
                    if p_clean and p_clean in needle:
                        return p["id"]
        # Fallback to 'default' if present, else first profile
        for p in self.data.get("profiles", []):
            if p.get("id") == "default":
                return "default"
        return self.data["profiles"][0]["id"]

    def update_profile(self, profile_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for idx, p in enumerate(self.data.get("profiles", [])):
            if p.get("id") == profile_id:
                merged = copy.deepcopy(p)
                for k, v in patch.items():
                    if k == "id":
                        continue
                    if isinstance(v, dict) and isinstance(merged.get(k), dict) and k != "buttons":
                        merged[k].update(v)
                    else:
                        merged[k] = v
                self.data["profiles"][idx] = merged
                self.save()
                return merged
        return None

    def create_profile(
        self,
        name: str,
        clone_from_id: Optional[str] = None,
        icon: str = "layers",
        app_matches: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        base = None
        if clone_from_id:
            for p in self.data.get("profiles", []):
                if p.get("id") == clone_from_id:
                    base = copy.deepcopy(p)
                    break
        if base is None:
            base = copy.deepcopy(self.get_active_profile())
        base["id"] = f"prof-{uuid.uuid4().hex[:8]}"
        base["name"] = name.strip() or "Custom Profile"
        base["icon"] = icon
        base["description"] = "Custom user profile"
        base["app_matches"] = app_matches if app_matches is not None else []
        self.data["profiles"].append(base)
        self.save()
        return base

    def delete_profile(self, profile_id: str) -> bool:
        profiles = self.data.get("profiles", [])
        if len(profiles) <= 1 or profile_id == "default":
            return False
        new_profiles = [p for p in profiles if p.get("id") != profile_id]
        if len(new_profiles) == len(profiles):
            return False
        self.data["profiles"] = new_profiles
        if self.data.get("active_profile_id") == profile_id:
            self.data["active_profile_id"] = new_profiles[0]["id"]
        self.save()
        return True

    # --- Smart Actions CRUD ---
    def get_smart_action(self, action_id: str) -> Optional[Dict[str, Any]]:
        for sa in self.data.get("smart_actions", []):
            if sa.get("id") == action_id:
                return sa
        return None

    def create_smart_action(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        sa = {
            "id": f"sa-{uuid.uuid4().hex[:8]}",
            "name": (payload.get("name") or "New Smart Action").strip(),
            "icon": payload.get("icon") or "zap",
            "description": (payload.get("description") or "Custom multi-step macro").strip(),
            "steps": payload.get("steps") or [],
        }
        self.data.setdefault("smart_actions", []).append(sa)
        self.save()
        return sa

    def update_smart_action(self, action_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        actions = self.data.setdefault("smart_actions", [])
        for idx, sa in enumerate(actions):
            if sa.get("id") == action_id:
                updated = copy.deepcopy(sa)
                for k in ("name", "icon", "description", "steps"):
                    if k in payload:
                        updated[k] = payload[k]
                actions[idx] = updated
                self.save()
                return updated
        return None

    def delete_smart_action(self, action_id: str) -> bool:
        actions = self.data.get("smart_actions", [])
        new_list = [s for s in actions if s.get("id") != action_id]
        if len(new_list) == len(actions):
            return False
        self.data["smart_actions"] = new_list
        self.save()
        return True

    def import_config(self, imported: Dict[str, Any]) -> bool:
        if not isinstance(imported, dict) or not imported.get("profiles"):
            return False
        self.data = self._migrate(copy.deepcopy(imported))
        self.save()
        return True

    def export_logid_cfg(self, device_name: str = "MX Master 3S") -> str:
        """Generate a valid /etc/logid.cfg snippet from the currently active profile."""
        p = self.get_active_profile()
        ss = p.get("smartshift", {})
        hr = p.get("hires_scroll", {})
        tw = p.get("thumbwheel", {})
        lines = [
            "devices:",
            "({",
            f'  name: "{device_name}";',
            f'  dpi: {int(p.get("dpi", 1600))};',
            "  smartshift:",
            "  {",
            f'    on: {"true" if ss.get("enabled", True) else "false"};',
            f'    threshold: {int(ss.get("threshold", 15))};',
            f'    torque: {int(ss.get("torque", 25))};',
            "  };",
            "  hiresscroll:",
            "  {",
            f'    hires: {"true" if hr.get("hires", True) else "false"};',
            f'    invert: {"true" if hr.get("invert", False) else "false"};',
            "    target: false;",
            "  };",
            "  thumbwheel:",
            "  {",
            f'    divert: {"true" if tw.get("mode", "default") != "default" else "false"};',
            f'    invert: {"true" if tw.get("invert", False) else "false"};',
            "  };",
            "  buttons:",
            "  (",
        ]
        btn_entries: List[str] = []
        for cid_hex, bcfg in (p.get("buttons") or {}).items():
            btype = bcfg.get("type", "Default")
            if btype in ("Default", "None"):
                continue
            if btype == "ToggleSmartShift":
                btn_entries.append(
                    f"    {{ cid: {cid_hex.lower()}; action = {{ type: \"ToggleSmartShift\"; }}; }}"
                )
            elif btype == "CycleDPI":
                presets = ", ".join(str(x) for x in (p.get("dpi_presets") or [800, 1600, 2400]))
                btn_entries.append(
                    f"    {{ cid: {cid_hex.lower()}; action = {{ type: \"CycleDPI\"; dpis: [{presets}]; }}; }}"
                )
            elif btype == "Keypress" and bcfg.get("keys"):
                klist = ", ".join(f'"{k}"' for k in bcfg["keys"])
                btn_entries.append(
                    f"    {{ cid: {cid_hex.lower()}; action = {{ type: \"Keypress\"; keys: [{klist}]; }}; }}"
                )
            elif btype == "Gestures":
                g_items: List[str] = []
                for d_name in ("Up", "Down", "Left", "Right"):
                    g = (bcfg.get("gestures") or {}).get(d_name)
                    if g and g.get("keys"):
                        kl = ", ".join(f'"{k}"' for k in g["keys"])
                        g_items.append(
                            f'        {{ direction: "{d_name}"; mode: "OnRelease"; action = {{ type: "Keypress"; keys: [{kl}]; }}; }}'
                        )
                joined_g = ",\n".join(g_items)
                btn_entries.append(
                    f"    {{\n      cid: {cid_hex.lower()};\n      action =\n      {{\n        type: \"Gestures\";\n        gestures:\n        (\n{joined_g}\n        );\n      }};\n    }}"
                )
        lines.append(",\n".join(btn_entries))
        lines.extend(["  );", "});", ""])
        return "\n".join(lines)
