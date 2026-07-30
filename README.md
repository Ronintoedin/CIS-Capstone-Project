# ComplianceGrid

ComplianceGrid is a lightweight IT asset inventory and compliance dashboard. It combines network discovery with optional Windows, macOS, and Linux agents to track endpoint identity, health, availability, and operating-system support.

## What is included

- FastAPI REST API and interactive documentation
- SQLite development database by default; PostgreSQL through configuration
- SQLAlchemy models for devices, status, ping history, alerts, tags, users, processes, and applications
- ARP, `fping`, reverse-DNS, and optional Nmap discovery
- OS lifecycle checks using [endoflife.date](https://endoflife.date/)
- Cross-platform agents that send hardware and utilization heartbeats
- Responsive browser dashboard with inventory, filters, metrics, alerts, and device details

## Quick start

Python 3.11 or newer is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn BACKEND.main:app --reload
```

Open <http://127.0.0.1:8000>. API documentation is available at <http://127.0.0.1:8000/docs>.

The first launch creates `BACKEND/compliancegrid.db`. To use PostgreSQL instead:

```bash
export DATABASE_URL='postgresql+psycopg://user:password@localhost/compliancegrid'
uvicorn BACKEND.main:app
```

## Network discovery

Set the networks that the server may scan, then start a scan from the dashboard:

```bash
export DISCOVERY_SUBNETS='192.168.1.0/24,10.0.0.0/24'
```

ARP discovery needs Scapy and elevated packet permissions. `fping` and Nmap are optional system packages; the scanner skips unavailable methods rather than failing the service.

Only scan networks you own or are authorized to assess.

## Device agents

Install the Python dependencies on an endpoint, copy the `INSTALLERS` directory, and run the platform script:

```bash
python INSTALLERS/linux-installer.py --server http://server-address:8000 --once
python INSTALLERS/macos-installer.py --server http://server-address:8000 --once
py INSTALLERS/windows-installer.py --server http://server-address:8000 --once
```

Remove `--once` to send a heartbeat every five minutes. Useful options:

```text
--interval 60    heartbeat interval (minimum 30 seconds)
--print          print collected data without sending it
```

The same settings can be supplied through `COMPLIANCEGRID_URL` and `HEARTBEAT_INTERVAL`. The server marks an agent offline after `DEVICE_OFFLINE_AFTER` seconds (15 minutes by default). In production, run the agent as a systemd service, launch daemon, or Windows scheduled task/service.

## Configuration

Copy `.env.example` values into your environment or service manager. The application deliberately keeps credentials out of source control.

## API overview

- `GET /api/dashboard` — summary counts
- `GET|POST /api/devices` — inventory
- `GET|PUT|DELETE /api/devices/{id}` — device management
- `POST /api/heartbeat` — managed-agent upsert and health report
- `POST /api/discovery` — background network discovery
- `GET /api/devices/{id}/compliance` — OS lifecycle evaluation
- `GET /api/alerts` — active or historical alerts
- `PATCH /api/alerts/{id}/acknowledge` — acknowledge an alert
- `GET|POST /api/tags` and `DELETE /api/tags/{id}` — tag management
- `POST|DELETE /api/devices/{device_id}/tags/{tag_id}` — assign or remove tags

## Production notes

Before exposing ComplianceGrid outside a trusted network, add authentication, HTTPS, database migrations, and a proper process supervisor. The current API intentionally focuses on a complete local-network MVP and does not implement user login yet.

```
source .venv/bin/activate
uvicorn BACKEND.main:app --reload



source .venv/bin/activate
python INSTALLERS/macos-installer.py --server http://127.0.0.1:8000 --once

Heartbeat accepted for APPLEs-MacBook-Pro.local (device 1)

```
