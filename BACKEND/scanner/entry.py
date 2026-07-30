from dataclasses import dataclass
from typing import Iterable


def placeholder_mac(ip: str) -> str:
    """Stable locally-administered MAC for hosts discovered without ARP."""
    octets = ip.split(".")
    if len(octets) != 4:
        return "02:00:00:00:00:01"
    return f"02:00:{int(octets[2]):02x}:{int(octets[3]):02x}:00:01"

@dataclass
class NeighborEntry:
    ip_address: str = ""
    mac_address: str = ""
    hostname: str = ""
    is_online: bool = False
    os_name: str = ""
    response_time_ms: float | None = None
    discovery_methods: list[str] = None
    mdns_services: list[str] = None

    def add_method(self, method: str) -> None:
        if method not in self.discovery_methods:
            self.discovery_methods.append(method)

    @property
    def effective_mac(self) -> str:
        return self.mac_address or placeholder_mac(self.ip_address)

    @property
    def display_hostname(self) -> str | None:
        return self.hostname or self.netbios_name or None


def merge_entries(entries: list[NeighborEntry]) -> dict[str, NeighborEntry]:
    by_ip: dict[str, NeighborEntry] = {}

    for entry in entries:
        if not entry.ip_address:
            continue

        if entry.ip_address not in by_ip:
            by_ip[entry.ip_address] = entry
            continue

        existing = by_ip[entry.ip_address]

        if entry.mac_address and not existing.mac_address:
            existing.mac_address = entry.mac_address
        if entry.response_time_ms is not None:
            existing.response_time_ms = entry.response_time_ms
        if entry.hostname and not existing.hostname:
            existing.hostname = entry.hostname
        if entry.os_name and not existing.os_name:
            existing.os_name = entry.os_name

        existing.is_online = existing.is_online or entry.is_online

        for method in entry.discovery_methods:
            existing.add_method(method)
        #for service in entry.mdns_services:
        #    if service not in existing.mdns_services:
        #        existing.mdns_services.append(service)

    return by_ip
