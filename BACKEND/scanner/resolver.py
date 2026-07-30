import socket
import logging

from .entry import NeighborEntry, merge_entries
from .config import ScanConfig

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


def resolve_hostnames(entries: list[NeighborEntry]) -> list[NeighborEntry]:
    count: int = 0
    for entry in entries:
        try:
            entry.hostname = socket.gethostbyaddr(entry.ip_address)[0]
            if entry.hostname:
                count += 1
                entry.discovery_methods.append("resolver")
        except (socket.herror, socket.gaierror, TimeoutError):
            pass
    logger.info(f"Initial hostname resolution complete: {count} host(s) found")
    return entries


def resolver(entries: list[NeighborEntry]) -> list[NeighborEntry]:
    resolved_hosts = resolve_hostnames(entries=entries)
    merged = merge_entries([*entries, *resolved_hosts])
    return list(merged.values())