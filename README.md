# CyberPower SNMP Exporter

A lightweight Prometheus exporter for CyberPower UPSes with the RMCard205 SNMP management card.

## Features

- Battery metrics
- Runtime
- Battery age calculations
- Battery replacement schedule
- Prometheus `/metrics` endpoint

## Configuration

| Variable | Default |
|----------|---------|
| UPS_IP | 192.168.0.111 |
| COMMUNITY | public |
| PORT | 9120 |
