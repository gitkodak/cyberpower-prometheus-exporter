# CyberPower Prometheus Exporter


A Prometheus exporter for CyberPower UPS devices that exposes
battery-health metrics unavailable from generic SNMP exporters.

This exporter was originally written for a CyberPower PR3000RT2U with an
RMCard205 network management card, but it should work with other
CyberPower UPSes exposing the same MIB.

Unlike generic SNMP exporters, this exporter performs domain-specific
calculations such as battery age, replacement schedules, and overdue
replacement metrics.

---

## Example Grafana Dashboard

![Image of Grafana dashboard with UPS related panels](docs/assets/cyberpower-grafana.png)

---

## Features

- Native Prometheus metrics
- Battery replacement calculations
- Battery age metrics
- Replacement due date
- Days until (or past) replacement
- Exporter health metrics
- Zero Python runtime dependencies

---

## Why another exporter?

The Prometheus `snmp_exporter` is excellent, but it intentionally acts as
a generic SNMP translator.

This exporter adds UPS-specific knowledge that cannot be obtained by
mapping OIDs alone.

Examples include:

- Battery age
- Recommended replacement date
- Days overdue
- Calendar-aware month calculations

---

## Example metrics

```text
cyberpower_battery_charge_percent 100

cyberpower_battery_age_months 49.5

cyberpower_battery_days_overdue 228

cyberpower_battery_needs_replacing 1
```

---

## Installation

### Requirements

- Python 3.11+
- Net-SNMP (`snmpget`)

Ubuntu:

```bash
sudo apt install snmp
```

Clone:

```bash
git clone ...
```

Install:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

---

## Configuration

| Variable | Default | Description |
|-----------|---------|-------------|
| UPS_IP | 192.168.0.111 | UPS IP |
| COMMUNITY | public | SNMP v2 community |
| PORT | 9120 | HTTP port |

These values are supplied through environment variables whic makes it easy to
add them to docker compose, k8s, systemd, etc.

---

## Running

```bash
python -m cyberpower_prometheus_exporter
```

Metrics become available at

```
http://localhost:9120/metrics
```

---

## Prometheus configuration

```yaml
scrape_configs:
  - job_name: cyberpower

    scrape_interval: 30s

    static_configs:
      - targets:
          - ups-exporter:9120
```

---

## Exported metrics

See [the generated metric reference](docs/metrics.md) for the complete
list of metrics, units, types, and descriptions.

The metric reference is generated from the same definitions used by the
exporter:

```bash
make docs
```

---

## Development

Lint:

```bash
ruff check .
```

Format:

```bash
ruff format .
```

Test:

```bash
pytest
```

---

## Roadmap

- Docker image
- Grafana dashboard
- Additional CyberPower models (this will require help from people who have those models.)
- GitLab CI
- Support SNMPv3
- Configurable labels
- More battery health metrics
- Automated metric documentation generation

---

## License

MIT

---

