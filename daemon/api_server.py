"""
Local HTTP REST + SSE JSON API Server for LogiPulse Daemon (127.0.0.1:47621).
Supports Profiles, Smart Actions, Live Hardware Controls, Per-App Settings & Config Export/Import.
"""

import json
import logging
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List
from urllib.parse import urlparse

log = logging.getLogger("logipulse.api")


class EventBus:
    """Thread-safe Server-Sent Events pub/sub bus."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: List[queue.Queue] = []

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=150)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def publish(self, event_type: str, data: Dict[str, Any]) -> None:
        payload = {"type": event_type, "data": data}
        with self._lock:
            dead: List[queue.Queue] = []
            for q in self._subscribers:
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._subscribers.remove(q)


def make_handler(daemon: Any):
    class APIHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            log.debug("HTTP %s", fmt % args)

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/status":
                include_logs = "include_logs=1" in (parsed.query or "")
                self._send_json(200, daemon.get_status(include_logs=include_logs))
                return

            if path == "/api/logs":
                self._send_json(200, {"logs": daemon.get_recent_logs(40)})
                return

            if path == "/api/flow/status":
                self._send_json(200, daemon.flow.get_status())
                return

            if path == "/api/config":
                self._send_json(200, daemon.config.data)
                return

            if path == "/api/config/export":
                self._send_json(200, daemon.config.data)
                return

            if path == "/api/config/export-logid":
                dev_name = daemon.device.caps.name if (daemon.device and daemon.device._running) else "MX Master 3S"
                self._send_json(200, {"logid_cfg": daemon.config.export_logid_cfg(dev_name)})
                return

            if path == "/api/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                q = daemon.event_bus.subscribe()
                try:
                    init_msg = json.dumps({"type": "status", "data": daemon.get_status()})
                    self.wfile.write(f"data: {init_msg}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while daemon.running:
                        try:
                            msg = q.get(timeout=15.0)
                            chunk = f"data: {json.dumps(msg, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(chunk)
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    daemon.event_bus.unsubscribe(q)
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(400, {"error": f"Invalid JSON: {exc}"})
                return

            if path == "/api/settings":
                settings = daemon.update_settings(body)
                self._send_json(200, settings)
                return

            if path == "/api/flow/config":
                flow_cfg = daemon.update_flow_config(body)
                self._send_json(200, flow_cfg)
                return

            if path == "/api/flow/ping":
                ok, msg = daemon.flow.ping_peer()
                self._send_json(200, {"ok": ok, "message": msg, "flow": daemon.flow.get_status()})
                return

            if path == "/api/flow/switch-now":
                ok, msg = daemon.flow.trigger_switch(reason="manual")
                self._send_json(200, {"ok": ok, "message": msg})
                return

            if path == "/api/gnome-extension/enable":
                ok, msg = daemon.enable_wayland_bridge()
                self._send_json(200, {"ok": ok, "message": msg, "status": daemon.get_status().get("gnome_extension")})
                return

            if path == "/api/config/import":
                ok = daemon.import_config(body)
                if not ok:
                    self._send_json(400, {"error": "Invalid configuration JSON"})
                else:
                    self._send_json(200, daemon.config.data)
                return

            # Smart Actions
            if path == "/api/smart-actions":
                sa = daemon.config.create_smart_action(body)
                self._send_json(201, sa)
                return

            if path.startswith("/api/smart-actions/") and path.endswith("/run"):
                sa_id = path.split("/")[3]
                ok = daemon.trigger_smart_action(sa_id)
                self._send_json(200, {"ok": ok})
                return

            if path.startswith("/api/smart-actions/"):
                sa_id = path.split("/")[3]
                sa = daemon.config.update_smart_action(sa_id, body)
                if sa is None:
                    self._send_json(404, {"error": "Smart Action not found"})
                else:
                    self._send_json(200, sa)
                return

            # Profiles
            if path == "/api/profiles":
                name = body.get("name", "New Profile")
                clone_from = body.get("clone_from")
                icon = body.get("icon", "layers")
                app_matches = body.get("app_matches")
                prof = daemon.config.create_profile(name, clone_from_id=clone_from, icon=icon, app_matches=app_matches)
                self._send_json(201, prof)
                return

            if path.startswith("/api/profiles/") and path.endswith("/activate"):
                prof_id = path.split("/")[3]
                prof = daemon.activate_profile(prof_id, manual=True)
                if prof is None:
                    self._send_json(404, {"error": "Profile not found"})
                else:
                    self._send_json(200, {"active_profile_id": prof_id, "profile": prof})
                return

            if path.startswith("/api/profiles/"):
                prof_id = path.split("/")[3]
                prof = daemon.update_profile(prof_id, body)
                if prof is None:
                    self._send_json(404, {"error": "Profile not found"})
                else:
                    self._send_json(200, prof)
                return

            # Device live actions
            if path == "/api/device/rescan":
                daemon.force_rescan()
                self._send_json(200, daemon.get_status())
                return

            if path == "/api/device/toggle-smartshift":
                mode = daemon.toggle_smartshift()
                self._send_json(200, {"mode": mode})
                return

            if path == "/api/device/switch-host":
                host_idx = int(body.get("host", 0))
                ok = daemon.switch_host(host_idx)
                self._send_json(200, {"ok": ok, "host": host_idx})
                return

            if path == "/api/device/dpi":
                dpi = int(body.get("dpi", 1600))
                ok = daemon.set_live_dpi(dpi)
                self._send_json(200, {"ok": ok, "dpi": dpi})
                return

            self._send_json(404, {"error": "Not found"})

        def do_DELETE(self) -> None:
            path = urlparse(self.path).path
            if path.startswith("/api/profiles/"):
                prof_id = path.split("/")[3]
                ok = daemon.delete_profile(prof_id)
                if not ok:
                    self._send_json(400, {"error": "Cannot delete default or last profile"})
                else:
                    self._send_json(200, {"deleted": prof_id, "active_profile_id": daemon.config.data["active_profile_id"]})
                return

            if path.startswith("/api/smart-actions/"):
                sa_id = path.split("/")[3]
                ok = daemon.config.delete_smart_action(sa_id)
                if not ok:
                    self._send_json(404, {"error": "Smart Action not found"})
                else:
                    self._send_json(200, {"deleted": sa_id})
                return

            self._send_json(404, {"error": "Not found"})

    return APIHandler


class FastThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 32


def start_api_server(daemon: Any, host: str = "127.0.0.1", port: int = 47621) -> ThreadingHTTPServer:
    server = FastThreadingHTTPServer((host, port), make_handler(daemon))
    t = threading.Thread(target=server.serve_forever, name="logipulse-http", daemon=True)
    t.start()
    log.info("API server listening on http://%s:%d", host, port)
    return server
