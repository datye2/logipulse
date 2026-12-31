"""
LogiFlow Engine for LogiPulse — Cross-Computer Screen-Edge Easy-Switch & Clipboard Sync.
Features:
- Reads edge-dwell triggers from GNOME Wayland extension ($XDG_RUNTIME_DIR/logipulse-flow-trigger.json)
  with automatic X11 fallback via ctypes/libX11 (zero external dependencies).
- Triggers HID++ 2.0 ChangeHost (0x1814) to switch MX Master 3S cleanly to target Easy-Switch channel.
- Optional Clipboard Sync over LAN / Tailscale with shared-secret token auth (X-Flow-Token).
- Lightweight UDP LAN peer discovery on port 47622 (no spam, flat small JSON packets).
"""

import ctypes
import json
import logging
import os
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple

log = logging.getLogger("logipulse.flow")

DISCOVERY_PORT = 47622
PEER_HTTP_PORT = 47623
MAX_CLIPBOARD_BYTES = 64 * 1024  # 64 KB safety cap


def runtime_dir() -> str:
    return os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"


def flow_edge_cfg_path() -> str:
    return os.path.join(runtime_dir(), "logipulse-flow-edge.cfg")


def flow_trigger_path() -> str:
    return os.path.join(runtime_dir(), "logipulse-flow-trigger.json")


def get_local_ip() -> str:
    """Prefer Tailscale IPv4 (100.x.x.x) if present, else primary LAN IPv4."""
    try:
        out = subprocess.check_output(["tailscale", "ip", "-4"], text=True, timeout=1.0).strip().splitlines()
        if out and out[0].strip():
            return out[0].strip()
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("1.1.1.1", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


_CLIP_HELPER_PROC: Optional[subprocess.Popen] = None
_CLIP_HELPER_LOCK = threading.Lock()


def _x11_env() -> Dict[str, str]:
    env = dict(os.environ)
    env["GDK_BACKEND"] = "x11"
    if not env.get("DISPLAY"):
        env["DISPLAY"] = ":0"
    return env


def read_local_clipboard() -> Optional[str]:
    """Read plain-text clipboard via wl-paste/xclip/xsel, falling back to GTK3 (pre-installed on Ubuntu)."""
    for cmd in (
        ["wl-paste", "--no-newline", "--type", "text/plain"],
        ["wl-paste", "--no-newline"],
        ["xclip", "-o", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--output"],
    ):
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=0.6, check=False)
            if res.returncode == 0 and res.stdout:
                raw = res.stdout[:MAX_CLIPBOARD_BYTES]
                return raw.decode("utf-8", errors="ignore")
        except Exception:
            continue

    script = (
        "import sys, gi; gi.require_version('Gtk','3.0'); "
        "from gi.repository import Gtk, Gdk; "
        "t = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text(); "
        "sys.stdout.write(t or '')"
    )
    try:
        res = subprocess.run(
            ["python3", "-c", script],
            capture_output=True,
            timeout=1.2,
            check=False,
            env=_x11_env(),
        )
        if res.returncode == 0 and res.stdout:
            return res.stdout[:MAX_CLIPBOARD_BYTES].decode("utf-8", errors="ignore")
    except Exception:
        pass
    return None


def write_local_clipboard(text: str) -> bool:
    """Write plain-text clipboard via wl-copy/xclip/xsel, falling back to GTK3 selection owner."""
    global _CLIP_HELPER_PROC
    data = (text or "").encode("utf-8")[:MAX_CLIPBOARD_BYTES]
    for cmd in (
        ["wl-copy"],
        ["xclip", "-i", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
    ):
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if proc.stdin:
                proc.stdin.write(data)
                proc.stdin.close()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                pass
            return True
        except FileNotFoundError:
            continue
        except Exception:
            continue

    script = (
        "import sys, gi; gi.require_version('Gtk','3.0'); "
        "from gi.repository import Gtk, Gdk, GLib; "
        "txt = sys.stdin.read(); "
        "cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); "
        "cb.set_text(txt, -1); cb.store(); "
        "seen = [0]\n"
        "def on_chg(*_):\n"
        "  seen[0] += 1\n"
        "  if seen[0] > 1: Gtk.main_quit()\n"
        "cb.connect('owner-change', on_chg)\n"
        "GLib.timeout_add_seconds(300, Gtk.main_quit)\n"
        "Gtk.main()\n"
    )
    try:
        with _CLIP_HELPER_LOCK:
            if _CLIP_HELPER_PROC and _CLIP_HELPER_PROC.poll() is None:
                try:
                    _CLIP_HELPER_PROC.terminate()
                except Exception:
                    pass
            proc = subprocess.Popen(
                ["python3", "-c", script],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=_x11_env(),
            )
            if proc.stdin:
                proc.stdin.write(data)
                proc.stdin.close()
            _CLIP_HELPER_PROC = proc
        return True
    except Exception:
        return False


class FlowController:
    """
    Coordinates screen-edge detection, HID++ ChangeHost (0x1814), LAN discovery,
    and peer clipboard sync with strict anti-spam cooldowns.
    """

    def __init__(
        self,
        get_flow_cfg: Callable[[], Dict[str, Any]],
        switch_host_cb: Callable[[int], bool],
        emit_event: Callable[[str, Dict[str, Any]], None],
        api_port: int = PEER_HTTP_PORT,
    ):
        self.get_flow_cfg = get_flow_cfg
        self.switch_host_cb = switch_host_cb
        self.emit_event = emit_event
        self.api_port = api_port
        self.hostname = socket.gethostname()

        self._running = False
        self._last_trigger_seq: int = 0
        self._last_switch_ts: float = 0.0
        self._reconnected_ts: float = 0.0
        self._peers_lock = threading.Lock()
        self._discovered_peers: Dict[str, Dict[str, Any]] = {}
        self._peer_reachable: Optional[bool] = None
        self._last_peer_check: float = 0.0

        # Initialize last_trigger_seq so stale trigger files don't fire on boot
        self._sync_initial_seq()

    def _sync_initial_seq(self) -> None:
        tpath = flow_trigger_path()
        if os.path.exists(tpath):
            try:
                with open(tpath, "r", encoding="utf-8") as f:
                    d = json.load(f)
                self._last_trigger_seq = int(d.get("seq", 0))
            except Exception:
                pass

    def sync_extension_config(self) -> None:
        """Write or remove $XDG_RUNTIME_DIR/logipulse-flow-edge.cfg for the GNOME extension."""
        cfg = self.get_flow_cfg()
        cpath = flow_edge_cfg_path()
        if not cfg.get("enabled", False):
            try:
                if os.path.exists(cpath):
                    os.remove(cpath)
            except OSError:
                pass
            return

        payload = {
            "enabled": True,
            "edge": cfg.get("edge", "right"),
            "dwell_ms": max(80, min(1500, int(cfg.get("dwell_ms", 250)))),
            "require_ctrl": bool(cfg.get("require_ctrl", False)),
            "cooldown_ms": 1500,
        }
        tmp = cpath + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f)
            os.replace(tmp, cpath)
        except OSError as exc:
            log.warning("Failed to write flow edge cfg: %s", exc)

    def start(self) -> None:
        self._running = True
        self.sync_extension_config()
        self._peer_server = self._start_peer_server()
        threading.Thread(target=self._edge_watch_loop, name="logipulse-flow-edge", daemon=True).start()
        if os.environ.get("DISPLAY") and (
            os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11" or not os.environ.get("WAYLAND_DISPLAY")
        ):
            threading.Thread(target=self._x11_edge_loop, name="logipulse-flow-x11", daemon=True).start()
        threading.Thread(target=self._discovery_loop, name="logipulse-flow-disc", daemon=True).start()

    def _start_peer_server(self) -> Optional[ThreadingHTTPServer]:
        """Minimal LAN/Tailscale listener on 0.0.0.0:47623 serving ONLY token-authenticated /flow/ping and /flow/clipboard."""
        controller = self

        class FlowPeerHandler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                pass

            def _send(self, code: int, obj: Dict[str, Any]) -> None:
                b = json.dumps(obj).encode("utf-8")
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass

            def do_GET(self) -> None:
                if self.path == "/flow/ping":
                    if not controller.verify_token(self.headers.get("X-Flow-Token")):
                        self._send(403, {"error": "Invalid token"})
                        return
                    self._send(200, {"ok": True, "hostname": controller.hostname, "edge": controller.get_flow_cfg().get("edge", "right")})
                    return
                self._send(404, {"error": "Not found"})

            def do_POST(self) -> None:
                if self.path == "/flow/clipboard":
                    if not controller.verify_token(self.headers.get("X-Flow-Token")):
                        self._send(403, {"error": "Invalid token"})
                        return
                    length = min(MAX_CLIPBOARD_BYTES + 1024, max(0, int(self.headers.get("Content-Length", "0"))))
                    raw = self.rfile.read(length) if length > 0 else b"{}"
                    try:
                        body = json.loads(raw.decode("utf-8"))
                    except Exception:
                        self._send(400, {"error": "Invalid JSON"})
                        return
                    text = body.get("text", "")
                    ok = write_local_clipboard(text)
                    controller.emit_event("flow_clipboard", {"from": body.get("from", "peer"), "bytes": len(text), "ok": ok})
                    self._send(200, {"ok": ok})
                    return
                self._send(404, {"error": "Not found"})

        try:
            ThreadingHTTPServer.allow_reuse_address = True
            listen_port = int(self.api_port or PEER_HTTP_PORT)
            srv = ThreadingHTTPServer(("0.0.0.0", listen_port), FlowPeerHandler)
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, name="logipulse-flow-peer", daemon=True).start()
            log.info("Flow peer listener on 0.0.0.0:%d (token-protected)", listen_port)
            return srv
        except OSError as exc:
            log.warning("Could not bind Flow peer port %d: %s", self.api_port or PEER_HTTP_PORT, exc)
            return None

    def stop(self) -> None:
        self._running = False
        if getattr(self, "_peer_server", None):
            try:
                threading.Thread(target=self._peer_server.shutdown, daemon=True).start()
            except Exception:
                pass
        try:
            cpath = flow_edge_cfg_path()
            if os.path.exists(cpath):
                os.remove(cpath)
        except OSError:
            pass

    def mark_reconnected(self) -> None:
        """Give a brief grace window after mouse reconnects so a parked edge cursor won't immediately bounce back."""
        self._reconnected_ts = time.monotonic()

    def trigger_switch(self, reason: str = "edge") -> Tuple[bool, str]:
        """Switch mouse via HID++ ChangeHost (0x1814) and push clipboard ONLY when mouse is actually connected here."""
        now = time.monotonic()
        if reason == "edge" and (now - self._last_switch_ts) < 1.5:
            return False, "Cooldown active"
        if reason == "edge" and (now - self._reconnected_ts) < 2.0:
            return False, "Reconnect grace period"

        cfg = self.get_flow_cfg()
        target_host = max(0, min(2, int(cfg.get("target_host", 1))))

        # 1. Switch MX Master 3S Easy-Switch channel via HID++ 0x1814 first.
        # If the mouse is already on the other computer (not connected here), exit silently —
        # no OSD popup, no clipboard spam, no event log spam.
        ok = self.switch_host_cb(target_host)
        if not ok:
            return False, "Mouse not connected to this PC"

        self._last_switch_ts = now

        # 2. Push clipboard to peer asynchronously (non-blocking, short timeout)
        if cfg.get("sync_clipboard", True) and cfg.get("peer_host"):
            threading.Thread(target=self._push_clipboard_to_peer, args=(cfg,), daemon=True).start()

        self.emit_event(
            "flow_switch",
            {"target_host": target_host, "channel": target_host + 1, "reason": reason, "ok": ok},
        )
        self.emit_event(
            "osd",
            {
                "icon": "mouse",
                "title": "LogiFlow Switch",
                "subtitle": f"Channel {target_host + 1}" + (f" ({cfg.get('peer_host')})" if cfg.get("peer_host") else ""),
            },
        )
        return ok, f"Switched to Channel {target_host + 1}"

    def _push_clipboard_to_peer(self, cfg: Dict[str, Any]) -> None:
        peer = (cfg.get("peer_host") or "").strip()
        port = int(cfg.get("peer_port", PEER_HTTP_PORT))
        token = (cfg.get("token") or "").strip()
        if not peer:
            return
        text = read_local_clipboard()
        if not text:
            return
        try:
            body = json.dumps({"text": text, "from": self.hostname}).encode("utf-8")
            req = urllib.request.Request(
                f"http://{peer}:{port}/flow/clipboard",
                data=body,
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "X-Flow-Token": token,
                },
            )
            with urllib.request.urlopen(req, timeout=1.2) as resp:
                if resp.status == 200:
                    log.info("Synced clipboard (%d bytes) to %s", len(text), peer)
        except Exception as exc:
            log.debug("Clipboard push to %s failed: %s", peer, exc)

    def ping_peer(self) -> Tuple[bool, str]:
        cfg = self.get_flow_cfg()
        peer = (cfg.get("peer_host") or "").strip()
        port = int(cfg.get("peer_port", PEER_HTTP_PORT))
        token = (cfg.get("token") or "").strip()
        if not peer:
            self._peer_reachable = False
            return False, "No peer IP configured"
        try:
            req = urllib.request.Request(
                f"http://{peer}:{port}/flow/ping",
                method="GET",
                headers={"X-Flow-Token": token},
            )
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self._peer_reachable = True
                return True, f"Connected to {data.get('hostname', peer)} (Ch {data.get('local_channel', '?')})"
        except Exception as exc:
            self._peer_reachable = False
            return False, str(exc)

    def verify_token(self, header_token: Optional[str]) -> bool:
        expected = (self.get_flow_cfg().get("token") or "").strip()
        if not expected:
            return True
        return (header_token or "").strip() == expected

    def get_status(self) -> Dict[str, Any]:
        cfg = self.get_flow_cfg()
        now = time.time()
        with self._peers_lock:
            peers = [
                p for p in self._discovered_peers.values() if (now - p.get("last_seen", 0)) < 25.0
            ]
        return {
            "enabled": bool(cfg.get("enabled", False)),
            "edge": cfg.get("edge", "right"),
            "target_host": int(cfg.get("target_host", 1)),
            "dwell_ms": int(cfg.get("dwell_ms", 250)),
            "require_ctrl": bool(cfg.get("require_ctrl", False)),
            "sync_clipboard": bool(cfg.get("sync_clipboard", True)),
            "peer_host": cfg.get("peer_host", ""),
            "peer_port": int(cfg.get("peer_port", PEER_HTTP_PORT)),
            "token": cfg.get("token", ""),
            "peer_reachable": self._peer_reachable,
            "discovered_peers": peers,
            "hostname": self.hostname,
            "local_ip": get_local_ip(),
        }

    def _edge_watch_loop(self) -> None:
        """Poll trigger file written by GNOME Wayland extension (lightweight stat every 60ms)."""
        tpath = flow_trigger_path()
        last_mtime = 0.0
        while self._running:
            cfg = self.get_flow_cfg()
            if not cfg.get("enabled", False):
                time.sleep(0.5)
                continue

            try:
                st = os.stat(tpath)
                if st.st_mtime != last_mtime:
                    last_mtime = st.st_mtime
                    with open(tpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    seq = int(data.get("seq", 0))
                    if seq > self._last_trigger_seq:
                        self._last_trigger_seq = seq
                        edge = data.get("edge", cfg.get("edge", "right"))
                        ok, _ = self.trigger_switch(reason="edge")
                        if ok:
                            log.info("Flow edge trigger switched: edge=%s seq=%d", edge, seq)
            except FileNotFoundError:
                pass
            except Exception as exc:
                log.debug("Flow edge watch error: %s", exc)

            time.sleep(0.06)

    def _x11_edge_loop(self) -> None:
        """Native zero-dependency X11 edge monitor via libX11.so.6 (works immediately without GNOME extension)."""
        try:
            x11 = ctypes.CDLL("libX11.so.6")
        except OSError as exc:
            log.debug("libX11 unavailable: %s", exc)
            return

        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XDefaultScreen.argtypes = [ctypes.c_void_p]
        x11.XDefaultScreen.restype = ctypes.c_int
        x11.XRootWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XRootWindow.restype = ctypes.c_ulong
        x11.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XDisplayWidth.restype = ctypes.c_int
        x11.XDisplayHeight.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XDisplayHeight.restype = ctypes.c_int
        x11.XQueryPointer.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint),
        ]
        x11.XQueryPointer.restype = ctypes.c_int

        dpy = x11.XOpenDisplay(None)
        if not dpy:
            log.warning("X11 edge monitor could not open DISPLAY=%s", os.environ.get("DISPLAY"))
            return

        scr = x11.XDefaultScreen(dpy)
        root = x11.XRootWindow(dpy, scr)
        w = x11.XDisplayWidth(dpy, scr)
        h = x11.XDisplayHeight(dpy, scr)
        log.info("X11 native Flow edge monitor active (%dx%d, DISPLAY=%s)", w, h, os.environ.get("DISPLAY"))

        r_ret = ctypes.c_ulong()
        c_ret = ctypes.c_ulong()
        rx = ctypes.c_int()
        ry = ctypes.c_int()
        wx = ctypes.c_int()
        wy = ctypes.c_int()
        mask = ctypes.c_uint()
        dwell_start = 0.0
        last_fire = 0.0

        try:
            while self._running:
                cfg = self.get_flow_cfg()
                if not cfg.get("enabled", False):
                    dwell_start = 0.0
                    time.sleep(0.5)
                    continue

                if x11.XQueryPointer(
                    dpy,
                    root,
                    ctypes.byref(r_ret),
                    ctypes.byref(c_ret),
                    ctypes.byref(rx),
                    ctypes.byref(ry),
                    ctypes.byref(wx),
                    ctypes.byref(wy),
                    ctypes.byref(mask),
                ):
                    w = x11.XDisplayWidth(dpy, scr)
                    h = x11.XDisplayHeight(dpy, scr)
                    x, y = rx.value, ry.value
                    edge = cfg.get("edge", "left")
                    margin = 2
                    at_edge = (
                        (edge == "left" and x <= margin)
                        or (edge == "right" and x >= w - 1 - margin)
                        or (edge == "top" and y <= margin)
                        or (edge == "bottom" and y >= h - 1 - margin)
                    )
                    if at_edge and cfg.get("require_ctrl", False):
                        # X11 ControlMask = 1 << 2 = 0x04
                        at_edge = bool(mask.value & 0x04)

                    now = time.monotonic()
                    if at_edge:
                        if dwell_start == 0.0:
                            dwell_start = now
                        dwell_s = max(0.08, int(cfg.get("dwell_ms", 250)) / 1000.0)
                        if (now - dwell_start) >= dwell_s and (now - last_fire) >= 1.5:
                            last_fire = now
                            dwell_start = 0.0
                            ok, _ = self.trigger_switch(reason="edge")
                            if ok:
                                log.info("X11 Flow edge trigger switched: edge=%s pos=(%d,%d)", edge, x, y)
                    else:
                        dwell_start = 0.0

                time.sleep(0.07)
        finally:
            x11.XCloseDisplay(dpy)

    def _discovery_loop(self) -> None:
        """Lightweight UDP LAN discovery (broadcast every 8s when Flow is enabled)."""
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind(("", DISCOVERY_PORT))
            sock.settimeout(1.0)
        except OSError as exc:
            log.debug("Flow UDP discovery bind skipped: %s", exc)
            if sock:
                sock.close()
            return

        last_bcast = 0.0
        try:
            while self._running:
                cfg = self.get_flow_cfg()
                now = time.monotonic()
                if cfg.get("enabled", False) and (now - last_bcast) >= 8.0:
                    last_bcast = now
                    msg = json.dumps(
                        {
                            "app": "logipulse-flow",
                            "hostname": self.hostname,
                            "port": PEER_HTTP_PORT,
                            "edge": cfg.get("edge", "right"),
                        }
                    ).encode("utf-8")
                    try:
                        sock.sendto(msg, ("255.255.255.255", DISCOVERY_PORT))
                    except OSError:
                        pass

                try:
                    raw, addr = sock.recvfrom(1024)
                    info = json.loads(raw.decode("utf-8"))
                    if info.get("app") == "logipulse-flow" and info.get("hostname") != self.hostname:
                        ip = addr[0]
                        with self._peers_lock:
                            self._discovered_peers[ip] = {
                                "ip": ip,
                                "hostname": info.get("hostname", ip),
                                "port": int(info.get("port", 47621)),
                                "last_seen": time.time(),
                            }
                except socket.timeout:
                    pass
                except Exception:
                    pass
        finally:
            try:
                sock.close()
            except Exception:
                pass
