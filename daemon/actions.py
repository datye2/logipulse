"""
Action, Smart Actions (Multi-Step Macro), DPI Shift & 4-Way Gesture Engine for LogiPulse.
"""

import logging
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set

from .hidpp import HIDPPDevice
from .uinput_emitter import UInputEmitter

log = logging.getLogger("logipulse.actions")


class ActionEngine:
    def __init__(
        self,
        emitter: UInputEmitter,
        emit_event: Callable[[str, Dict[str, Any]], None],
        resolve_smart_action: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None,
    ):
        self.emitter = emitter
        self.emit_event = emit_event
        self.resolve_smart_action = resolve_smart_action
        self.device: Optional[HIDPPDevice] = None
        self.profile: Dict[str, Any] = {}

        self._lock = threading.Lock()
        self._pressed_cids: Set[int] = set()

        # DPI Shift (Sniper Hold) state
        self._dpi_shift_cid: Optional[int] = None
        self._dpi_restore_val: Optional[int] = None

        # Gesture tracking state
        self._gesture_cid: Optional[int] = None
        self._gesture_dx: int = 0
        self._gesture_dy: int = 0
        self._gesture_fired_continuous: bool = False

        # Thumbwheel accumulator for stepped actions
        self._tw_accum: int = 0
        self._tw_last_ts: float = 0.0

    def bind(self, device: Optional[HIDPPDevice], profile: Dict[str, Any]) -> None:
        with self._lock:
            self.device = device
            self.profile = profile
            self._pressed_cids.clear()
            self._dpi_shift_cid = None
            self._dpi_restore_val = None
            self._gesture_cid = None
            self._gesture_dx = 0
            self._gesture_dy = 0
            self._gesture_fired_continuous = False
            self._tw_accum = 0

    def apply_profile_to_device(self, device: HIDPPDevice, profile: Dict[str, Any]) -> bool:
        """
        Push DPI, SmartShift, HiRes Wheel, Thumbwheel, and Button diversions to hardware.
        Returns True if the device accepted commands, or False if asleep (fast-fails in 0.35s
        instead of waiting 9s across 9 commands!).
        """
        self.bind(device, profile)

        # 1. DPI (also serves as fast 0.35s wake check!)
        dpi = profile.get("dpi")
        if dpi:
            if not device.set_dpi(int(dpi), timeout=0.35):
                log.info("Device did not respond to set_dpi (likely in BLE sleep); deferring hardware sync until wake.")
                return False

        # 2. SmartShift
        ss = profile.get("smartshift", {})
        if device.caps.smartshift_supported:
            device.set_smartshift(
                enabled=bool(ss.get("enabled", True)),
                threshold=int(ss.get("threshold", 15)),
                torque=int(ss.get("torque", 25)),
                fixed_mode=int(ss.get("fixed_mode", 2)),
            )

        # 3. HiRes Scroll
        hr = profile.get("hires_scroll", {})
        if device.caps.hires_supported:
            device.set_hires_wheel(
                hires=bool(hr.get("hires", True)),
                invert=bool(hr.get("invert", False)),
                target=False,
            )

        # 4. Thumbwheel
        tw = profile.get("thumbwheel", {})
        if device.caps.thumbwheel_supported:
            tw_mode = tw.get("mode", "default")
            divert_tw = tw_mode != "default"
            device.set_thumbwheel(divert=divert_tw, invert=bool(tw.get("invert", False)))

        # 5. Programmable Buttons (ReprogControlsV4)
        buttons_cfg: Dict[str, Any] = profile.get("buttons", {})
        known_configurable = [0x0052, 0x0053, 0x0056, 0x00C3, 0x00C4]
        for cid in known_configurable:
            cid_key = f"0x{cid:04X}"
            bcfg = buttons_cfg.get(cid_key)
            if not bcfg or bcfg.get("type", "Default") == "Default":
                device.set_cid_divert(cid, divert=False, raw_xy=False)
            elif bcfg.get("type") == "Gestures":
                device.set_cid_divert(cid, divert=True, raw_xy=True)
            else:
                device.set_cid_divert(cid, divert=True, raw_xy=False)
        return True

    def handle_buttons(self, active_cids: List[int]) -> None:
        current = set(active_cids)
        with self._lock:
            newly_pressed = current - self._pressed_cids
            newly_released = self._pressed_cids - current
            self._pressed_cids = current

        for cid in newly_pressed:
            self._on_button_down(cid)

        for cid in newly_released:
            self._on_button_up(cid)

    def _get_button_cfg(self, cid: int) -> Optional[Dict[str, Any]]:
        buttons = self.profile.get("buttons", {})
        return buttons.get(f"0x{cid:04X}")

    def _on_button_down(self, cid: int) -> None:
        cid_hex = f"0x{cid:04X}"
        bcfg = self._get_button_cfg(cid)
        self.emit_event("button_down", {"cid": cid_hex, "action": bcfg.get("type") if bcfg else "Default"})
        if not bcfg:
            return

        act_type = bcfg.get("type", "Default")
        if act_type == "Gestures":
            with self._lock:
                self._gesture_cid = cid
                self._gesture_dx = 0
                self._gesture_dy = 0
                self._gesture_fired_continuous = False
        elif act_type == "DPIShift":
            if self.device:
                shift_dpi = int(bcfg.get("shift_dpi", 400))
                restore = int(self.profile.get("dpi") or self.device.caps.current_dpi or 1600)
                with self._lock:
                    self._dpi_shift_cid = cid
                    self._dpi_restore_val = restore
                self.device.set_dpi(shift_dpi)
                self.emit_event("osd", {"icon": "target", "title": "DPI Shift (Precision)", "subtitle": f"{shift_dpi} DPI"})
                self.emit_event("action", {"source": cid_hex, "type": "DPIShift", "detail": f"Hold -> {shift_dpi} DPI"})
        else:
            self._execute_action(bcfg, source=cid_hex)

    def _on_button_up(self, cid: int) -> None:
        cid_hex = f"0x{cid:04X}"
        self.emit_event("button_up", {"cid": cid_hex})

        # Check DPI Shift release first
        restore_dpi: Optional[int] = None
        with self._lock:
            if self._dpi_shift_cid == cid:
                restore_dpi = self._dpi_restore_val
                self._dpi_shift_cid = None
                self._dpi_restore_val = None

        if restore_dpi is not None and self.device:
            self.device.set_dpi(restore_dpi)
            self.emit_event("osd", {"icon": "mouse", "title": "Pointer Speed Restored", "subtitle": f"{restore_dpi} DPI"})
            return

        # Check Gesture release
        with self._lock:
            if self._gesture_cid != cid:
                return
            dx = self._gesture_dx
            dy = self._gesture_dy
            fired_cont = self._gesture_fired_continuous
            self._gesture_cid = None
            self._gesture_dx = 0
            self._gesture_dy = 0
            self._gesture_fired_continuous = False

        bcfg = self._get_button_cfg(cid)
        if not bcfg or bcfg.get("type") != "Gestures":
            return

        if fired_cont:
            return

        threshold = max(15, int(bcfg.get("threshold", 50)))
        direction: Optional[str] = None
        if abs(dx) >= threshold or abs(dy) >= threshold:
            if abs(dx) >= abs(dy):
                direction = "Right" if dx > 0 else "Left"
            else:
                direction = "Down" if dy > 0 else "Up"

        if direction:
            gestures = bcfg.get("gestures", {})
            g_action = gestures.get(direction)
            self.emit_event("gesture", {"cid": cid_hex, "direction": direction, "dx": dx, "dy": dy})
            if g_action:
                self._execute_action(g_action, source=f"Gesture:{direction}")
        else:
            click_action = bcfg.get("click")
            self.emit_event("gesture", {"cid": cid_hex, "direction": "Click", "dx": dx, "dy": dy})
            if click_action:
                self._execute_action(click_action, source="Gesture:Click")

    def handle_raw_xy(self, dx: int, dy: int) -> None:
        fire_dir: Optional[str] = None
        bcfg: Optional[Dict[str, Any]] = None
        cid_hex = ""

        with self._lock:
            if self._gesture_cid is None:
                return
            self._gesture_dx += dx
            self._gesture_dy += dy
            cid = self._gesture_cid
            cid_hex = f"0x{cid:04X}"
            bcfg = self._get_button_cfg(cid)
            if bcfg and bcfg.get("mode") == "Continuous":
                step = max(20, int(bcfg.get("threshold", 50)))
                if abs(self._gesture_dx) >= step or abs(self._gesture_dy) >= step:
                    if abs(self._gesture_dx) >= abs(self._gesture_dy):
                        fire_dir = "Right" if self._gesture_dx > 0 else "Left"
                    else:
                        fire_dir = "Down" if self._gesture_dy > 0 else "Up"
                    self._gesture_dx = 0
                    self._gesture_dy = 0
                    self._gesture_fired_continuous = True

        if fire_dir and bcfg:
            g_action = (bcfg.get("gestures") or {}).get(fire_dir)
            self.emit_event("gesture", {"cid": cid_hex, "direction": fire_dir, "continuous": True})
            if g_action:
                self._execute_action(g_action, source=f"Gesture:{fire_dir}")

    def handle_thumbwheel(self, rot: int, status: int) -> None:
        tw = self.profile.get("thumbwheel", {})
        mode = tw.get("mode", "default")
        if mode == "default" or rot == 0:
            return

        now = time.monotonic()
        if now - self._tw_last_ts > 0.35:
            self._tw_accum = 0
        self._tw_last_ts = now
        self._tw_accum += rot

        threshold = max(5, int(tw.get("threshold", 15)))
        if abs(self._tw_accum) < threshold:
            return

        direction = 1 if self._tw_accum > 0 else -1
        self._tw_accum = 0

        if mode == "volume":
            key = "KEY_VOLUMEUP" if direction > 0 else "KEY_VOLUMEDOWN"
            self.emitter.send_keypress([key])
            self.emit_event("action", {"source": "Thumbwheel", "detail": key})
        elif mode == "brightness":
            key = "KEY_BRIGHTNESSUP" if direction > 0 else "KEY_BRIGHTNESSDOWN"
            self.emitter.send_keypress([key])
            self.emit_event("action", {"source": "Thumbwheel", "detail": key})
        elif mode == "zoom":
            key = "KEY_EQUAL" if direction > 0 else "KEY_MINUS"
            self.emitter.send_keypress(["KEY_LEFTCTRL", key])
            self.emit_event("action", {"source": "Thumbwheel", "detail": f"Ctrl+{key}"})
        elif mode == "tabs":
            keys = ["KEY_LEFTCTRL", "KEY_TAB"] if direction > 0 else ["KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_TAB"]
            self.emitter.send_keypress(keys)
            self.emit_event("action", {"source": "Thumbwheel", "detail": "+".join(keys)})
        elif mode == "workspaces":
            keys = (
                ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_RIGHT"]
                if direction > 0
                else ["KEY_LEFTCTRL", "KEY_LEFTALT", "KEY_LEFT"]
            )
            self.emitter.send_keypress(keys)
            self.emit_event("action", {"source": "Thumbwheel", "detail": "+".join(keys)})
        elif mode == "nav":
            keys = ["KEY_LEFTALT", "KEY_RIGHT"] if direction > 0 else ["KEY_LEFTALT", "KEY_LEFT"]
            self.emitter.send_keypress(keys)
            self.emit_event("action", {"source": "Thumbwheel", "detail": "+".join(keys)})
        elif mode == "custom":
            keys = tw.get("right_keys", []) if direction > 0 else tw.get("left_keys", [])
            if keys:
                sent = self.emitter.send_keypress(keys)
                self.emit_event("action", {"source": "Thumbwheel", "detail": "+".join(sent)})
        elif mode == "hscroll":
            self.emitter.send_scroll(horizontal=direction)

    def run_smart_action(self, sa: Dict[str, Any], source: str = "SmartAction") -> None:
        """Execute a multi-step Smart Action macro asynchronously."""
        def _worker() -> None:
            name = sa.get("name", "Smart Action")
            self.emit_event("osd", {"icon": "zap", "title": "Smart Action", "subtitle": name})
            self.emit_event("action", {"source": source, "type": "SmartAction", "detail": name})
            for step in sa.get("steps") or []:
                stype = step.get("type", "")
                if stype == "keypress":
                    keys = step.get("keys") or []
                    if keys:
                        self.emitter.send_keypress(keys)
                elif stype == "text":
                    txt = step.get("text") or ""
                    if txt:
                        self.emitter.type_text(txt)
                elif stype == "delay":
                    ms = max(10, min(10000, int(step.get("ms", 100))))
                    time.sleep(ms / 1000.0)
                elif stype == "command":
                    cmd = (step.get("command") or "").strip()
                    if cmd:
                        try:
                            subprocess.Popen(cmd, shell=True, start_new_session=True)
                        except Exception as exc:
                            log.error("SmartAction command failed (%s): %s", cmd, exc)
                elif stype == "dpi" and self.device:
                    dpi = int(step.get("dpi", 1600))
                    self.device.set_dpi(dpi)
                elif stype == "smartshift" and self.device:
                    self.device.toggle_smartshift_mode()

        threading.Thread(target=_worker, name="logipulse-smart-action", daemon=True).start()

    def _execute_action(self, action: Dict[str, Any], source: str = "") -> None:
        act_type = action.get("type", "None")
        if act_type in ("None", "Default"):
            return

        if act_type == "Keypress":
            keys = action.get("keys", [])
            if keys:
                sent = self.emitter.send_keypress(keys)
                self.emit_event("action", {"source": source, "type": "Keypress", "detail": "+".join(sent)})

        elif act_type == "SmartAction":
            sa_id = action.get("smart_action_id", "")
            if sa_id and self.resolve_smart_action:
                sa = self.resolve_smart_action(sa_id)
                if sa:
                    self.run_smart_action(sa, source=source)

        elif act_type == "ToggleSmartShift":
            if self.device:
                new_mode = self.device.toggle_smartshift_mode()
                mode_str = "Free-Spin Mode" if new_mode == 1 else "Ratchet Mode"
                self.emit_event("osd", {"icon": "wheel", "title": "MagSpeed Wheel", "subtitle": mode_str})
                self.emit_event("action", {"source": source, "type": "ToggleSmartShift", "detail": mode_str})

        elif act_type == "CycleDPI":
            if self.device:
                presets = sorted(int(x) for x in (self.profile.get("dpi_presets") or [800, 1200, 1600, 2400, 4000]))
                cur = self.device.caps.current_dpi
                next_dpi = presets[0]
                for p in presets:
                    if p > cur:
                        next_dpi = p
                        break
                self.device.set_dpi(next_dpi)
                self.profile["dpi"] = next_dpi
                self.emit_event("osd", {"icon": "dpi", "title": "Pointer Speed", "subtitle": f"{next_dpi} DPI"})
                self.emit_event("action", {"source": source, "type": "CycleDPI", "detail": f"{next_dpi} DPI"})

        elif act_type == "ChangeHost":
            if self.device:
                host_idx = int(action.get("host", 0))
                self.device.set_host(host_idx)
                self.emit_event("action", {"source": source, "type": "ChangeHost", "detail": f"Host {host_idx + 1}"})

        elif act_type == "Command":
            cmd = action.get("command", "").strip()
            if cmd:
                try:
                    subprocess.Popen(cmd, shell=True, start_new_session=True)
                    self.emit_event("action", {"source": source, "type": "Command", "detail": cmd})
                except Exception as exc:
                    log.error("Command failed (%s): %s", cmd, exc)
