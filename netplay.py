"""Tiny UDP transport used by FPS Arena's LAN co-op mode.

The game keeps all gameplay logic in main.py; this module only moves JSON
messages between a host and up to three clients on the same local network.
Python's standard library is enough, so LAN play adds no new dependency.
"""

from __future__ import annotations

import json
import queue
import socket
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_PORT = 7777
MAX_PLAYERS = 4


def encode(message: Dict[str, Any]) -> bytes:
    return json.dumps(message, separators=(",", ":")).encode("utf-8")


def decode(data: bytes) -> Optional[Dict[str, Any]]:
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def local_ip() -> str:
    """Best-effort LAN IPv4 address (never opens a real connection)."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            return str(sock.getsockname()[0])
        finally:
            sock.close()
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


class UDPTransport:
    """UDP endpoint with a background receiver and a main-thread inbox."""

    def __init__(self) -> None:
        self.sock: Optional[socket.socket] = None
        self.server_addr: Optional[Tuple[str, int]] = None
        self.error = ""
        self._inbox: "queue.Queue[Tuple[Dict[str, Any], Tuple[str, int]]]" = queue.Queue()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    @property
    def running(self) -> bool:
        return self._running

    def bind(self, port: int, host: str = "0.0.0.0") -> bool:
        self.close()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind((host, port))
            sock.settimeout(0.2)
            self.sock = sock
        except OSError as exc:
            self.error = str(exc)
            return False
        self._start_thread()
        return True

    def connect(self, host: str, port: int) -> bool:
        self.close()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(("", 0))
            sock.settimeout(0.2)
            self.sock = sock
            self.server_addr = (host, int(port))
        except OSError as exc:
            self.error = str(exc)
            return False
        self._start_thread()
        return True

    def _start_thread(self) -> None:
        self._running = True
        self._thread = threading.Thread(
            target=self._recv_loop, name="fps-lan-recv", daemon=True
        )
        self._thread.start()

    def _recv_loop(self) -> None:
        while self._running and self.sock is not None:
            try:
                data, addr = self.sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            message = decode(data)
            if message is not None:
                self._inbox.put((message, (str(addr[0]), int(addr[1]))))
        self._running = False

    def poll(self) -> List[Tuple[Dict[str, Any], Tuple[str, int]]]:
        messages: List[Tuple[Dict[str, Any], Tuple[str, int]]] = []
        while True:
            try:
                messages.append(self._inbox.get_nowait())
            except queue.Empty:
                break
        return messages

    def send(self, message: Dict[str, Any],
             addr: Optional[Tuple[str, int]] = None) -> bool:
        sock = self.sock
        target = addr or self.server_addr
        if sock is None or target is None or not self._running:
            return False
        try:
            sock.sendto(encode(message), target)
            return True
        except OSError:
            return False

    def send_all(self, message: Dict[str, Any],
                 addrs: List[Tuple[str, int]]) -> None:
        for addr in addrs:
            self.send(message, addr)

    def close(self) -> None:
        self._running = False
        sock = self.sock
        self.sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=0.5)
        self.poll()
        self.server_addr = None


def discover_hosts(port: int = DEFAULT_PORT,
                   timeout: float = 1.4) -> List[Tuple[str, str, str, str]]:
    """Broadcast a probe and return (ip, host_name, mode, difficulty) answers."""
    results: List[Tuple[str, str, str, str]] = []
    seen = set()
    sock: Optional[socket.socket] = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("", 0))
        sock.settimeout(0.2)
        probe = encode({"t": "discover"})
        targets = [("255.255.255.255", port), ("127.0.0.1", port)]
        ip = local_ip()
        parts = ip.split(".")
        if len(parts) == 4 and not ip.startswith("127."):
            targets.append((".".join(parts[:3] + ["255"]), port))
        for target in targets:
            try:
                sock.sendto(probe, target)
            except OSError:
                pass
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, addr = sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            message = decode(data)
            if not message or message.get("t") != "host_here":
                continue
            host_ip = str(addr[0])
            if host_ip in seen:
                continue
            seen.add(host_ip)
            mode = str(message.get("mode", "ffa"))
            difficulty = str(message.get("difficulty", "medium"))
            results.append((host_ip, str(message.get("name", "FPS ARENA")),
                           mode, difficulty))
    except OSError:
        pass
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
    return results
