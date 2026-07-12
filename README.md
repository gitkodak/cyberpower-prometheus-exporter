# CyberPower Prometheus Exporter

A lightweight Prometheus exporter for CyberPower UPS devices using SNMP.

The exporter currently targets the CyberPower PR3000RT2U equipped with an RMCard205 network management card.

## Features

- Battery charge
- Battery voltage
- Battery temperature
- Estimated runtime
- UPS battery status
- Battery replacement indicator
- Battery replacement date
- Battery age calculations
- Recommended replacement date calculations
- Exporter health metrics

## Requirements

This exporter shells out to the Net-SNMP utilities.

On Debian/Ubuntu:

```bash
sudo apt install snmp
```

## Configuration

The exporter reads the following environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `UPS_IP` | `192.168.0.111` | UPS IP address |
| `COMMUNITY` | `public` | SNMP v2 community string |
| `PORT` | `9120` | HTTP listen port |

## Running from source

```bash
python -m cyberpower_prometheus_exporter
```

or

```bash
cyberpower-prometheus-exporter
```

The metrics endpoint will be available at:

```
http://localhost:9120/metrics
```

## Development

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the project in editable mode:

```bash
pip install -e ".[dev]"
```

Run the exporter:

```bash
UPS_IP=192.168.0.111 \
COMMUNITY=public \
PORT=9120 \
python -m cyberpower_prometheus_exporter
```

Run linting:

```bash
ruff check .
ruff format --check .
```

Run tests:

```bash
pytest
```

## License

MIT
