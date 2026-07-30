import platform
import subprocess

import psutil

from agent_core import get_network_identity, run_agent_loop

GB = 1024**3


def _run_command(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        output = result.stdout.strip()
        return output or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def get_os_name() -> str:
    name, version, _arch = platform.mac_ver()
    if name:
        return f"macOS {name}"
    return platform.system()


def get_os_version() -> str | None:
    name, _version, _arch = platform.mac_ver()
    return name or platform.mac_ver()[0]


def _system_profiler_value(data_type: str, field: str) -> str | None:
    output = _run_command(["system_profiler", data_type])
    if not output:
        return None

    prefix = f"{field}:"
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return stripped.split(":", 1)[1].strip()
    return None


def get_macos_serial() -> str | None:
    return _system_profiler_value("SPHardwareDataType", "Serial Number (system)")


def get_macos_manufacturer() -> str | None:
    return "Apple"


def get_macos_model() -> str | None:
    return _system_profiler_value("SPHardwareDataType", "Model Name") or _system_profiler_value(
        "SPHardwareDataType", "Model Identifier"
    )


def get_macos_form_factor() -> str | None:
    model = get_macos_model() or ""
    if "MacBook" in model:
        return "Laptop"
    if "Mac mini" in model or "Mac Studio" in model or "Mac Pro" in model:
        return "Desktop"
    return None


def get_macos_hdd_info() -> tuple[int | None, int | None]:
    usage = psutil.disk_usage("/")
    return int(round(usage.total / GB)), int(round(usage.free / GB))


def _base_payload() -> dict:
    ip_address, mac_address = get_network_identity()
    capacity, available = get_macos_hdd_info()
    return {
        "hostname": platform.node(),
        "ip_address": ip_address,
        "mac_address": mac_address,
        "os_name": get_os_name(),
        "os_version": get_os_version(),
        "architecture": platform.machine(),
        "manufacturer": get_macos_manufacturer(),
        "model": get_macos_model(),
        "serial_number": get_macos_serial(),
        "form_factor": get_macos_form_factor(),
        "hdd_capacity_gb": capacity,
        "hdd_available_gb": available,
        "is_managed": True,
    }


def get_device_info() -> dict:
    return _base_payload()


def update_device_info() -> dict:
    payload = _base_payload()
    payload.pop("mac_address", None)
    payload.pop("manufacturer", None)
    payload.pop("model", None)
    payload.pop("serial_number", None)
    return payload


if __name__ == "__main__":
    run_agent_loop(get_device_info, update_device_info)
