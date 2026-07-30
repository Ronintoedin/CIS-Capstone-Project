from dataclasses import dataclass, field

DEFAULT_SUBNETS = ["10.17.70.0/24", "10.17.71.0/24"]

MDNS_SERVICE_TYPES = (
    "_workstation._tcp.local.",
    "_device-info._tcp.local.",
    "_http._tcp.local.",
    "_ssh._tcp.local.",
    "_ipp._tcp.local.",
    "_airplay._tcp.local.",
    "_googlecast._tcp.local.",
    "_smb._tcp.local.",
)


@dataclass
class ScanConfig:
    subnets: list[str] = field(default_factory=lambda: list(DEFAULT_SUBNETS))
    arp_timeout: float = 2.0
    icmp_timeout: float = 1.0
    icmp_workers: int = 64
    mdns_timeout: float = 5.0
    netbios_timeout: float = 2.0
    dns_timeout: float = 2.0
    nmap_enabled: bool = True
    nmap_os_detect: bool = False
    scan_interval_seconds: int = 500