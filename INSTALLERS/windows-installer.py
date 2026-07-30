import subprocess
import platform
import winreg
import psutil

import json

from agent_core import get_network_identity, run_agent_loop



REG_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
GB = 1024 ** 3


def _powershell_json(command: str) -> str:
    result = subprocess.run(["powershell", "-Command", command], capture_output=True, text=True, check=True)
    output = json.loads(result.stdout)
    return output


def _field():
    pass



def _base_payload() -> dict:
    ip_address, mac_address = get_network_identity()
    return {
        "hostname": platform.node(),
        "ip_address": ip_address,
        "mac_address": mac_address,
        "os_name": get_os_name(),
        "os_version": determine_channel(),
        "architecture": platform.machine(),
        "manufacturer": get_windows_manufacturer(),
        "model": get_windows_model(),
        "serial_number": get_windows_serial(),
        "form_factor": get_windows_form_factor(),
        "hdd_capacity": get_windows_hdd_info()['Size'],
        "hdd_available": get_windows_hdd_info()['FreeSpace'],
        "is_managed": True,
        "cpu_percent": psutil.cpu_percent(interval=1, percpu=True),
        "virtual_memory": psutil.virtual_memory()._asdict()
    }

def get_device_info() -> dict:
    return _base_payload()


def update_device_info() -> dict:
    payload = get_device_info()
    payload.pop("mac_address", None)
    payload.pop("manufacturer", None)
    payload.pop("model", None)
    payload.pop("serial_number", None)
    return payload


def get_os_name() -> str:
    return (f"{platform.system()} {platform.win32_ver()[0]}")


def get_windows_info() -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REG_PATH) as key:
            return {
                "family": platform.win32_ver()[0],
                "release": winreg.QueryValueEx(key, "DisplayVersion")[0].lower(),
                "edition": winreg.QueryValueEx(key, "EditionID")[0].lower(),
            }
    except FileNotFoundError as f:
        return None


def determine_channel() -> str:
    info = get_windows_info()

    version = f"{info['family']}-{info['release']}"
    edition = info["edition"]

    if "iot" in edition and edition.endswith("s"):
        return f"{version}-iot-lts"

    if edition.endswith("s"):
        return f"{version}-e-lts"

    if "enterprise" in edition:
        return f"{version}-e"

    return f"{version}-w"



# UNTESTED
def get_windows_serial() -> str | None:
    # Command to get the BIOS serial number
    cmd = "Get-CimInstance Win32_BIOS | Select-Object SerialNumber | ConvertTo-Json"
    
    try:
        # Run the command and capture output
        serial = _powershell_json(cmd)
    except subprocess.CalledProcessError as f:
        return None

    return serial


# UNTESTED
def get_windows_manufacturer() -> str | None:
    # Command to get the Device Manufacturer
    cmd = "Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer | ConvertTo-Json"

    try:
        # Run the command and capture output
        manufacturer = _powershell_json(cmd)
    except subprocess.CalledProcessError as f:
        return None

    return manufacturer


# UNTESTED
def get_windows_model() -> str | None:
    # Command to get the Device Model
    cmd = "Get-CimInstance Win32_ComputerSystem | Select-Object Model | ConvertTo-Json"

    try:
        # Run the command and capture output
        model = _powershell_json(cmd)
    except subprocess.CalledProcessError as f:
        return None

    return model


# UNTESTED
def get_windows_form_factor() -> str | None:
    # Command to get the System Type (form factor)
    cmd = "Get-CimInstance Win32_SystemEnclosure | Select-Object ChassisTypes | ConvertTo-Json"
    chassis_map = {
    3: "Desktop", 4: "Low Profile Desktop", 5: "Pizza Box", 6: "Mini Tower", 
    7: "Tower", 8: "Portable", 9: "Laptop", 10: "Notebook", 11: "Hand Held", 
    12: "Docking Station", 13: "All in One", 14: "Sub Notebook", 15: "Space-Saving", 
    16: "Lunch Box", 17: "Main System Chassis", 30: "Tablet"
    }

    try:
        # Run the command and capture output
        form_factor = _powershell_json(cmd)

        types = []
        for line in form_factor.stdout.splitlines():
            line_str = line.strip()
            if line_str.isdigit():
                chassis_type = int(line_str)
                types.append(chassis_map.get(chassis_type, f"Unknown ({chassis_type})"))
    except subprocess.CalledProcessError as f:
        return None

    return form_factor



def get_windows_hdd_info() -> str | None:
    # Command to get HDD information (capacity and available space)
    cmd = "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID, Size, FreeSpace | ConvertTo-Json"

    try:
        # Run the command and capture output
        drives = _powershell_json(cmd)
        
        size = drives['Size'] = str(round(drives['Size']/GB,1)) + " GB"
        freespace = drives['FreeSpace'] = str(round(drives['FreeSpace']/GB, 1)) + " GB"
    except subprocess.CalledProcessError as f:
        return None

    return size, freespace



if __name__ == "__main__":
    run_agent_loop(get_device_info(), update_device_info())
        