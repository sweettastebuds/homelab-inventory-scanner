# Homelab Server Inventory

Last Updated: 2025-01-15 14:32:20

---

## Server: white-ranger

**Status:** 🟢 ONLINE

### Basic Info
- **Hostname:** white-ranger
- **IP Address:** 10.3.8.30
- **Type:** Docker
- **Description:** Docker host

### Hardware
- **CPU:** Intel(R) Core(TM) i7-8700 CPU @ 3.20GHz (12 cores)
- **RAM:** 18.47GB / 31.25GB used
- **Disk:** 234G / 457G (54% used)
- **Uptime:** up 2 weeks, 3 days, 14 hours, 23 minutes

### Operating System
- **OS:** Ubuntu 22.04.3 LTS
- **Kernel:** 5.15.0-91-generic

### Docker
- **Version:** Docker version 24.0.7, build afdd53b
- **Running Containers:** 15
- **Compose Files Found:**
  - `/opt/docker/portainer/docker-compose.yml`
  - `/home/michael/docker/nginx/docker-compose.yml`

#### Running Containers

| Name | Image | Status | Ports |
|------|-------|--------|-------|
| portainer | portainer/portainer-ce:latest | Up 2 weeks | 0.0.0.0:9000->9000/tcp |
| nginx-proxy | nginx:alpine | Up 5 days | 0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp |
| homeassistant | homeassistant/home-assistant:latest | Up 2 weeks | 0.0.0.0:8123->8123/tcp |

---

## Server: s500

**Status:** 🟢 ONLINE

### Basic Info
- **Hostname:** s500
- **IP Address:** 10.3.8.40
- **Type:** Proxmox
- **Description:** Proxmox host server

### Hardware
- **CPU:** AMD Ryzen 9 5900X 12-Core Processor (24 cores)
- **RAM:** 64.2GB / 125.8GB used
- **Disk:** 456G / 915G (53% used)
- **Uptime:** up 4 weeks, 1 day, 8 hours, 15 minutes

### Operating System
- **OS:** Debian GNU/Linux 12 (bookworm)
- **Kernel:** 6.2.16-3-pve

### Proxmox
- **Version:** pve-manager/8.0.4/d258a813cfa6b390 (running kernel: 6.2.16-3-pve)

**Virtual Machines:**
```
      VMID NAME                 STATUS     MEM(MB)    BOOTDISK(GB) PID
       100 ubuntu-server       running    4096              32.00 12345
       101 windows-10          stopped    8192              60.00 0
       102 debian-test         running    2048              20.00 12567
```

**LXC Containers:**
```
      VMID       STATUS     LOCK         NAME
       200 running                 nginx-lxc
       201 running                 pihole
       202 stopped                 test-container
```

---

## Server: rpi

**Status:** 🔴 OFFLINE

---

## Summary

| Server | Status | OS | Containers | Uptime |
|--------|--------|----|-----------:|--------|
| white-ranger | 🟢 | Ubuntu 22.04.3 LTS | 15 | up 2 weeks, 3 days, 14 hours, 23 minutes |
| s500 | 🟢 | Debian GNU/Linux 12 (bookwo | 0 | up 4 weeks, 1 day, 8 hours, 15 minutes |
| rpi | 🔴 | Unknown | 0 | N/A |
