from .arp import arp_scan
from .icmp import ping_sweep
from .resolver import resolver
from .enrichment import nmap_enrichment

from .entry import NeighborEntry

def discover()  -> list[NeighborEntry]:
    entries = arp_scan()
    entries = ping_sweep(entries)
    entries = resolver(entries)
    entries = nmap_enrichment(entries)

    return entries
