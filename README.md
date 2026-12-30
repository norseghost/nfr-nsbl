Yeah, I still don't like vowels

# What

Ansible playbooks to set up my local and remote IT infrastructure

- [x] Enroll: onboard new servers, installing ansible ssh key
- [x] Harden:
    - [x] Create user, add to sudo group
    - [x] Copy ssh public key
    - [x] Install ufw, let ssh through
- [x] Caddy reverse proxy
    - [x] Drop in `<service>.caddy` config set up
- [x] Headscale orchestrator
   - [x] Set up personal and infrastructure users
   - [x] Headscale API key stored in vault
   - [x] `headscale.caddy` service description
   - [x] Set a record of service domain on Cloudflare
- [-] Tailscale clients
    - [x] Enroll new servers
    - [x] Gracefully handle changed parameter; fs
    - [ ] New servers with same names as old need to be removed
- [ ] Docker host
     - [ ] Add docker.org repository
     - [ ] Decide which services are Docker appropriate
     - [ ] Long term, decouple Docker orchestration
     - [ ] Find a Docker orchestration manager
- [x] UnRAID backups
    - [x] flash backed up daily, if changed
    - [x] Snapshots of selected directories using btrbk
         - [x] Backups to remote server
         - [x] cronjob installed
- [-] Remote backup server
    - [ ] Ensure Btrfs filesystem at backup location (is currently manual)
    - [x] Install btrbk
    - [ ] Install copyparty for read only recovery
        - [ ] photos can be browsed
- [ ] Monitoring
    - [x] VictoriaMetrics/VictoriaLogs/Grafana/vmalert on one home docker host (`monitoring_server`)
    - [x] vmagent, node_exporter, vector (+ smartctl, cAdvisor) on every host (`monitoring_agent`)
    - [ ] OPNsense: node_exporter plugin, API user, remote syslog (see roles/monitoring_server/README.md)
    - [ ] Unraid: remote syslog, Compose Manager plugin
    - [ ] Backup age metric from btrbk
- [x] Notifications
    - [x] ntfy.sh
    - [ ] Add drop in templates etc from other hosts
- [ ] OPNSense (a big one)
    - [ ] Add Tailscale subnet router setup via API
    - [ ] Back up settings to NAS (from there to offsite backup)
- [ ] CI/CD pipeline
    - [ ] A local git server (Forgejo probably)
    - [ ] A CI/CD runner. More research is needed

# OCI inventory and firewall

OCI hosts come from `hosts.oci.yml`. Services declare their ports in `<role>_nsg_rules`,
and `roles/oci_nsg` keeps one Network Security Group per service.

```bash
# into the same Python environment that runs ansible
python -m pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml

ansible-inventory --graph vps                  # read-only
ansible-playbook oci-firewall.yml --check      # plan
ansible-playbook oci-firewall.yml              # apply (adds only)
```

- Undeclared rules are reported, and deleted only with `-e oci_nsg_purge=true`
  (a JSON backup lands in `.nsg-backups/`).
- Detach a host from a service's NSG with `oci_nsg_state: absent`.
- NSGs add to the subnet's security list. A port allowed there stays open.
- Oracle advises against UFW on its Ubuntu images; `harden` and `caddy` still enable it.
- A dedicated (non-admin) API user needs:

```
Allow group ansible to inspect compartments in tenancy
Allow group ansible to read instance-family in tenancy
Allow group ansible to read virtual-network-family in tenancy
Allow group ansible to manage network-security-groups in tenancy
Allow group ansible to manage vcns in tenancy where request.operation = 'CreateNetworkSecurityGroup'
Allow group ansible to use vnics in tenancy
```
