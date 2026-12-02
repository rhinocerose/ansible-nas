# Regenerates the Apps, Media apps, Alerts and Logs dashboards in roles/stats/files/dashboards.
# Usage (from the repo root): python3 misc/generate-dashboards.py roles/stats/files/dashboards
"""Generate the Ansible-NAS Grafana dashboards (apps, media, alerts, logs) as JSON."""
import json
import sys

OUT = sys.argv[1]
PROM = {"type": "prometheus", "uid": "ansible_nas"}
LOKI = {"type": "loki", "uid": "ansible_nas_loki"}


class Board:
    def __init__(self, uid, title, tags, variables, description, links=None):
        self.d = {
            "uid": uid, "title": title, "tags": ["ansible-nas"] + tags, "description": description,
            "editable": False, "graphTooltip": 1, "schemaVersion": 39, "version": 1, "refresh": "1m",
            "time": {"from": "now-24h", "to": "now"}, "timezone": "browser",
            "templating": {"list": variables}, "annotations": {"list": []}, "panels": [],
            "links": links or [{"title": "Ansible-NAS", "type": "dashboards", "tags": ["ansible-nas"], "asDropdown": True}],
        }
        self.x = self.y = self.rowh = 0
        self.next_id = 1

    def add(self, panel, w, h):
        if self.x + w > 24:
            self.x, self.y = 0, self.y + self.rowh
            self.rowh = 0
        panel["id"] = self.next_id
        self.next_id += 1
        panel["gridPos"] = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.d["panels"].append(panel)
        self.x += w
        self.rowh = max(self.rowh, h)

    def row(self, title):
        self.x, self.y = 0, self.y + self.rowh
        self.rowh = 0
        self.add({"type": "row", "title": title, "collapsed": False, "panels": []}, 24, 1)
        self.x, self.y, self.rowh = 0, self.y + 1, 0

    def write(self, name):
        with open(f"{OUT}/{name}", "w") as f:
            json.dump(self.d, f, indent=2)
            f.write("\n")


def targets(exprs, ds=PROM, instant=False):
    out = []
    for i, e in enumerate(exprs if isinstance(exprs, list) else [exprs]):
        expr, legend = e if isinstance(e, tuple) else (e, "")
        t = {"datasource": ds, "expr": expr, "refId": chr(65 + i), "legendFormat": legend}
        if instant:
            t.update(instant=True, range=False, format="table")
        out.append(t)
    return out


def stat(title, expr, unit="short", thresholds=None, desc="", mappings=None, decimals=None):
    steps = [{"color": "green", "value": None}] + [{"color": c, "value": v} for v, c in (thresholds or [])]
    defaults = {"unit": unit, "thresholds": {"mode": "absolute", "steps": steps}, "mappings": mappings or []}
    if decimals is not None:
        defaults["decimals"] = decimals
    return {"type": "stat", "title": title, "description": desc, "datasource": PROM, "targets": targets(expr),
            "fieldConfig": {"defaults": defaults, "overrides": []},
            "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                        "colorMode": "background", "graphMode": "none", "textMode": "value", "justifyMode": "center"}}


def series(title, exprs, unit="short", desc="", stack=False, ds=PROM, bars=False):
    custom = {"drawStyle": "bars" if bars else "line", "lineWidth": 1, "fillOpacity": 15, "showPoints": "never",
              "spanNulls": True, "stacking": {"mode": "normal" if stack else "none", "group": "A"}}
    return {"type": "timeseries", "title": title, "description": desc, "datasource": ds, "targets": targets(exprs, ds),
            "fieldConfig": {"defaults": {"unit": unit, "custom": custom}, "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
                        "tooltip": {"mode": "multi", "sort": "desc"}}}


def table(title, expr, rename, hide=(), desc="", unit=None):
    excl = {k: True for k in ["Time", "__name__", "job", "instance", "url"] + list(hide)}
    p = {"type": "table", "title": title, "description": desc, "datasource": PROM,
         "targets": targets(expr, instant=True),
         "transformations": [{"id": "organize", "options": {"excludeByName": excl, "renameByName": rename}}],
         "fieldConfig": {"defaults": {}, "overrides": []}, "options": {"showHeader": True, "cellHeight": "sm"}}
    if unit:
        p["fieldConfig"]["overrides"].append({"matcher": {"id": "byName", "options": "Value"},
                                              "properties": [{"id": "unit", "value": unit}]})
    return p


def query_var(name, label, query, multi=False, include_all=False, ds=PROM, hide=0):
    v = {"type": "query", "name": name, "label": label, "datasource": ds, "refresh": 1, "sort": 1, "hide": hide,
         "multi": multi, "includeAll": include_all, "options": [], "regex": "",
         "query": {"query": query, "refId": "StandardVariableQuery"} if ds is PROM else query,
         "definition": query, "current": {}}
    if include_all:
        v["allValue"] = ".*"
    return v


server = query_var("server", "Host", "label_values(system_uptime, host)", hide=0)
UP_MAP = [{"type": "value", "options": {"0": {"text": "DOWN", "color": "red"}, "1": {"text": "UP", "color": "green"}}}]

# ---------------------------------------------------------------- per-app dashboard
b = Board("ansible-nas-apps", "Ansible-NAS — Apps", ["docker"], [
    server,
    query_var("app", "App", 'label_values(docker_container_mem_usage{host="$server"}, container_name)'),
], "Resource use, restarts and network for one app (container) at a time. Pick the app at the top.")
sel = 'host="$server",container_name="$app"'
b.row("$app")
b.add(stat("Status", f'max(docker_container_status_uptime_ns{{{sel}}}) > bool 0', mappings=UP_MAP,
           thresholds=[(0, "red"), (1, "green")]), 4, 4)
b.add(stat("Uptime", f'max(docker_container_status_uptime_ns{{{sel}}}) / 1e9', unit="s"), 4, 4)
b.add(stat("Restarts (24h)", f'changes(max(docker_container_status_started_at{{{sel}}})[24h:5m])',
           thresholds=[(1, "orange"), (3, "red")]), 4, 4)
b.add(stat("CPU now", f'max(docker_container_cpu_usage_percent{{{sel},cpu="cpu-total"}})', unit="percent",
           thresholds=[(70, "orange"), (90, "red")], decimals=1), 4, 4)
b.add(stat("Memory now", f'max(docker_container_mem_usage{{{sel}}})', unit="bytes"), 4, 4)
b.add(stat("Memory vs limit", f'max(docker_container_mem_usage{{{sel}}}) / max(docker_container_mem_limit{{{sel}}}) * 100',
           unit="percent", thresholds=[(80, "orange"), (95, "red")], decimals=0), 4, 4)
b.add(series("CPU", [(f'max(docker_container_cpu_usage_percent{{{sel},cpu="cpu-total"}})', "CPU %")], unit="percent"), 12, 8)
b.add(series("Memory", [(f'max(docker_container_mem_usage{{{sel}}})', "used"),
                        (f'max(docker_container_mem_limit{{{sel}}})', "limit")], unit="bytes"), 12, 8)
b.add(series("Network", [(f'sum(rate(docker_container_net_rx_bytes{{{sel}}}[$__rate_interval]))', "received"),
                         (f'-sum(rate(docker_container_net_tx_bytes{{{sel}}}[$__rate_interval]))', "sent")],
             unit="Bps", desc="Sent is drawn below zero."), 12, 8)
b.add(series("Disk I/O", [(f'sum(rate(docker_container_blkio_io_service_bytes_recursive_read{{{sel}}}[$__rate_interval]))', "read"),
                          (f'-sum(rate(docker_container_blkio_io_service_bytes_recursive_write{{{sel}}}[$__rate_interval]))', "write")],
             unit="Bps", desc="Writes are drawn below zero."), 12, 8)
b.add(series("Restarts", [(f'changes(max(docker_container_status_started_at{{{sel}}})[1h:1m])', "restarts per hour")],
             bars=True), 12, 7)
b.add(series("Processes", [(f'max(docker_container_status_pid{{{sel}}}) > bool 0', "running")]), 12, 7)
b.write("ansible-nas-apps.json")

# ---------------------------------------------------------------- media apps dashboard
b = Board("ansible-nas-media", "Ansible-NAS — Media apps", ["media"], [server],
          "Library, queue and health metrics from Sonarr, Radarr, Lidarr, Prowlarr and SABnzbd, collected by Exportarr. "
          "An app shows no data until it is enabled and its API key is set in stats_exportarr_api_keys.")
b.row("Status")
for app in ["sonarr", "radarr", "lidarr", "prowlarr"]:
    b.add(stat(app.capitalize(), f"max({app}_system_status)", mappings=UP_MAP, thresholds=[(0, "red"), (1, "green")]), 4, 4)
b.add(stat("SABnzbd", 'max(up{job="exportarr-sabnzbd"})', mappings=UP_MAP, thresholds=[(0, "red"), (1, "green")]), 4, 4)
b.add(stat("Health issues", 'sum({__name__=~"(sonarr|radarr|lidarr|prowlarr)_system_health_issues"}) or vector(0)',
           thresholds=[(1, "orange")]), 4, 4)
b.add(table("Health issues by app", '{__name__=~"(sonarr|radarr|lidarr|prowlarr)_system_health_issues"} > 0',
            {"app": "App", "source": "Source", "type": "Type", "message": "Message", "wikiurl": "Help"},
            hide=["Value"]), 24, 6)
b.row("Library")
b.add(stat("Series", "max(sonarr_series_total)"), 4, 4)
b.add(stat("Episodes missing", "max(sonarr_episode_missing_total)", thresholds=[(1, "orange")]), 4, 4)
b.add(stat("Movies", "max(radarr_movie_total)"), 4, 4)
b.add(stat("Movies missing", "max(radarr_movie_missing_total)", thresholds=[(1, "orange")]), 4, 4)
b.add(stat("Artists", "max(lidarr_artists_total)"), 4, 4)
b.add(stat("Albums missing", "max(lidarr_albums_missing_total)", thresholds=[(1, "orange")]), 4, 4)
b.add(series("Missing over time", [("max(sonarr_episode_missing_total)", "episodes"),
                                   ("max(radarr_movie_missing_total)", "movies"),
                                   ("max(lidarr_albums_missing_total)", "albums")]), 12, 8)
b.add(series("Library size on disk", [("sum(sonarr_series_filesize_bytes)", "TV"),
                                      ("sum(radarr_movie_filesize_total)", "movies"),
                                      ("sum(lidarr_artists_filesize_bytes)", "music")], unit="bytes"), 12, 8)
b.row("Queues and downloads")
b.add(series("Queue by app", [('sum by (app) ({__name__=~"(sonarr|radarr|lidarr)_queue_total"})', "{{app}}"),
                              ("max(sabnzbd_queue_length)", "sabnzbd")]), 12, 8)
b.add(series("SABnzbd speed", [("max(sabnzbd_speed_bps)", "speed")], unit="Bps"), 12, 8)
b.add(stat("SABnzbd remaining", "max(sabnzbd_remaining_bytes)", unit="bytes"), 6, 4)
b.add(stat("SABnzbd time left", "max(sabnzbd_time_estimate_seconds)", unit="s"), 6, 4)
b.add(stat("SABnzbd paused", "max(sabnzbd_paused_all)",
           mappings=[{"type": "value", "options": {"0": {"text": "running", "color": "green"},
                                                   "1": {"text": "PAUSED", "color": "orange"}}}]), 6, 4)
b.add(stat("SABnzbd downloaded (total)", "max(sabnzbd_downloaded_bytes)", unit="bytes"), 6, 4)
b.row("Indexers (Prowlarr)")
b.add(stat("Indexers enabled", "max(prowlarr_indexer_enabled_total)"), 6, 4)
b.add(stat("Failed queries (24h)", "sum(increase(prowlarr_indexer_failed_queries_total[24h]))",
           thresholds=[(1, "orange")], decimals=0), 6, 4)
b.add(stat("Grabs (24h)", "sum(increase(prowlarr_indexer_grabs_total[24h]))", decimals=0), 6, 4)
b.add(stat("Query success (24h)", "1 - sum(increase(prowlarr_indexer_failed_queries_total[24h])) / "
                                  "clamp_min(sum(increase(prowlarr_indexer_queries_total[24h])), 1)",
           unit="percentunit", decimals=1, thresholds=[]), 6, 4)
b.add(series("Queries by indexer", [("sum by (indexer) (rate(prowlarr_indexer_queries_total[$__rate_interval]))", "{{indexer}}")],
             unit="reqps"), 12, 8)
b.add(series("Failed queries by indexer",
             [("sum by (indexer) (rate(prowlarr_indexer_failed_queries_total[$__rate_interval]))", "{{indexer}}")],
             unit="reqps"), 12, 8)
b.row("Storage")
b.add(table("Root folder free space", '{__name__=~"(sonarr|radarr|lidarr)_rootfolder_freespace_bytes"}',
            {"app": "App", "path": "Folder", "Value": "Free"}, unit="bytes"), 24, 6)
b.write("ansible-nas-media.json")

# ---------------------------------------------------------------- alerts dashboard
b = Board("ansible-nas-alerts", "Ansible-NAS — Alerts", ["alerts"], [],
          "Alerts from the Prometheus rules in roles/stats/templates/alerts.yml.j2.")
b.add(stat("Firing", 'count(ALERTS{alertstate="firing"}) or vector(0)', thresholds=[(1, "red")]), 6, 4)
b.add(stat("Critical", 'count(ALERTS{alertstate="firing",severity="critical"}) or vector(0)', thresholds=[(1, "red")]), 6, 4)
b.add(stat("Pending", 'count(ALERTS{alertstate="pending"}) or vector(0)', thresholds=[(1, "orange")],
           desc="Conditions that are true but have not lasted long enough to fire yet."), 6, 4)
b.add(stat("Scrape targets down", 'count(up == 0) or vector(0)', thresholds=[(1, "red")]), 6, 4)
b.add(table("Firing now", 'ALERTS{alertstate="firing"}',
            {"alertname": "Alert", "severity": "Severity", "container_name": "Container", "path": "Path",
             "drive": "Drive", "app": "App"}, hide=["alertstate", "Value", "host"]), 24, 9)
b.add(table("Pending", 'ALERTS{alertstate="pending"}',
            {"alertname": "Alert", "severity": "Severity", "container_name": "Container", "path": "Path",
             "drive": "Drive", "app": "App"}, hide=["alertstate", "Value", "host"]), 24, 6)
b.add(series("Alerts over time", [('count by (alertname) (ALERTS{alertstate="firing"})', "{{alertname}}")],
             stack=True, bars=True), 24, 8)
b.write("ansible-nas-alerts.json")

# ---------------------------------------------------------------- logs dashboard (Loki)
b = Board("ansible-nas-logs", "Ansible-NAS — Logs", ["logs"], [
    query_var("container", "Container", 'label_values({job="docker"}, container)', multi=True, include_all=True, ds=LOKI),
    {"type": "textbox", "name": "search", "label": "Search", "query": "", "current": {"text": "", "value": ""}, "hide": 0},
], "Container logs and the systemd journal, collected by Alloy and stored in Loki (logging_stack role).")
cont = 'job="docker",container=~"$container"'
b.add(series("Log lines by container", [(f'sum by (container) (count_over_time({{{cont}}} |~ "(?i)$search" [$__auto]))', "{{container}}")],
             ds=LOKI, stack=True, bars=True), 12, 8)
b.add(series("Errors by container",
             [(f'sum by (container) (count_over_time({{{cont}}} |~ "(?i)(error|exception|fatal|panic|fail)" [$__auto]))', "{{container}}")],
             ds=LOKI, stack=True, bars=True,
             desc="Lines that contain error, exception, fatal, panic or fail (case-insensitive)."), 12, 8)
logs_opts = {"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending", "enableLogDetails": True,
             "dedupStrategy": "none", "prettifyLogMessage": False, "showLabels": False, "showCommonLabels": False}
b.add({"type": "logs", "title": "Container logs", "datasource": LOKI, "options": logs_opts,
       "targets": targets(f'{{{cont}}} |~ "(?i)$search"', LOKI)}, 24, 14)
b.add({"type": "logs", "title": "System journal (warnings and worse)", "datasource": LOKI, "options": logs_opts,
       "targets": targets('{job="systemd-journal",level=~"emerg|alert|crit|err|warning"} |~ "(?i)$search"', LOKI)}, 24, 10)
b.write("ansible-nas-logs.json")
print("ok")
