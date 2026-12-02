---
title: "Logging stack"
---

Homepage: <https://grafana.com/oss/loki/>

The logging stack collects the logs of every Docker container and the systemd journal with [Grafana Alloy](https://grafana.com/docs/alloy/), stores them in [Loki](https://grafana.com/oss/loki/), and shows them in Grafana.

## Usage

Set `logging_stack_enabled: true` in your `inventories/<your_inventory>/nas.yml` file. Enable the [stats](stats.md) role too (`stats_enabled: true`): it provides Grafana, adds Loki as a data source and provisions the **Ansible-NAS — Logs** dashboard.

Logs are kept for `logging_stack_retention_period` (default `720h`, 30 days) in `logging_stack_data_directory` (default `{{ docker_home }}/logging`).

Loki listens on port 3100 and Alloy's status page on port 12345. Neither is exposed through Traefik.

## Specific configuration

Container logs carry the labels `job="docker"`, `container` and `stream`. Journal entries carry `job="systemd-journal"`, `unit` and `level`. For example, in Grafana's Explore view:

```text
{job="docker", container="sonarr"} |= "error"
```
