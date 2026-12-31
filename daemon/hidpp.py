"""
Pure-Python Logitech HID++ 2.0 protocol implementation over Linux /dev/hidraw*.
Thread-safe request/response serialization with non-blocking asynchronous event
dispatch so button callbacks never deadlock the hidraw reader loop.
"""

import glob
import logging
import os
import queue
import select
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

log = logging.getLogger("logipulse.hidpp")

REPORT_SHORT = 0x10
REPORT_LONG = 0x11
LEN_SHORT = 7
LEN_LONG = 20

SW_ID = 0x0A

# HID++ 2.0 Feature IDs
FEAT_IROOT = 0x0000
FEAT_IFSET = 0x0001
FEAT_DEVICE_FW_VERSION = 0x0003
FEAT_DEVICE_NAME = 0x0005
FEAT_BATTERY_STATUS = 0x1000
FEAT_UNIFIED_BATTERY = 0x1004
FEAT_CHANGE_HOST = 0x1814
FEAT_REPROG_CONTROLS_V4 = 0x1B04
FEAT_WIRELESS_DEVICE_STATUS = 0x1D4B
FEAT_SMARTSHIFT = 0x2110
FEAT_SMARTSHIFT_ENHANCED = 0x2111
FEAT_HIRES_WHEEL = 0x2121
FEAT_THUMBWHEEL = 0x2150
FEAT_ADJUSTABLE_DPI = 0x2201

FEATURE_NAMES = {
    0x0000: "IRoot",
    0x0001: "IFeatureSet",
    0x0003: "DeviceFwVersion",
    0x0005: "DeviceName",
    0x1000: "BatteryStatus",
    0x1004: "UnifiedBattery",
    0x1814: "ChangeHost",
    0x1B04: "ReprogControlsV4",
    0x1D4B: "WirelessDeviceStatus",
    0x2110: "SmartShift",
    0x2111: "SmartShiftEnhanced",
    0x2121: "HiResWheel",
    0x2150: "Thumbwheel",
    0x2201: "AdjustableDPI",
}

KNOWN_CIDS = {
    0x0050: "Left Click",
    0x0051: "Right Click",
    0x0052: "Middle Click",
    0x0053: "Back Button",
    0x0056: "Forward Button",
    0x00C3: "Gesture Button (Thumb)",
    0x00C4: "SmartShift Mode Button",
    0x00D7: "Switch Host",
}

CID_FLAG_DIVERT = 0x01
CID_FLAG_DVALID = 0x02
CID_FLAG_PERSIST = 0x04
CID_FLAG_PVALID = 0x08
CID_FLAG_RAWXY = 0x10
CID_FLAG_RVALID = 0x20


@dataclass
class DiscoveredHidraw:
    path: str
    name: str
    vid: int
    pid: int
    bus: int  # 0x03 = USB, 0x05 = Bluetooth
    uniq: str
    driver: str


@dataclass
class ControlInfo:
    cid: int
    tid: int
    flags: int
    pos: int
    group: int
    gmask: int
    raw_xy_supported: bool
    name: str = ""


@dataclass
class DeviceCapabilities:
    name: str = "Logitech Device"
    hidraw_path: str = ""
    device_index: int = 0xFF
    connection: str = "Bluetooth"
    vid: int = 0x046D
    pid: int = 0
    uniq: str = ""
    firmware: str = ""
    protocol_version: str = "2.0"
    features: Dict[int, int] = field(default_factory=dict)
    dpi_min: int = 200
    dpi_max: int = 8000
    dpi_step: int = 50
    current_dpi: int = 1000
    battery_percent: Optional[int] = None
    battery_status: str = "Unknown"
    num_hosts: int = 3
    current_host: int = 0
    smartshift_supported: bool = False
    smartshift_enhanced: bool = False
    smartshift_mode: int = 2  # 1=freespin, 2=ratchet
    smartshift_threshold: int = 15
    smartshift_torque: int = 50
    hires_supported: bool = False
    hires_enabled: bool = True
    hires_invert: bool = False
    thumbwheel_supported: bool = False
    thumbwheel_divert: bool = False
    thumbwheel_invert: bool = False
    controls: List[ControlInfo] = field(default_factory=list)


def scan_logitech_hidraw() -> List[DiscoveredHidraw]:
    """Scan /sys/class/hidraw/* for Logitech (VID 0x046D) devices."""
    found: List[DiscoveredHidraw] = []
    for sys_path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent_path = os.path.join(sys_path, "device", "uevent")
        if not os.path.exists(uevent_path):
            continue
        info: Dict[str, str] = {}
        try:
            with open(uevent_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        info[k] = v
        except OSError:
            continue

        hid_id = info.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        try:
            bus = int(parts[0], 16)
            vid = int(parts[1], 16)
            pid = int(parts[2], 16)
        except ValueError:
            continue

        if vid != 0x046D:
            continue

        dev_name = os.path.basename(sys_path)
        found.append(
            DiscoveredHidraw(
                path=f"/dev/{dev_name}",
                name=info.get("HID_NAME", "Logitech Device"),
                vid=vid,
                pid=pid,
                bus=bus,
                uniq=info.get("HID_UNIQ", ""),
                driver=info.get("DRIVER", ""),
            )
        )
    return found


def read_sysfs_battery(pid: int) -> Tuple[Optional[int], str]:
    """Read battery percentage & status from /sys/class/power_supply/hidpp_battery_*."""
    for ps in sorted(glob.glob("/sys/class/power_supply/hidpp_battery_*")):
        try:
            cap_path = os.path.join(ps, "capacity")
            st_path = os.path.join(ps, "status")
            if os.path.exists(cap_path):
                with open(cap_path, "r", encoding="utf-8") as f:
                    cap = int(f.read().strip())
                status = "Discharging"
                if os.path.exists(st_path):
                    with open(st_path, "r", encoding="utf-8") as f:
                        status = f.read().strip()
                return cap, status
        except Exception:
            continue
    return None, "Unknown"


class HIDPPDevice:
    """
    Thread-safe HID++ 2.0 device connection over /dev/hidraw*.
    Uses separate locks for serializing outbound requests (_req_lock) and
    signaling inbound responses (_resp_cond), plus an async event dispatch worker
    so button actions can freely send HID++ commands (like ToggleSmartShift / DPIShift)
    without deadlocking _reader_loop.
    """

    def __init__(
        self,
        discovered: DiscoveredHidraw,
        on_button_event: Optional[Callable[[List[int]], None]] = None,
        on_raw_xy_event: Optional[Callable[[int, int], None]] = None,
        on_thumbwheel_event: Optional[Callable[[int, int], None]] = None,
        on_battery_event: Optional[Callable[[int, str], None]] = None,
        on_reconnect_event: Optional[Callable[[], None]] = None,
        on_disconnect: Optional[Callable[[str], None]] = None,
        on_raw_log: Optional[Callable[[str], None]] = None,
    ):
        self.discovered = discovered
        self.on_button_event = on_button_event
        self.on_raw_xy_event = on_raw_xy_event
        self.on_thumbwheel_event = on_thumbwheel_event
        self.on_battery_event = on_battery_event
        self.on_reconnect_event = on_reconnect_event
        self.on_disconnect = on_disconnect
        self.on_raw_log = on_raw_log

        self.fd: Optional[int] = None
        self.dev_idx: int = 0xFF if discovered.bus == 0x05 else 0x01
        self.caps = DeviceCapabilities(
            name=discovered.name.replace("Logitech ", ""),
            hidraw_path=discovered.path,
            device_index=self.dev_idx,
            connection="Bluetooth" if discovered.bus == 0x05 else "Logi Bolt / USB",
            vid=discovered.vid,
            pid=discovered.pid,
            uniq=discovered.uniq,
        )

        self._req_lock = threading.Lock()
        self._cond_lock = threading.Lock()
        self._resp_cond = threading.Condition(self._cond_lock)
        self._pending_key: Optional[Tuple[int, int, int]] = None
        self._pending_resp: Optional[bytes] = None

        self._event_queue: "queue.Queue[Optional[Tuple[str, Any]]]" = queue.Queue(maxsize=512)
        self._running = False
        self._reader_thread: Optional[threading.Thread] = None
        self._dispatch_thread: Optional[threading.Thread] = None
        self._feat_idx_to_id: Dict[int, int] = {}

    def open(self) -> bool:
        try:
            self.fd = os.open(self.discovered.path, os.O_RDWR | os.O_NONBLOCK)
        except OSError as exc:
            log.error("Failed to open %s: %s", self.discovered.path, exc)
            return False

        self._running = True
        self._dispatch_thread = threading.Thread(
            target=self._dispatch_loop, name=f"hidpp-dispatch-{self.discovered.path}", daemon=True
        )
        self._dispatch_thread.start()

        self._reader_thread = threading.Thread(
            target=self._reader_loop, name=f"hidpp-reader-{self.discovered.path}", daemon=True
        )
        self._reader_thread.start()

        candidates = [0xFF, 0x00, 0x01] if self.discovered.bus == 0x05 else [0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0xFF]
        pinged = False
        for idx in candidates:
            self.dev_idx = idx
            resp = self.request(0x00, 0x01, bytes([0x00, 0x00, 0xAA]), timeout=0.6)
            if resp is not None and len(resp) >= 7:
                major, minor = resp[4], resp[5]
                self.caps.protocol_version = f"{major}.{minor}"
                self.caps.device_index = idx
                pinged = True
                break

        if not pinged:
            log.warning("HID++ ping failed on %s", self.discovered.path)
            self.close()
            return False

        self._discover_features()
        self.refresh_state()
        return True

    def close(self) -> None:
        self._running = False
        try:
            self._event_queue.put_nowait(None)
        except queue.Full:
            pass
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def _emit_log(self, msg: str) -> None:
        if self.on_raw_log:
            try:
                self._event_queue.put_nowait(("log", msg))
            except queue.Full:
                pass

    def _enqueue_event(self, kind: str, payload: Any) -> None:
        try:
            self._event_queue.put_nowait((kind, payload))
        except queue.Full:
            # Drop oldest if flooded by rawXY
            try:
                self._event_queue.get_nowait()
                self._event_queue.put_nowait((kind, payload))
            except Exception:
                pass

    def _dispatch_loop(self) -> None:
        while self._running:
            try:
                item = self._event_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            kind, payload = item
            try:
                if kind == "buttons" and self.on_button_event:
                    self.on_button_event(payload)
                elif kind == "raw_xy" and self.on_raw_xy_event:
                    self.on_raw_xy_event(payload[0], payload[1])
                elif kind == "thumbwheel" and self.on_thumbwheel_event:
                    self.on_thumbwheel_event(payload[0], payload[1])
                elif kind == "battery" and self.on_battery_event:
                    self.on_battery_event(payload[0], payload[1])
                elif kind == "reconnect" and self.on_reconnect_event:
                    self.on_reconnect_event()
                elif kind == "disconnect" and self.on_disconnect:
                    self.on_disconnect(payload)
                elif kind == "log" and self.on_raw_log:
                    self.on_raw_log(payload)
            except Exception as exc:
                log.error("Event dispatch error (%s): %s", kind, exc)

    def _reader_loop(self) -> None:
        while self._running and self.fd is not None:
            try:
                r, _, _ = select.select([self.fd], [], [], 0.25)
                if not r:
                    continue
                data = os.read(self.fd, 64)
                if not data:
                    continue
                self._handle_packet(data)
            except OSError as exc:
                if self._running:
                    log.warning("hidraw read error on %s: %s", self.discovered.path, exc)
                    self._running = False
                    self._enqueue_event("disconnect", self.discovered.path)
                break
            except Exception as exc:
                log.debug("Reader loop exception: %s", exc)

    def _handle_packet(self, data: bytes) -> None:
        if len(data) < 7:
            return
        report_id = data[0]
        if report_id not in (REPORT_SHORT, REPORT_LONG):
            return

        dev_idx = data[1]
        feat_idx = data[2]
        func_sw = data[3]
        func_id = (func_sw >> 4) & 0x0F
        sw_id = func_sw & 0x0F

        # HID++ 2.0 error report: feat_idx == 0xFF
        if feat_idx == 0xFF:
            orig_feat = data[3]
            orig_func = (data[4] >> 4) & 0x0F
            orig_sw = data[4] & 0x0F
            if orig_sw == SW_ID:
                with self._resp_cond:
                    if self._pending_key == (dev_idx, orig_feat, orig_func):
                        self._pending_resp = data
                        self._resp_cond.notify_all()
            return

        # Synchronous reply to our request
        if sw_id == SW_ID:
            with self._resp_cond:
                if self._pending_key == (dev_idx, feat_idx, func_id):
                    self._pending_resp = data
                    self._resp_cond.notify_all()
                    return

        # Asynchronous device notification (sw_id == 0)
        if sw_id == 0:
            self._handle_notification(feat_idx, func_id, data[4:])

    def _handle_notification(self, feat_idx: int, event_id: int, payload: bytes) -> None:
        feat_id = self._feat_idx_to_id.get(feat_idx)
        if feat_id == FEAT_REPROG_CONTROLS_V4:
            if event_id == 0:
                cids: List[int] = []
                for i in range(0, min(8, len(payload)), 2):
                    cid = (payload[i] << 8) | payload[i + 1]
                    if cid == 0:
                        break
                    cids.append(cid)
                self._emit_log(f"Buttons: {[hex(c) for c in cids]}")
                self._enqueue_event("buttons", cids)
            elif event_id == 1 and len(payload) >= 4:
                dx, dy = struct.unpack(">hh", payload[:4])
                self._enqueue_event("raw_xy", (dx, dy))
        elif feat_id == FEAT_THUMBWHEEL and event_id == 0 and len(payload) >= 6:
            rot = struct.unpack(">h", payload[:2])[0]
            status = payload[4]
            self._emit_log(f"Thumbwheel: rot={rot} status={status}")
            self._enqueue_event("thumbwheel", (rot, status))
        elif feat_id == FEAT_UNIFIED_BATTERY and event_id == 0 and len(payload) >= 3:
            self.caps.battery_percent = payload[0]
            charging = payload[2]
            self.caps.battery_status = "Charging" if charging in (1, 2) else ("Full" if charging == 3 else "Discharging")
            self._emit_log(f"Battery update: {self.caps.battery_percent}% ({self.caps.battery_status})")
            self._enqueue_event("battery", (self.caps.battery_percent, self.caps.battery_status))
        elif feat_id == FEAT_WIRELESS_DEVICE_STATUS and event_id == 0:
            # Mouse woke up from sleep or reconnected; volatile RAM diversions need re-applying!
            self._emit_log(f"WirelessDeviceStatus wake/reconnect: {payload[:3].hex()}")
            self._enqueue_event("reconnect", None)

    def request(
        self,
        feat_idx: int,
        func_id: int,
        params: bytes = b"",
        timeout: float = 1.0,
        use_long: bool = True,
    ) -> Optional[bytes]:
        if self.fd is None or not self._running:
            return None

        if use_long or len(params) > 3:
            pkt = bytearray(LEN_LONG)
            pkt[0] = REPORT_LONG
            pkt[4 : 4 + min(16, len(params))] = params[:16]
        else:
            pkt = bytearray(LEN_SHORT)
            pkt[0] = REPORT_SHORT
            pkt[4 : 4 + len(params)] = params

        pkt[1] = self.dev_idx
        pkt[2] = feat_idx
        pkt[3] = ((func_id & 0x0F) << 4) | SW_ID

        with self._req_lock:
            if self.fd is None or not self._running:
                return None
            with self._resp_cond:
                self._pending_key = (self.dev_idx, feat_idx, func_id)
                self._pending_resp = None
                try:
                    os.write(self.fd, bytes(pkt))
                except OSError as exc:
                    log.error("hidraw write failed: %s", exc)
                    self._pending_key = None
                    return None

                deadline = time.monotonic() + timeout
                while self._pending_resp is None:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    self._resp_cond.wait(timeout=rem)

                resp = self._pending_resp
                self._pending_key = None
                self._pending_resp = None

        if resp is not None and len(resp) >= 3 and resp[2] == 0xFF:
            err_code = resp[5] if len(resp) > 5 else 0
            log.debug("HID++ error 0x%02X for feat=0x%02X func=0x%X", err_code, feat_idx, func_id)
            return None
        return resp

    def get_feature_index(self, feature_id: int) -> Optional[int]:
        if feature_id in self.caps.features:
            return self.caps.features[feature_id]
        params = struct.pack(">H", feature_id)
        resp = self.request(0x00, 0x00, params, timeout=0.8)
        if resp and len(resp) >= 5 and resp[4] != 0:
            idx = resp[4]
            self.caps.features[feature_id] = idx
            self._feat_idx_to_id[idx] = feature_id
            return idx
        return None

    def _discover_features(self) -> None:
        self.caps.features[0x0000] = 0
        self._feat_idx_to_id[0] = 0x0000

        target_features = [
            FEAT_DEVICE_FW_VERSION,
            FEAT_DEVICE_NAME,
            FEAT_WIRELESS_DEVICE_STATUS,
            FEAT_UNIFIED_BATTERY,
            FEAT_BATTERY_STATUS,
            FEAT_CHANGE_HOST,
            FEAT_REPROG_CONTROLS_V4,
            FEAT_SMARTSHIFT_ENHANCED,
            FEAT_SMARTSHIFT,
            FEAT_HIRES_WHEEL,
            FEAT_THUMBWHEEL,
            FEAT_ADJUSTABLE_DPI,
        ]
        for fid in target_features:
            self.get_feature_index(fid)

        name = self.get_device_name()
        if name:
            self.caps.name = name

        fw = self.get_firmware_version()
        if fw:
            self.caps.firmware = fw

        self._discover_controls()
        self._discover_dpi_range()

        self.caps.smartshift_enhanced = FEAT_SMARTSHIFT_ENHANCED in self.caps.features
        self.caps.smartshift_supported = (
            self.caps.smartshift_enhanced or FEAT_SMARTSHIFT in self.caps.features
        )
        self.caps.hires_supported = FEAT_HIRES_WHEEL in self.caps.features
        self.caps.thumbwheel_supported = FEAT_THUMBWHEEL in self.caps.features

    def get_firmware_version(self) -> str:
        idx = self.caps.features.get(FEAT_DEVICE_FW_VERSION)
        if idx is None:
            return ""
        cnt_resp = self.request(idx, 0x00)
        if not cnt_resp:
            return ""
        count = cnt_resp[4]
        for ent in range(min(count, 4)):
            resp = self.request(idx, 0x01, bytes([ent]))
            if not resp or len(resp) < 12:
                continue
            ent_type = resp[4] & 0x0F
            if ent_type == 0:  # Main firmware
                prefix = bytes(resp[5:8]).decode("ascii", errors="ignore").strip("\x00").strip()
                num = resp[8]
                rev = resp[9]
                build = struct.unpack(">H", resp[10:12])[0]
                return f"{prefix} {num:02x}.{rev:02x}.B{build:04x}".strip()
        return ""

    def get_device_name(self) -> Optional[str]:
        idx = self.caps.features.get(FEAT_DEVICE_NAME)
        if idx is None:
            return None
        resp = self.request(idx, 0x00)
        if not resp:
            return None
        total_len = resp[4]
        buf = bytearray()
        while len(buf) < total_len:
            chunk_resp = self.request(idx, 0x01, bytes([len(buf)]))
            if not chunk_resp:
                break
            chunk = chunk_resp[4 : 4 + min(16, total_len - len(buf))]
            buf.extend(chunk)
        return buf.decode("utf-8", errors="ignore").strip("\x00").strip() or None

    def _discover_controls(self) -> None:
        idx = self.caps.features.get(FEAT_REPROG_CONTROLS_V4)
        if idx is None:
            return
        resp = self.request(idx, 0x00)
        if not resp:
            return
        count = resp[4]
        controls: List[ControlInfo] = []
        for i in range(count):
            c_resp = self.request(idx, 0x01, bytes([i]))
            if not c_resp or len(c_resp) < 13:
                continue
            cid, tid = struct.unpack(">HH", c_resp[4:8])
            flags = c_resp[8]
            pos = c_resp[9]
            group = c_resp[10]
            gmask = c_resp[11]
            flags2 = c_resp[12]
            raw_xy = bool(flags2 & 0x01)
            controls.append(
                ControlInfo(
                    cid=cid,
                    tid=tid,
                    flags=flags,
                    pos=pos,
                    group=group,
                    gmask=gmask,
                    raw_xy_supported=raw_xy,
                    name=KNOWN_CIDS.get(cid, f"Button 0x{cid:04X}"),
                )
            )
        self.caps.controls = controls

    def _discover_dpi_range(self) -> None:
        idx = self.caps.features.get(FEAT_ADJUSTABLE_DPI)
        if idx is None:
            return
        resp = self.request(idx, 0x01, bytes([0]))
        if not resp:
            return
        vals: List[int] = []
        for off in range(5, len(resp) - 1, 2):
            v = struct.unpack(">H", resp[off : off + 2])[0]
            if v == 0:
                break
            vals.append(v)
        if len(vals) >= 3 and vals[1] >= 0xE000:
            self.caps.dpi_min = vals[0]
            self.caps.dpi_step = vals[1] - 0xE000
            self.caps.dpi_max = vals[2]
        elif vals:
            self.caps.dpi_min = min(vals)
            self.caps.dpi_max = max(vals)
            self.caps.dpi_step = 50

    def refresh_state(self) -> bool:
        """
        Query live battery, DPI, SmartShift, HiRes wheel, Thumbwheel, and Host info.
        Returns True if the device actively responded over HID++, or False if the
        wireless mouse is currently in BLE power-save sleep (avoiding 6s of timeouts!).
        """
        bat_pct, bat_status = self.get_battery(timeout=0.35)
        if bat_pct is None:
            # Device is likely in Bluetooth sleep; read kernel sysfs battery without blocking!
            sys_pct, sys_status = read_sysfs_battery(self.caps.pid)
            if sys_pct is not None:
                self.caps.battery_percent = sys_pct
                self.caps.battery_status = sys_status
            return False

        self.caps.battery_percent = bat_pct
        self.caps.battery_status = bat_status

        dpi = self.get_dpi()
        if dpi is not None:
            self.caps.current_dpi = dpi

        ss = self.get_smartshift()
        if ss is not None:
            self.caps.smartshift_mode, self.caps.smartshift_threshold, self.caps.smartshift_torque = ss

        hr = self.get_hires_wheel()
        if hr is not None:
            self.caps.hires_enabled, self.caps.hires_invert = hr

        tw = self.get_thumbwheel()
        if tw is not None:
            self.caps.thumbwheel_divert, self.caps.thumbwheel_invert = tw

        host_info = self.get_host_info()
        if host_info is not None:
            self.caps.num_hosts, self.caps.current_host = host_info
        return True

    def get_battery(self, timeout: float = 0.6) -> Tuple[Optional[int], str]:
        idx = self.caps.features.get(FEAT_UNIFIED_BATTERY)
        if idx is not None:
            resp = self.request(idx, 0x01, timeout=timeout)
            if resp and len(resp) >= 7:
                soc = resp[4]
                chg = resp[6]
                status_map = {
                    0: "Discharging",
                    1: "Charging",
                    2: "Slow Charging",
                    3: "Full",
                    4: "Error",
                }
                return soc, status_map.get(chg, "Discharging")
        return None, "Unknown"

    def get_dpi(self) -> Optional[int]:
        idx = self.caps.features.get(FEAT_ADJUSTABLE_DPI)
        if idx is None:
            return None
        resp = self.request(idx, 0x02, bytes([0]))
        if resp and len(resp) >= 7:
            return struct.unpack(">H", resp[5:7])[0]
        return None

    def set_dpi(self, dpi: int, timeout: float = 0.45) -> bool:
        idx = self.caps.features.get(FEAT_ADJUSTABLE_DPI)
        if idx is None:
            return False
        dpi = max(self.caps.dpi_min, min(self.caps.dpi_max, int(dpi)))
        params = struct.pack(">BH", 0, dpi)
        resp = self.request(idx, 0x03, params, timeout=timeout)
        if resp is not None:
            self.caps.current_dpi = dpi
            self._emit_log(f"Set DPI -> {dpi}")
            return True
        return False

    def get_smartshift(self) -> Optional[Tuple[int, int, int]]:
        if FEAT_SMARTSHIFT_ENHANCED in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT_ENHANCED]
            resp = self.request(idx, 0x01)
            if resp and len(resp) >= 8:
                return resp[4], resp[5], resp[7]
        elif FEAT_SMARTSHIFT in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT]
            resp = self.request(idx, 0x00)
            if resp and len(resp) >= 6:
                return resp[4], resp[5], 50
        return None

    def set_smartshift(
        self,
        enabled: bool,
        threshold: int = 15,
        torque: int = 50,
        fixed_mode: int = 2,
    ) -> bool:
        """
        Configure SmartShift (0x2111 Enhanced or 0x2110 standard).
        - When enabled=True: wheel starts in Ratchet (2) and auto-disengages at `threshold` (1..50).
        - When enabled=False: wheel stays in `fixed_mode` (1=Free-Spin, 2=Ratchet) with autoDisengage=255.
        """
        wheel_mode = 2 if enabled else (1 if fixed_mode == 1 else 2)
        auto_dis = max(1, min(254, int(threshold))) if enabled else 255
        torque_val = max(1, min(100, int(torque)))

        if FEAT_SMARTSHIFT_ENHANCED in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT_ENHANCED]
            resp = self.request(idx, 0x02, bytes([wheel_mode, auto_dis, torque_val]))
            if resp is not None:
                self.caps.smartshift_mode = wheel_mode
                self.caps.smartshift_threshold = auto_dis
                self.caps.smartshift_torque = torque_val
                self._emit_log(f"Set SmartShift -> on={enabled} mode={wheel_mode} thresh={auto_dis} torque={torque_val}")
                return True
        elif FEAT_SMARTSHIFT in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT]
            default_dis = max(1, min(254, int(threshold)))
            resp = self.request(idx, 0x01, bytes([wheel_mode, auto_dis, default_dis]))
            if resp is not None:
                self.caps.smartshift_mode = wheel_mode
                self.caps.smartshift_threshold = auto_dis
                self._emit_log(f"Set SmartShift -> on={enabled} mode={wheel_mode} thresh={auto_dis}")
                return True
        return False

    def toggle_smartshift_mode(self) -> int:
        """Toggle wheel clutch immediately between Ratchet (2) and Free-Spin (1)."""
        new_mode = 1 if self.caps.smartshift_mode == 2 else 2
        if FEAT_SMARTSHIFT_ENHANCED in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT_ENHANCED]
            # 0x00 leaves autoDisengage and torque unchanged
            self.request(idx, 0x02, bytes([new_mode, 0x00, 0x00]))
        elif FEAT_SMARTSHIFT in self.caps.features:
            idx = self.caps.features[FEAT_SMARTSHIFT]
            self.request(idx, 0x01, bytes([new_mode, 0x00, 0x00]))
        self.caps.smartshift_mode = new_mode
        self._emit_log(f"Toggled wheel mode -> {'Free-Spin' if new_mode == 1 else 'Ratchet'}")
        return new_mode

    def get_hires_wheel(self) -> Optional[Tuple[bool, bool]]:
        idx = self.caps.features.get(FEAT_HIRES_WHEEL)
        if idx is None:
            return None
        resp = self.request(idx, 0x01)
        if resp and len(resp) >= 5:
            flags = resp[4]
            return bool(flags & 0x02), bool(flags & 0x04)
        return None

    def set_hires_wheel(self, hires: bool, invert: bool, target: bool = False) -> bool:
        idx = self.caps.features.get(FEAT_HIRES_WHEEL)
        if idx is None:
            return False
        flags = (0x01 if target else 0) | (0x02 if hires else 0) | (0x04 if invert else 0)
        resp = self.request(idx, 0x02, bytes([flags]))
        if resp is not None:
            self.caps.hires_enabled = hires
            self.caps.hires_invert = invert
            self._emit_log(f"Set HiRes Wheel -> hires={hires} invert={invert}")
            return True
        return False

    def get_thumbwheel(self) -> Optional[Tuple[bool, bool]]:
        idx = self.caps.features.get(FEAT_THUMBWHEEL)
        if idx is None:
            return None
        resp = self.request(idx, 0x01)
        if resp and len(resp) >= 6:
            return bool(resp[4]), bool(resp[5])
        return None

    def set_thumbwheel(self, divert: bool, invert: bool) -> bool:
        idx = self.caps.features.get(FEAT_THUMBWHEEL)
        if idx is None:
            return False
        resp = self.request(idx, 0x02, bytes([1 if divert else 0, 1 if invert else 0]))
        if resp is not None:
            self.caps.thumbwheel_divert = divert
            self.caps.thumbwheel_invert = invert
            self._emit_log(f"Set Thumbwheel -> divert={divert} invert={invert}")
            return True
        return False

    def get_cid_diverted(self, cid: int) -> Optional[bool]:
        """Read back getCidReporting (func 0x02) to verify whether CID is currently diverted."""
        idx = self.caps.features.get(FEAT_REPROG_CONTROLS_V4)
        if idx is None:
            return None
        resp = self.request(idx, 0x02, struct.pack(">H", cid), timeout=0.6)
        if resp and len(resp) >= 7:
            return bool(resp[6] & CID_FLAG_DIVERT)
        return None

    def set_cid_divert(self, cid: int, divert: bool, raw_xy: bool = False) -> bool:
        idx = self.caps.features.get(FEAT_REPROG_CONTROLS_V4)
        if idx is None:
            return False
        flags = CID_FLAG_DVALID | CID_FLAG_RVALID
        if divert:
            flags |= CID_FLAG_DIVERT
        if raw_xy:
            flags |= CID_FLAG_RAWXY
        params = struct.pack(">HBH", cid, flags, 0)
        resp = self.request(idx, 0x03, params)
        if resp is not None:
            self._emit_log(f"CID 0x{cid:04X} -> divert={divert} rawXY={raw_xy}")
            return True
        return False

    def get_host_info(self) -> Optional[Tuple[int, int]]:
        idx = self.caps.features.get(FEAT_CHANGE_HOST)
        if idx is None:
            return None
        resp = self.request(idx, 0x00)
        if resp and len(resp) >= 6:
            return resp[4], resp[5]
        return None

    def set_host(self, host_idx: int) -> bool:
        idx = self.caps.features.get(FEAT_CHANGE_HOST)
        if idx is None:
            return False
        self._emit_log(f"Switching Easy-Switch host -> {host_idx + 1}")
        self.request(idx, 0x01, bytes([host_idx]), timeout=0.5)
        self.caps.current_host = host_idx
        return True

    def to_dict(self) -> dict:
        return {
            "name": self.caps.name,
            "hidraw_path": self.caps.hidraw_path,
            "device_index": self.caps.device_index,
            "connection": self.caps.connection,
            "vid": f"0x{self.caps.vid:04X}",
            "pid": f"0x{self.caps.pid:04X}",
            "uniq": self.caps.uniq,
            "firmware": self.caps.firmware,
            "protocol_version": self.caps.protocol_version,
            "dpi_min": self.caps.dpi_min,
            "dpi_max": self.caps.dpi_max,
            "dpi_step": self.caps.dpi_step,
            "current_dpi": self.caps.current_dpi,
            "battery_percent": self.caps.battery_percent,
            "battery_status": self.caps.battery_status,
            "num_hosts": self.caps.num_hosts,
            "current_host": self.caps.current_host,
            "smartshift": {
                "supported": self.caps.smartshift_supported,
                "enhanced": self.caps.smartshift_enhanced,
                "mode": self.caps.smartshift_mode,
                "threshold": self.caps.smartshift_threshold,
                "torque": self.caps.smartshift_torque,
            },
            "hires_wheel": {
                "supported": self.caps.hires_supported,
                "hires": self.caps.hires_enabled,
                "invert": self.caps.hires_invert,
            },
            "thumbwheel": {
                "supported": self.caps.thumbwheel_supported,
                "divert": self.caps.thumbwheel_divert,
                "invert": self.caps.thumbwheel_invert,
            },
            "features": [
                {"id": f"0x{fid:04X}", "index": fidx, "name": FEATURE_NAMES.get(fid, "Unknown")}
                for fid, fidx in sorted(self.caps.features.items())
            ],
            "controls": [
                {
                    "cid": f"0x{c.cid:04X}",
                    "cid_int": c.cid,
                    "name": c.name,
                    "raw_xy": c.raw_xy_supported,
                }
                for c in self.caps.controls
            ],
        }
