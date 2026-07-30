"""
Shared ComplianceGrid managed-agent logic for Windows, Linux, and macOS installers.
"""

from __future__ import annotations

import json
import logging
import socket
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import psutil
import requests

logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).with_name("config.json")

DEFAULT_CONFIG: dict = {
    "api_base_url": "http://localhost:8000",
    "heartbeat_interval_seconds": 30,
    "device_id": None,
    "first_seen": None,
    "last_seen": None,
    "status": None,
    "tags": None
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        save_config(dict(DEFAULT_CONFIG))
        return dict(DEFAULT_CONFIG)

    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Invalid config.json (%s); resetting defaults.", exc)
        save_config(dict(DEFAULT_CONFIG))
        return dict(DEFAULT_CONFIG)

    merged = dict(DEFAULT_CONFIG)
    merged.update(data)
    return merged


def save_config(data: dict) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=4)


def get_network_identity() -> tuple[str, str]:
    """Return (ip_address, mac_address) for the primary non-loopback interface."""
    try:
        from scapy.all import conf, get_if_addr, get_if_hwaddr

        ip_address = get_if_addr(conf.iface)
        mac_address = get_if_hwaddr(conf.iface)
        if ip_address and ip_address != "0.0.0.0":
            return ip_address, mac_address
    except Exception:
        pass

    for iface, addrs in psutil.net_if_addrs().items():
        if iface.lower().startswith(("lo", "docker", "veth", "br-")):
            continue

        ipv4 = None
        mac = None
        for addr in addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                ipv4 = addr.address
            elif addr.family == psutil.AF_LINK and addr.address:
                mac = addr.address

        if ipv4 and mac:
            return ipv4, mac

    return "127.0.0.1", "00:00:00:00:00:00"


def _devices_url(api_base_url: str) -> str:
    return f"{api_base_url.rstrip('/')}"


def register_device(api_base_url: str, payload: dict) -> dict:
    url = f"{_devices_url(api_base_url)}/api/devices/"
    response = requests.post(url, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()


def update_device(api_base_url: str, payload: dict) -> dict:
    url = f"{_devices_url(api_base_url)}/api/heartbeat/"
    response = requests.post(url, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()


def run_agent_loop(
    collect_full_info: Callable[[], dict],
    collect_update_info: Callable[[], dict],
) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = load_config()
    api_base = config["api_base_url"]
    heartbeat = config["heartbeat_interval_seconds"]

    while True:
        config = load_config()
        api_base = config["api_base_url"]
        heartbeat = config["heartbeat_interval_seconds"]

        try:
            if config.get("device_id"):
                payload = collect_update_info()
                update_device(api_base, payload)
                logger.info("Updated device %s", config["device_id"])
            else:
                payload = collect_full_info()
                created = register_device(api_base, payload)
                config["device_id"] = created["id"]
                config["first_seen"] = created["first_seen"]
                save_config(config)
                logger.info("Registered device %s", created["id"])
        except requests.RequestException as exc:
            logger.error("Device heartbeat failed: %s", exc)

        time.sleep(heartbeat)
