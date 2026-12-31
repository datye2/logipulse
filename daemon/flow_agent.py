#!/usr/bin/env python3
"""
Standalone Headless LogiFlow Agent for a second Linux PC (e.g. Ubuntu Mini PC at 100.77.204.4).
Requires ZERO Electron or external Python packages — runs only Python 3 stdlib + daemon/hidpp.py & daemon/flow.py.

Usage on Mini PC:
  python3 -m daemon.flow_agent --edge left --target-host 0 --peer <LAPTOP_IP> --token <TOKEN>
"""

import argparse
import logging
import signal
import threading
import time
from typing import Any, Optional

from .app_monitor import enable_gnome_extension, install_gnome_extension_files
from .flow import PEER_HTTP_PORT, FlowController
from .hidpp import HIDPPDevice, scan_logitech_hidraw

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("logipulse.flow_agent")


class HeadlessFlowAgent:
    def __init__(self, edge: str, target_host: int, dwell_ms: int, require_ctrl: bool, peer_host: str, peer_port: int, token: str, port: int):
        self.running = True
        self.port = port
        self.cfg = {
            "enabled": True,
            "edge": edge,
            "target_host": target_host,
            "dwell_ms": dwell_ms,
            "require_ctrl": require_ctrl,
            "sync_clipboard": True,
            "peer_host": peer_host,
            "peer_port": peer_port,
            "token": token,
        }
        self._dev_lock = threading.Lock()
        self.device: Optional[HIDPPDevice] = None
        self.flow = FlowController(
            get_flow_cfg=lambda: self.cfg,
            switch_host_cb=self.switch_host,
            emit_event=lambda t, d: log.info("Event [%s]: %s", t, d),
            api_port=port,
        )

    def _on_disconnect(self, path: str) -> None:
        log.info("Mouse disconnected (%s) — waiting quietly for reconnect.", path)
        with self._dev_lock:
            if self.device:
                self.device.close()
                self.device = None

    def _scan_loop(self) -> None:
        while self.running:
            with self._dev_lock:
                connected = self.device is not None and self.device._running
            if not connected:
                for cand in scan_logitech_hidraw():
                    dev = HIDPPDevice(cand, on_disconnect=self._on_disconnect)
                    if dev.open():
                        with self._dev_lock:
                            self.device = dev
                        self.flow.mark_reconnected()
                        log.info("Flow Agent connected to %s (%s)", dev.caps.name, cand.path)
                        break
            time.sleep(2.5)

    def switch_host(self, host_idx: int) -> bool:
        with self._dev_lock:
            if self.device and self.device._running:
                return self.device.set_host(host_idx)
        return False

    def run(self) -> None:
        try:
            install_gnome_extension_files()
            enable_gnome_extension()
        except Exception:
            pass

        threading.Thread(target=self._scan_loop, daemon=True).start()
        self.flow.start()
        log.info(
            "Headless LogiFlow Agent active on 0.0.0.0:%d (edge=%s -> host=%d, peer=%s:%d)",
            self.port,
            self.cfg["edge"],
            self.cfg["target_host"],
            self.cfg["peer_host"] or "none",
            self.cfg["peer_port"],
        )

        def _stop(_s: int, _f: Any) -> None:
            self.running = False
            self.flow.stop()

        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)
        while self.running:
            time.sleep(0.4)


def main() -> None:
    p = argparse.ArgumentParser(description="Headless LogiFlow Agent for secondary Linux PC")
    p.add_argument("--edge", default="left", choices=["left", "right", "top", "bottom"])
    p.add_argument("--target-host", type=int, default=0, help="0-based Easy-Switch host index (0=Ch1, 1=Ch2, 2=Ch3)")
    p.add_argument("--dwell-ms", type=int, default=250)
    p.add_argument("--require-ctrl", action="store_true")
    p.add_argument("--peer", default="", help="Peer IP address (LAN or Tailscale)")
    p.add_argument("--peer-port", type=int, default=PEER_HTTP_PORT)
    p.add_argument("--token", default="")
    p.add_argument("--port", type=int, default=PEER_HTTP_PORT)
    args = p.parse_args()

    HeadlessFlowAgent(
        edge=args.edge,
        target_host=args.target_host,
        dwell_ms=args.dwell_ms,
        require_ctrl=args.require_ctrl,
        peer_host=args.peer,
        peer_port=args.peer_port,
        token=args.token,
        port=args.port,
    ).run()


if __name__ == "__main__":
    main()
