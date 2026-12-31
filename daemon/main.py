#!/usr/bin/env python3
"""
LogiPulse Daemon — Pure-Python HID++ 2.0 daemon for Logitech devices on Linux.
Features:
- Exclusive single-instance lock (prevents duplicate hidraw/uinput processing)
- Full HID++ 2.0 + /dev/uinput virtual keyboard/mouse
- Smart Actions (multi-step macros), DPI Shift, 4-Way Gestures
- Per-App Auto-Profile Switching (GNOME Wayland bridge + X11 fallback)
- Low-battery desktop alerts & live SSE event stream
"""

import argparse
import collections
import fcntl
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Deque, Dict, Optional, Tuple

from .actions import ActionEngine
from .api_server import EventBus, start_api_server
from .app_monitor import (
    enable_gnome_extension,
    get_focused_app,
    get_gnome_extension_status,
    install_gnome_extension_files,
)
from .config_store import ConfigStore
from .flow import FlowController
from .hidpp import HIDPPDevice, scan_logitech_hidraw
from .uinput_emitter import UInputEmitter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("logipulse.main")


def is_logid_running() -> bool:
    try:
        res = subprocess.run(
            ["systemctl", "is-active", "--quiet", "logid"],
            timeout=1.5,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def send_desktop_notification(title: str, body: str) -> None:
    try:
        subprocess.Popen(
            ["notify-send", "-a", "Logi Options+ Linux", title, body],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


class LogiPulseDaemon:
    def __init__(self, host: str = "127.0.0.1", port: int = 47621):
        self.host = host
        self.port = port
        self.running = True

        self.event_bus = EventBus()
        self.recent_logs: Deque[Dict[str, Any]] = collections.deque(maxlen=100)
        self.config = ConfigStore()
        self.emitter = UInputEmitter()
        self.actions = ActionEngine(
            self.emitter,
            self._emit_event,
            resolve_smart_action=self.config.get_smart_action,
        )

        self._dev_lock = threading.RLock()
        self.device: Optional[HIDPPDevice] = None
        self._cached_device_dict: Optional[Dict[str, Any]] = None
        self._cached_logid_conflict: bool = is_logid_running()
        self._cached_gnome_ext: Dict[str, Any] = get_gnome_extension_status()
        self._needs_hw_sync: bool = False
        self._hw_sync_event = threading.Event()
        self._switched_away_ts: float = 0.0
        self.server = None

        self.flow = FlowController(
            get_flow_cfg=self.config.get_flow_config,
            switch_host_cb=self.switch_host,
            emit_event=self._emit_event,
        )

        self.focused_app: str = ""
        self._low_bat_warned: bool = False

        # Pre-install GNOME focus bridge files so they're ready whenever user enables them
        try:
            install_gnome_extension_files()
        except Exception:
            pass

    def _emit_event(self, ev_type: str, data: Dict[str, Any]) -> None:
        if ev_type == "osd" and not self.config.data.get("settings", {}).get("osd_enabled", True):
            return
        if ev_type == "status":
            # Never store status snapshots in recent_logs (prevents exponential self-nesting)
            # and publish the flat status object directly (no double-wrapping).
            self.event_bus.publish("status", data)
            return

        # Keep recent_logs strictly flat and small
        if ev_type == "device_connected" and isinstance(data, dict):
            log_data: Dict[str, Any] = {
                "name": data.get("name"),
                "hidraw_path": data.get("hidraw_path"),
                "connection": data.get("connection"),
                "battery_percent": data.get("battery_percent"),
            }
        elif isinstance(data, dict):
            log_data = dict(data)
        else:
            log_data = {"value": str(data)}

        entry = {"ts": time.strftime("%H:%M:%S"), "type": ev_type, "data": log_data}
        if ev_type != "osd":
            self.recent_logs.append(entry)
        self.event_bus.publish(ev_type, entry)

    def _on_raw_log(self, msg: str) -> None:
        self._emit_event("hidpp", {"message": msg})

    def _on_battery_change(self, pct: int, status: str) -> None:
        self._check_low_battery(pct, status)
        self._emit_event("status", self.get_status())

    def _schedule_hw_sync(self) -> None:
        """Bind active profile in-memory immediately and trigger async hardware push."""
        prof = self.config.get_active_profile()
        self.actions.bind(self.device, prof)
        self._needs_hw_sync = True
        self._hw_sync_event.set()

    def _hw_sync_loop(self) -> None:
        while self.running:
            self._hw_sync_event.wait(timeout=1.0)
            self._hw_sync_event.clear()
            if not self.running or not self._needs_hw_sync:
                continue
            with self._dev_lock:
                if self.device and self.device._running:
                    prof = self.config.get_active_profile()
                    ok = self.actions.apply_profile_to_device(self.device, prof)
                    self._needs_hw_sync = not ok
                    self._sync_device_cache()

    def _on_device_wake(self) -> None:
        """Re-apply profile diversions immediately when mouse wakes from Bluetooth sleep."""
        log.info("Device wake/reconnect detected (0x1D4B) — scheduling profile hardware sync...")
        self._schedule_hw_sync()

    def _check_low_battery(self, pct: Optional[int], status: str) -> None:
        if pct is None:
            return
        if not self.config.data.get("settings", {}).get("low_battery_notify", True):
            return
        if pct <= 15 and status == "Discharging" and not self._low_bat_warned:
            self._low_bat_warned = True
            dev_name = self.device.caps.name if self.device else "Logitech Mouse"
            send_desktop_notification(f"{dev_name} Battery Low ({pct}%)", "Connect USB-C cable soon to recharge.")
        elif pct > 20 or status in ("Charging", "Full"):
            self._low_bat_warned = False

    def _sync_device_cache(self) -> None:
        dev = self.device
        self._cached_device_dict = dev.to_dict() if (dev and dev._running) else None

    def _on_disconnect(self, path: str) -> None:
        log.warning("Device disconnected: %s", path)
        with self._dev_lock:
            if self.device and self.device.discovered.path == path:
                self.device.close()
                self.device = None
            self._sync_device_cache()
        self._emit_event("device_disconnected", {"path": path})

    def force_rescan(self) -> bool:
        with self._dev_lock:
            if self.device is not None:
                self.device.close()
                self.device = None
            self._sync_device_cache()
        return self.scan_and_connect()

    def scan_and_connect(self) -> bool:
        with self._dev_lock:
            if self.device is not None and self.device._running:
                return True

            candidates = scan_logitech_hidraw()
            for cand in candidates:
                log.info("Probing %s (%s, %04X:%04X)...", cand.path, cand.name, cand.vid, cand.pid)
                dev = HIDPPDevice(
                    cand,
                    on_button_event=self.actions.handle_buttons,
                    on_raw_xy_event=self.actions.handle_raw_xy,
                    on_thumbwheel_event=self.actions.handle_thumbwheel,
                    on_battery_event=self._on_battery_change,
                    on_reconnect_event=self._on_device_wake,
                    on_disconnect=self._on_disconnect,
                    on_raw_log=self._on_raw_log,
                )
                if dev.open():
                    self.device = dev
                    self.flow.mark_reconnected()
                    log.info(
                        "Connected to %s on %s (HID++ %s, FW: %s, Battery: %s%%)",
                        dev.caps.name,
                        cand.path,
                        dev.caps.protocol_version,
                        dev.caps.firmware or "n/a",
                        dev.caps.battery_percent,
                    )
                    profile = self.config.get_active_profile()
                    self.actions.apply_profile_to_device(dev, profile)
                    self._check_low_battery(dev.caps.battery_percent, dev.caps.battery_status)
                    self._sync_device_cache()
                    dev_snapshot = self._cached_device_dict
                    break
            else:
                return False

        self._emit_event("device_connected", dev_snapshot)
        return True

    def activate_profile(self, profile_id: str, manual: bool = False) -> Optional[Dict[str, Any]]:
        cur_id = self.config.data.get("active_profile_id")
        prof = self.config.set_active_profile(profile_id)
        if prof is None:
            return None
        self._schedule_hw_sync()
        if cur_id != profile_id:
            self._emit_event("profile_changed", {"active_profile_id": profile_id, "name": prof.get("name"), "manual": manual})
            self._emit_event(
                "osd",
                {
                    "icon": "profile",
                    "title": "Profile Switched" if manual else "Auto Profile",
                    "subtitle": prof.get("name", profile_id),
                },
            )
        return prof

    def update_profile(self, profile_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        prof = self.config.update_profile(profile_id, patch)
        if prof is None:
            return None
        if profile_id == self.config.data.get("active_profile_id"):
            self._schedule_hw_sync()
        self._emit_event("config_updated", {"profile_id": profile_id})
        return prof

    def delete_profile(self, profile_id: str) -> bool:
        ok = self.config.delete_profile(profile_id)
        if ok:
            self._schedule_hw_sync()
        return ok

    def update_settings(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        settings = self.config.update_settings(patch)
        self._emit_event("settings_updated", settings)
        return settings

    def update_flow_config(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        flow_cfg = self.config.update_flow_config(patch)
        self.flow.sync_extension_config()
        self._emit_event("flow_updated", {"enabled": flow_cfg.get("enabled"), "edge": flow_cfg.get("edge")})
        return flow_cfg

    def enable_wayland_bridge(self) -> Tuple[bool, str]:
        ok, msg = enable_gnome_extension()
        self._cached_gnome_ext = get_gnome_extension_status()
        return ok, msg

    def import_config(self, body: Dict[str, Any]) -> bool:
        ok = self.config.import_config(body)
        if ok:
            self._schedule_hw_sync()
            self._emit_event("config_updated", {"imported": True})
        return ok

    def trigger_smart_action(self, sa_id: str) -> bool:
        sa = self.config.get_smart_action(sa_id)
        if not sa:
            return False
        self.actions.run_smart_action(sa, source="TestRun")
        return True

    def set_live_dpi(self, dpi: int) -> bool:
        prof = self.config.get_active_profile()
        self.config.update_profile(prof["id"], {"dpi": dpi})
        self.actions.profile["dpi"] = dpi
        if self.device:
            self.device.caps.current_dpi = dpi
        if self._cached_device_dict is not None:
            self._cached_device_dict["current_dpi"] = dpi

        def _push_dpi() -> None:
            with self._dev_lock:
                if self.device and self.device._running:
                    if not self.device.set_dpi(dpi, timeout=0.35):
                        self._needs_hw_sync = True
                    self._sync_device_cache()

        threading.Thread(target=_push_dpi, daemon=True).start()
        return True

    def toggle_smartshift(self) -> Optional[int]:
        with self._dev_lock:
            if self.device and self.device._running:
                mode = self.device.toggle_smartshift_mode()
                self._sync_device_cache()
                mode_str = "Free-Spin Mode" if mode == 1 else "Ratchet Mode"
                self._emit_event("osd", {"icon": "wheel", "title": "MagSpeed Wheel", "subtitle": mode_str})
                return mode
        return None

    def switch_host(self, host_idx: int) -> bool:
        with self._dev_lock:
            if self.device and self.device._running:
                ok = self.device.set_host(host_idx)
                self._switched_away_ts = time.monotonic()
                self._sync_device_cache()
                return ok
        return False

    def get_recent_logs(self, limit: int = 40) -> list:
        limit = max(1, min(100, int(limit)))
        return list(self.recent_logs)[-limit:]

    def get_status(self, include_logs: bool = False) -> Dict[str, Any]:
        # Completely lock-free & subprocess-free so HTTP /api/status responds in <0.2ms even if mouse is asleep!
        # Always shallow-copy mutable cached dicts so concurrent readers/events never share mutable state.
        dev = self.device
        cached = self._cached_device_dict
        if dev and dev._running and cached is not None:
            dev_info = dict(cached)
            dev_info["current_dpi"] = dev.caps.current_dpi
            dev_info["battery_percent"] = dev.caps.battery_percent
            dev_info["battery_status"] = dev.caps.battery_status
            dev_info["current_host"] = dev.caps.current_host
            dev_info["smartshift"] = dict(cached.get("smartshift") or {})
            dev_info["smartshift"]["mode"] = dev.caps.smartshift_mode
            dev_info["thumbwheel"] = dict(cached.get("thumbwheel") or {})
            dev_info["thumbwheel"]["divert"] = dev.caps.thumbwheel_divert
        else:
            dev_info = None
        payload: Dict[str, Any] = {
            "daemon_running": self.running,
            "uinput_available": self.emitter.available,
            "uinput_error": self.emitter.error,
            "logid_conflict": self._cached_logid_conflict,
            "active_profile_id": self.config.data.get("active_profile_id"),
            "settings": dict(self.config.data.get("settings", {})),
            "focused_app": self.focused_app,
            "gnome_extension": dict(self._cached_gnome_ext),
            "flow_enabled": bool(self.config.get_flow_config().get("enabled", False)),
            "device": dev_info,
        }
        if include_logs:
            payload["recent_logs"] = self.get_recent_logs(40)
        return payload

    def _monitor_loop(self) -> None:
        last_battery_poll = time.monotonic()
        last_sys_poll = time.monotonic()
        last_app = ""
        while self.running:
            now = time.monotonic()
            if now - last_sys_poll >= 15.0:
                last_sys_poll = now
                self._cached_logid_conflict = is_logid_running()
                self._cached_gnome_ext = get_gnome_extension_status()

            if self.device is None or not self.device._running:
                # Quiet backoff when mouse was intentionally switched to another host via Flow/Easy-Switch
                scan_interval = 3.0 if (now - self._switched_away_ts) < 600.0 else 2.0
                if (now - getattr(self, "_last_scan_ts", 0.0)) >= scan_interval:
                    self._last_scan_ts = now
                    self.scan_and_connect()
            else:
                if now - last_battery_poll >= 30.0:
                    last_battery_poll = now
                    bat_pct = None
                    bat_status = "Unknown"
                    with self._dev_lock:
                        if self.device and self.device._running:
                            awake = self.device.refresh_state()
                            bat_pct = self.device.caps.battery_percent
                            bat_status = self.device.caps.battery_status
                            if awake:
                                # Only probe CID diversion if mouse is awake (avoids timeout when BLE sleeping)
                                prof = self.config.get_active_profile()
                                for cid_hex, bcfg in (prof.get("buttons") or {}).items():
                                    if bcfg.get("type", "Default") not in ("Default",):
                                        cid_int = int(cid_hex, 16)
                                        is_div = self.device.get_cid_diverted(cid_int)
                                        if is_div is False:
                                            log.warning("Detected lost diversion on %s — re-applying profile", cid_hex)
                                            self.actions.apply_profile_to_device(self.device, prof)
                                        break
                            self._sync_device_cache()
                    self._check_low_battery(bat_pct, bat_status)
                    self._emit_event("status", self.get_status())

            # Per-App Auto-Profile check
            if self.config.data.get("settings", {}).get("auto_switch_app", False):
                app_str = get_focused_app()
                if app_str and app_str != last_app:
                    # Ignore our own LogiPulse configuration window so user can inspect profiles freely
                    if "electron" not in app_str and "logipulse" not in app_str:
                        last_app = app_str
                        self.focused_app = app_str
                        target_prof_id = self.config.match_profile_for_app(app_str)
                        if target_prof_id != self.config.data.get("active_profile_id"):
                            log.info("Auto-switching profile to '%s' for app '%s'", target_prof_id, app_str)
                            self.activate_profile(target_prof_id, manual=False)

            time.sleep(0.75)

    def run(self) -> None:
        self.server = start_api_server(self, self.host, self.port)
        self.flow.start()
        hw_worker = threading.Thread(target=self._hw_sync_loop, name="logipulse-hw-sync", daemon=True)
        hw_worker.start()
        # Run initial device scan in monitor thread so HTTP API is responsive in 0ms!
        monitor = threading.Thread(target=self._monitor_loop, name="logipulse-monitor", daemon=True)
        monitor.start()

        def _shutdown(signum: int, _frame: Any) -> None:
            log.info("Shutting down LogiPulse daemon (signal %s)...", signum)
            self.running = False
            self.flow.stop()
            if self.server:
                threading.Thread(target=self.server.shutdown, daemon=True).start()

        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

        while self.running:
            time.sleep(0.3)

        with self._dev_lock:
            if self.device:
                self.device.close()
        self.emitter.close()


def acquire_single_instance_lock() -> Optional[int]:
    rdir = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    lock_path = os.path.join(rdir, "logipulse-daemon.lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        return fd
    except OSError:
        os.close(fd)
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="LogiPulse HID++ 2.0 Daemon")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=47621)
    args = parser.parse_args()

    lock_fd = acquire_single_instance_lock()
    if lock_fd is None:
        log.info("LogiPulse daemon is already running on port %d — exiting.", args.port)
        sys.exit(0)

    daemon = LogiPulseDaemon(host=args.host, port=args.port)
    daemon.run()


if __name__ == "__main__":
    main()
