import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from ping3 import ping

from .config import DEFAULT_SUBNETS, ScanConfig
from .entry import NeighborEntry, merge_entries

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


def icmp_ping_sweep(
    subnets: list[str] | None = None,
    config: ScanConfig | None = None,
) -> list[NeighborEntry]:
    subnets = subnets or (config.subnets if config else DEFAULT_SUBNETS)
    timeout = config.icmp_timeout if config else 1.0
    workers = config.icmp_workers if config else 64

    hosts: list[str] = []
    for subnet in subnets:
        network = ipaddress.ip_network(subnet, strict=False)
        hosts.extend(str(host) for host in network.hosts())

    entries: list[NeighborEntry] = []

    def ping_host(host: str) -> NeighborEntry | None:
        delay = ping(host, timeout=timeout)
        if delay is None or delay is False:
            return None
        return NeighborEntry(
            ip_address=host,
            response_time_ms=round(float(delay) * 1000, 2),
            is_online=True,
            discovery_methods=["icmp"],
        )

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(ping_host, host): host for host in hosts}
        for future in as_completed(futures):
            try:
                result = future.result()
            except OSError as exc:
                logger.debug("ICMP ping error: %s", exc)
                continue
            if result:
                entries.append(result)

    logger.info("ICMP sweep found %d reachable host(s)", len(entries))
    return entries


def ping_sweep(
    entries: list[NeighborEntry],
    subnets: list[str] | None = None,
    config: ScanConfig | None = None,
) -> list[NeighborEntry]:
    icmp_hosts = icmp_ping_sweep(subnets=subnets, config=config)
    merged = merge_entries([*entries, *icmp_hosts])
    return list(merged.values())
