from dataclasses import dataclass

@dataclass
class NeighborEntry:
    address: str = ""
    mac: str = ""
    hostname: str = ""
    is_online: bool = False
    os_name: str = ""
    os_accuracy: str = ""
    response_time_ms: float | None = None
    discovery_methods: list[str] = None
    mdns_services: list[str] = None



entries = [
    NeighborEntry(
        address="192.168.1.1",
        mac="AA:BB:CC:DD:EE:01",
        hostname="router",
        is_online=True,
        os_name="Linux",
        os_accuracy="95%",
        response_time_ms=1.2,
        discovery_methods=["arp", "ping"]
    ),
    NeighborEntry(
        address="192.168.1.10",
        mac="AA:BB:CC:DD:EE:10",
        hostname="workstation",
        is_online=True,
        os_name="Windows 11",
        os_accuracy="88%",
        response_time_ms=5.8,
        discovery_methods=["ping", "nmap"]
    ),
    NeighborEntry(
        address="192.168.1.15",
        mac="AA:BB:CC:DD:EE:15",
        hostname="printer",
        is_online=False,
        os_name="Embedded Linux",
        os_accuracy="72%",
        response_time_ms=None,
        discovery_methods=["arp"]
    ),
]

new_entries = [
    NeighborEntry(
        address="10.0.0.1",
        mac="FF:EE:DD:CC:BB:01",
        hostname="gateway",
        is_online=True,
        os_name="FreeBSD",
        os_accuracy="91%",
        response_time_ms=0.9,
        discovery_methods=["arp", "ping", "mdns"]
    ),
    NeighborEntry(
        address="10.0.0.25",
        mac="FF:EE:DD:CC:BB:25",
        hostname="nas-server",
        is_online=True,
        os_name="TrueNAS",
        os_accuracy="97%",
        response_time_ms=2.4,
        discovery_methods=["nmap", "mdns"]
    ),
    NeighborEntry(
        address="10.0.0.50",
        mac="FF:EE:DD:CC:BB:50",
        hostname="smart-tv",
        is_online=True,
        os_name="Android TV",
        os_accuracy="84%",
        response_time_ms=12.7,
        discovery_methods=["upnp", "mdns"]
    ),
    NeighborEntry(
        address="10.0.0.75",
        mac="FF:EE:DD:CC:BB:75",
        hostname="tablet",
        is_online=False,
        os_name="iPadOS",
        os_accuracy="80%",
        response_time_ms=None,
        discovery_methods=["arp"]
    ),
]