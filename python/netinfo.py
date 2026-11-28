"""Deteksi alamat IP board untuk ditampilkan di LED matrix (mode standalone)."""

import os
import re
import socket
import subprocess
import threading
from typing import Optional

_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
_hint: Optional[str] = None
_hint_port: Optional[str] = None
_lock = threading.Lock()


def is_valid_ipv4(value: str) -> bool:
    """IPv4 biasa yang bisa dijangkau dari HP (bukan loopback/link-local/0.0.0.0)."""
    if not _IPV4.match(value or ""):
        return False
    parts = [int(p) for p in value.split(".")]
    if any(p > 255 for p in parts):
        return False
    if parts[0] in (0, 127) or (parts[0] == 169 and parts[1] == 254):
        return False
    return True


def set_hint(host: str, port: str = "") -> bool:
    """Simpan alamat (dan port) yang dipakai browser untuk membuka UI (paling akurat, termasuk di container)."""
    global _hint, _hint_port
    host = (host or "").strip()
    port = (port or "").strip()
    if not is_valid_ipv4(host):
        return False
    with _lock:
        _hint = host
        _hint_port = port if port.isdigit() and 0 < int(port) < 65536 else None
    return True


def get_board_address() -> Optional[str]:
    """Teks untuk LED matrix: 'IP' atau 'IP:port' bila port diketahui dari browser."""
    ip = get_board_ip()
    if not ip:
        return None
    with _lock:
        if _hint and ip == _hint and _hint_port:
            return f"{ip}:{_hint_port}"
    return ip


def _from_env() -> Optional[str]:
    value = os.getenv("BOARD_IP", "").strip()
    return value if is_valid_ipv4(value) else None


def _from_ip_command() -> Optional[str]:
    """Baca alamat IPv4 antarmuka Wi-Fi/Ethernet; abaikan docker/loopback."""
    try:
        out = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "scope", "global"],
            capture_output=True, text=True, timeout=2,
        ).stdout
    except Exception:
        return None
    candidates: list[tuple[str, str]] = []
    for line in out.splitlines():
        m = re.search(r"^\d+:\s+(\S+)\s+inet\s+(\d+\.\d+\.\d+\.\d+)/", line)
        if m and is_valid_ipv4(m.group(2)) and not m.group(1).startswith(("docker", "br-", "veth", "lo")):
            candidates.append((m.group(1), m.group(2)))
    for prefer in ("wlan", "eth", "en"):
        for name, ip in candidates:
            if name.startswith(prefer):
                return ip
    return candidates[0][1] if candidates else None


def _from_udp_route() -> Optional[str]:
    """Alamat sumber rute keluar. Tidak mengirim paket dan tidak butuh internet, hanya butuh rute."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(1.0)
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        return ip if is_valid_ipv4(ip) else None
    except Exception:
        return None
    finally:
        sock.close()


def get_board_ip() -> Optional[str]:
    """Urutan prioritas: BOARD_IP (.env) > alamat yang dipakai browser > antarmuka Wi-Fi > rute keluar."""
    env_ip = _from_env()
    if env_ip:
        return env_ip
    with _lock:
        if _hint:
            return _hint
    return _from_ip_command() or _from_udp_route()
