import platform
import subprocess

import psutil

from agent_core import get_network_identity, run_agent_loop

GB = 1024**3


def _read_os_release() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        with open("/etc/os-release", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key] = value.strip('"')
    except OSError:
        pass
    return values


def get_os_name() -> str:
    release = _read_os_release()
    return release.get("PRETTY_NAME") or f"{platform.system()} {platform.release()}"


def get_os_version() -> str | None:
    release = _read_os_release()
    version_id = release.get("VERSION_ID")
    if version_id:
        return version_id
    return platform.release()


def _run_command(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        output = result.stdout.strip()
        return output or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def get_linux_serial() -> str | None:
    serial = _run_command(["dmidecode", "-s", "system-serial-number"])
    if serial and serial.lower() not in {"not specified", "to be filled by o.e.m."}:
        return serial
    return _run_command(["cat", "/sys/class/dmi/id/product_serial"])


def get_linux_manufacturer() -> str | None:
    return _run_command(["dmidecode", "-s", "system-manufacturer"]) or _run_command(
        ["cat", "/sys/class/dmi/id/sys_vendor"]
    )


def get_linux_model() -> str | None:
    return _run_command(["dmidecode", "-s", "system-product-name"]) or _run_command(
        ["cat", "/sys/class/dmi/id/product_name"]
    )


def get_linux_form_factor() -> str | None:
    chassis = _run_command(["cat", "/sys/class/dmi/id/chassis_type"])
    return chassis


def get_linux_hdd_info() -> tuple[int | None, int | None]:
    usage = psutil.disk_usage("/")
    return int(round(usage.total / GB)), int(round(usage.free / GB))


def _base_payload() -> dict:
    ip_address, mac_address = get_network_identity()
    capacity, available = get_linux_hdd_info()
    return {
        "hostname": platform.node(),
        "ip_address": ip_address,
        "mac_address": mac_address,
        "os_name": get_os_name(),
        "os_version": get_os_version(),
        "architecture": platform.machine(),
        "manufacturer": get_linux_manufacturer(),
        "model": get_linux_model(),
        "serial_number": get_linux_serial(),
        "form_factor": get_linux_form_factor(),
        "hdd_capacity_gb": capacity,
        "hdd_available_gb": available,
        "is_managed": True,
    }


def get_device_info() -> dict:
    return _base_payload()


def update_device_info() -> dict:
    payload = _base_payload()
    payload.pop("manufacturer", None)
    payload.pop("model", None)
    payload.pop("serial_number", None)
    return payload


if __name__ == "__main__":
    run_agent_loop(get_device_info, update_device_info)
