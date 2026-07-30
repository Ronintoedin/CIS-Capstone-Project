import logging

from scapy.all import ARP, Ether, srp

from .config import DEFAULT_SUBNETS, ScanConfig
from .entry import NeighborEntry

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


def arp_scan(
    subnets: list[str] | None = None,
    config: ScanConfig | None = None,
) -> list[NeighborEntry]:
    
    subnets = subnets or (config.subnets if config else DEFAULT_SUBNETS)
    timeout = config.arp_timeout if config else 2.0
    entries: list[NeighborEntry] = []

    for subnet in subnets:
        try:
            ans, _unans = srp(
                Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=subnet),
                timeout=timeout,
                verbose=False,
            )
        except PermissionError:
            logger.error(
                "ARP scan requires elevated privileges (admin/root). Skipping subnet %s.",
                subnet,
            )
            continue
        except OSError as exc:
            logger.error("ARP scan failed for %s: %s", subnet, exc)
            continue

        for sent, received in ans:
            rtt_ms = (received.time - sent.sent_time) * 1000
            entries.append(
                NeighborEntry(
                    ip_address=received.psrc,
                    mac_address=received.hwsrc,
                    response_time_ms=round(rtt_ms, 2),
                    is_online=True,
                    discovery_methods=["arp"],
                )
            )

    logger.info("ARP scan found %d device(s)", len(entries))
    return entries
