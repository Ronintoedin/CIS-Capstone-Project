from scapy.all import *
import asyncio
import platform
import requests
import time
import json
from datetime import date
from decimal import Decimal


SCANNER_API_URL = "http://localhost:8000/api/discovery"



async def outdated_os_check():
    while True:
        os_name="Darwin"

        linux_response = requests.get("https://endoflife.date/api/linux.json").json()
        windows_response = requests.get("https://endoflife.date/api/windows.json").json()
        macos_response = requests.get("https://endoflife.date/api/macos.json").json()

        found = False

        if os_name == "Linux":
            current_cycle = ".".join(platform.release().split(".")[:2])
            for release in linux_response:
                if current_cycle == release['cycle']:
                    found = True
                    eol = release['eol']

                    if eol and date.fromisoformat(eol) < date.today():
                        print("Kernel is outdated.")
                    else:
                        print("Kernel is supported.") # Kernel should be ahead of EoL
                    break

            if not found:
                print('Kernel not found in API') # Kernel may be either unsupported or new enough not to be found using the EoL api.






        test_tuple = ('11', '10.0.26200', 'SP0', 'Multiprocessor Free')


        if os_name == "Windows":
            current_cycle = ".".join(platform.release().split(".")[:1])
            for release in windows_response:
                print(test_tuple[1])
                print(f"{release['latest']}, {release['cycle']}\n")
                





        test_tuple2 = ('10.12', ('', '', ''), 'arm64')

        if os_name == "Darwin":

            if Decimal(test_tuple2[0]) < 11:
                current_cycle = ".".join(test_tuple2[0].split(".")[:2])
            
            if Decimal(test_tuple2[0]) >= 11:
                current_cycle = "".join(test_tuple2[0].split(".")[:1])

            for release in macos_response:

                if current_cycle == release['cycle']:

                    found = True

                    eol = release['eol']

                    if eol and date.fromisoformat(eol) < date.today():
                        print(f"{release['codename']} is outdated.")

                    else:
                        print(f"{release['codename']} is supported.") # Kernel should be ahead of EoL

                    break

            if not found:
                print('OS release not found in API') # Kernel may be either unsupported or new enough not to be found using the EoL api.

        await asyncio.sleep(1800)


#____________________________________________________________________________________________________________________________________________
def _version_cycle(os_name: str, os_version: str) -> tuple[str, str] | None:
    name = os_name.lower()
    version = os_version.strip()
    if "windows" in name:
        major = re.search(r"\b(10|11)\b", version)
        return ("windows", major.group(1)) if major else None
    if "mac" in name or "darwin" in name:
        parts = version.split(".")
        try:
            cycle = ".".join(parts[:2]) if int(parts[0]) < 11 else parts[0]
        except (ValueError, IndexError):
            return None
        return "macos", cycle
    if "linux" in name:
        return "linux", ".".join(version.split(".")[:2])
    return None


def check_os_support(os_name: str, os_version: str) -> dict:
    """Return support status from endoflife.date, without treating API failure as EOL."""
    product_cycle = _version_cycle(os_name, os_version)
    if not product_cycle:
        return {"supported": None, "reason": "Unsupported or unrecognized OS"}

    product, cycle = product_cycle
    try:
        response = requests.get(
            f"https://endoflife.date/api/{product}.json", timeout=10
        )
        response.raise_for_status()
        releases = response.json()
    except (requests.RequestException, ValueError):
        return {"supported": None, "reason": "Compliance service unavailable"}

    release = next((item for item in releases if str(item["cycle"]) == cycle), None)
    if not release:
        return {"supported": None, "reason": f"Release cycle {cycle} was not found"}

    eol = release.get("eol")
    supported = not (isinstance(eol, str) and date.fromisoformat(eol) < date.today())
    return {
        "supported": supported,
        "cycle": cycle,
        "eol": eol,
        "latest": release.get("latest"),
        "reason": "Supported" if supported else "End of life",
    }














if __name__ == "__main__":
    while True:
        try:
            response = requests.post(SCANNER_API_URL)
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"Network discovery failed: {e}")
        time.sleep(300)