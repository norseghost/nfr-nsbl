# Monitoring

Two roles, one stack:

- `monitoring_server` (one home docker host): VictoriaMetrics, VictoriaLogs, vmalert (metrics and
  logs), Alertmanager, Grafana. Alerts go to a topic on your ntfy.
- `monitoring_agent` (every host): node_exporter, vmagent, vector, plus smartctl_exporter and
  cAdvisor where they make sense. Agents **push** to the server over the tailnet, so NAT and
  firewalls on the VPS/OCI side need nothing opened, and vmagent/vector buffer to disk when the
  server is unreachable.

## First time

1. Put the home docker host in `hosts.yml` under `monitoring_server` (it must be on the tailnet).
   On Unraid (mimer) the data goes to `/mnt/user/appdata/monitoring`.
2. Vault (`group_vars/all/secrets.yml`):
   - `monitoring_grafana_admin_password`
   - `monitoring_ntfy_password`: password of the ntfy user `alertmanager`
3. ntfy: create that user and let it write to the topic. Hash a password with `ntfy user hash`,
   add the user (role `user`) to `ntfy_users` **in the vault**, and set in `host_vars/forsete`:
   ```yaml
   ntfy_access:
     - "alertmanager:monitoring:write-only"
     - "norseghost:monitoring:read-only"
   ```
   Re-run the `ntfy` role, then subscribe to the `monitoring` topic on your phone.
   For headscale metrics, re-run the `headscale` role. It restarts headscale, and with
   `headscale_version: latest` also upgrades it, so pin with `-e headscale_version=<installed>`.
4. Uncomment the two monitoring plays in `nfr.yml` and run them, server first.
   Each agent finishes by waiting for its own metrics and logs to show up on the server, so a green
   run means data is flowing.
5. Grafana is at `http://<server>.ts.h0g.in:3000` (user `admin`). Dashboards for node_exporter,
   VictoriaMetrics, vmagent and vmalert are provisioned under **Monitoring**.

## OPNsense (manual, it has no docker)

- Plugins: install `os-node_exporter`, enable it (port 9100) and allow the server to reach it
  (rule: LAN to This Firewall, TCP 9100).
- Logs: System, Settings, Logging, add a remote target `<server>:5140` (TCP, RFC 5424). Firewall
  logs arrive as `app_name:=filterlog`. Ship only what you want to keep.
- API metrics (gateways, Unbound, DHCP, pf counters): create an API user with the privileges in the
  [exporter's table](https://github.com/AthennaMind/opnsense-exporter#opnsense-user-permissions),
  put `monitoring_opnsense_api_key` / `monitoring_opnsense_api_secret` in the vault, set
  `monitoring_server_opnsense: true` in `group_vars/monitoring_server.yml`, re-run.
  Dashboard: import Grafana id `21113`.

## Unraid (manual)

- Install the **Compose Manager** plugin (Unraid has docker but no compose). The agent role stops with
  a message if `docker compose` is missing.
- Settings, Syslog Server: remote server `<server>`, port `5140`.
- SMART polling skips spun-down disks (`--smartctl.powermode-check=standby`), so it will not wake them.

## Baseline alerts

The hour-of-week recording rules start building history on day one. The alerts that use them
(`HostCpuUnusual`, `HostUpstreamTrafficUnusual`, ...) are off until you have about four weeks of data and
the dashboards look normal: set `monitoring_server_baseline_alerts: true`. Before then there is
nothing for them to compare against.

## Things you will want to touch

| What | Where |
|---|---|
| Dead man's switch URL (healthchecks.io, Uptime Kuma push monitor) | `monitoring_server_watchdog_url` |
| Retention | `monitoring_server_retention` |
| Narrow what the server publishes on (default: every interface) | `monitoring.server_bind_addr` in `group_vars/all/monitoring.yml` |
| Per-host scrape jobs (headscale, a Minecraft exporter) | `monitoring_agent_extra_scrapes` in `host_vars` |
| Textfile metrics (backup age, Unraid array state) | drop `*.prom` in `<agent dir>/textfile` |
| Image versions | `monitoring_*_images` in the role defaults |

## Gotchas

- OCI hosts come from `hosts.oci.yml`; install `requirements.txt` and `requirements.yml` first.
  Monitoring declares no `*_nsg_rules` on purpose: agents only connect out, over the tailnet.
- Docker-published ports bypass ufw. The server stack publishes on `monitoring.server_bind_addr`;
  nothing in it authenticates writes, so anything that can reach those ports can write metrics and logs.
- Alerts are delivered by ntfy on forsete. If forsete is the thing that is down, nothing arrives:
  point an external check (the Watchdog URL, a push monitor) at it.
- Logs from the agents carry `host` and `service`. Syslog from OPNsense and Unraid carries `hostname` and
  `app_name` instead, so LogsQL queries over both need both.
- `HostMetricsMissing` stays firing for a day after you decommission a host, then clears.
