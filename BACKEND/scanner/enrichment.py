import shutil
import logging

from .entry import NeighborEntry

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


def nmap_enrichment(entries: list[NeighborEntry]) -> list[NeighborEntry]:
    """Add hostnames and best-effort OS guesses when python-nmap/Nmap are available."""
    if not entries or not shutil.which("nmap"):
        return entries
    try:
        import nmap
    except ImportError as e:
        logger.error(e, exc_info=True)
        return entries

    by_ip: dict[str: NeighborEntry] = {entry.ip_address: entry for entry in entries}
    scanner = nmap.PortScanner()
    hosts = " ".join(by_ip)
    try:
        scanner.scan(hosts=hosts, arguments="-O -F --osscan-guess")
    except Exception as e:
        logger.error(e, exc_info=True)
        return entries

    count: int = 0
    for host in scanner.all_hosts():
        entry = by_ip.get(host)
        if not entry:
            continue
        entry.hostname = scanner[host].hostname() or entry.hostname
        matches = scanner[host].get("osmatch", [])
        if matches:
            entry.os_name = matches[0].get("name")
        if entry.os_name or entry.hostname:
            entry.discovery_methods.append("nmap")
            count += 1
    logger.info(f"Nmap hostname & OS resolution complete: {count} host(s) found")
    return entries