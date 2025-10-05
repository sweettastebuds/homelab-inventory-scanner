# Homelab Inventory Scanner - Usage Examples

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Make script executable (Linux/Mac)
chmod +x homelab-inventory-scanner.py
```

## Basic Usage

```bash
# Run with default settings (creates servers.yaml if not found)
python homelab-inventory-scanner.py

# This will:
# - Read servers.yaml
# - Scan all servers via SSH
# - Generate homelab_inventory.json
# - Generate homelab_inventory.md
```

## Command-Line Options

### Custom Config File
```bash
python homelab-inventory-scanner.py -c /path/to/my-servers.yaml
```

### Custom Output File Names
```bash
python homelab-inventory-scanner.py -o my_homelab_scan
# Creates: my_homelab_scan.json and my_homelab_scan.md
```

### Test SSH Connectivity Only
```bash
python homelab-inventory-scanner.py --test-connection
# Output:
# ============================================================
# Testing SSH Connections...
# ============================================================
#
# white-ranger         10.3.8.30       ✓ Connected
# s500                 10.3.8.40       ✓ Connected
# rpi                  10.3.8.53       ✗ Failed
```

### Output Format Control
```bash
# JSON only
python homelab-inventory-scanner.py --json-only

# Markdown only
python homelab-inventory-scanner.py --markdown-only
```

### Disable Emojis (for terminals without Unicode support)
```bash
python homelab-inventory-scanner.py --no-emojis
# Output will use [ONLINE]/[OFFLINE]/[OK]/[WARN]/[X] instead of emojis
```

### Custom Docker Compose Search Paths
```bash
python homelab-inventory-scanner.py --compose-paths /opt /home /srv /docker
```

## Combined Options Examples

```bash
# Production scan with custom settings
python homelab-inventory-scanner.py \
  -c production-servers.yaml \
  -o production-inventory-2025-01-15 \
  --compose-paths /opt /srv/docker

# Quick connectivity test without emojis
python homelab-inventory-scanner.py --test-connection --no-emojis

# Generate only markdown report with custom name
python homelab-inventory-scanner.py -o weekly-report --markdown-only
```

## SSH Key Setup (Recommended)

For passwordless scanning, set up SSH keys:

```bash
# Generate SSH key (if you don't have one)
ssh-keygen -t ed25519 -C "homelab-scanner"

# Copy to each server
ssh-copy-id user@10.3.8.30
ssh-copy-id root@10.3.8.40

# Verify connection works without password
ssh user@10.3.8.30 echo "success"
```

## Configuration File Format

```yaml
servers:
  - name: server1              # Unique server name
    ip: 192.168.1.10          # IP address or hostname
    user: admin               # SSH username
    type: docker              # Server type (informational)
    description: Docker host  # Optional description

  - name: server2
    ip: 192.168.1.11
    user: root
    type: proxmox
    description: Proxmox host
```

## Automation Examples

### Daily Cron Job
```bash
# Add to crontab (crontab -e)
0 2 * * * cd /path/to/scanner && python homelab-inventory-scanner.py -o daily-scan-$(date +\%Y\%m\%d) >> scanner.log 2>&1
```

### Weekly Report
```bash
#!/bin/bash
# weekly-inventory.sh
cd /path/to/scanner
python homelab-inventory-scanner.py -o weekly-$(date +\%Y-\%W)
# Optional: email the markdown file
# cat weekly-*.md | mail -s "Weekly Homelab Inventory" admin@example.com
```

### Git-Tracked Inventory
```bash
#!/bin/bash
# Track inventory changes in git
cd /path/to/scanner
python homelab-inventory-scanner.py
git add homelab_inventory.json homelab_inventory.md
git commit -m "Inventory scan $(date +\%Y-\%m-\%d)"
git push
```

## Troubleshooting

### "Permission denied (publickey)"
- Ensure SSH keys are set up correctly
- Or add password authentication (less secure, requires manual interaction)

### "Connection timeout"
- Verify server IP addresses are correct
- Check network connectivity: `ping 10.3.8.30`
- Verify firewall allows SSH (port 22)

### "Config file must contain 'servers' key"
- Check your YAML syntax
- Ensure the file has a `servers:` top-level key

### Empty or missing data in output
- Some commands may not work on all Linux distributions
- Check SSH user has necessary permissions
- For Docker: user must be in `docker` group or use root
- For Proxmox: typically requires root user

## Advanced Usage Ideas

### Compare Two Scans
```bash
# Take baseline scan
python homelab-inventory-scanner.py -o baseline

# Later, take another scan
python homelab-inventory-scanner.py -o current

# Compare with diff or jq
diff baseline.json current.json
# or
jq -s '.[0] - .[1]' baseline.json current.json
```

### Extract Specific Information
```bash
# List all Docker containers across all hosts
jq -r '.[] | select(.docker) | .name as $host | .docker.containers[] | "\($host): \(.name) (\(.image))"' homelab_inventory.json

# Find servers with high memory usage
jq -r '.[] | select(.hardware.ram_used_gb / .hardware.ram_total_gb > 0.8) | .name' homelab_inventory.json

# List all servers with uptime less than 1 day
jq -r '.[] | select(.hardware.uptime | contains("hours")) | .name' homelab_inventory.json
```

## Help
```bash
python homelab-inventory-scanner.py --help
```
