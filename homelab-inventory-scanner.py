#!/usr/bin/env python3
"""
Homelab Inventory Scanner
Automatically collects server information via SSH and generates inventory documentation
"""

import subprocess
import json
import yaml
from datetime import datetime
import sys
import argparse
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import csv
from typing import Optional, List, Dict, Any


class HomelabScanner:
    """
    A scanner for collecting inventory information from homelab servers via SSH.

    Attributes:
        config_file (str): Path to the YAML configuration file containing server details
        use_emojis (bool): Whether to use emoji characters in output
        compose_search_paths (list): Directories to search for docker-compose files
        servers (list): List of server configurations loaded from config file
        inventory (dict): Collected inventory data for all servers
    """

    def __init__(self, config_file="servers.yaml", use_emojis=True, compose_search_paths=None,
                 ssh_key_path=None, max_retries=2, parallel=True, max_workers=5):
        """
        Initialize the HomelabScanner.

        Args:
            config_file (str): Path to server configuration YAML file
            use_emojis (bool): Enable/disable emoji output for terminal compatibility
            compose_search_paths (list): Custom paths to search for docker-compose files
            ssh_key_path (str): Path to SSH private key file
            max_retries (int): Maximum number of retry attempts for SSH commands
            parallel (bool): Enable parallel scanning of servers
            max_workers (int): Maximum number of parallel worker threads
        """
        self.config_file = config_file
        self.use_emojis = use_emojis
        self.compose_search_paths = compose_search_paths or ["/opt", "/home"]
        self.ssh_key_path = ssh_key_path
        self.max_retries = max_retries
        self.parallel = parallel
        self.max_workers = max_workers
        self.servers = self.load_config()
        self.inventory = {}
        self.logger = logging.getLogger(__name__)

    def load_config(self):
        """
        Load server configuration from YAML file.

        Returns:
            list: List of server configuration dictionaries

        Raises:
            SystemExit: If config file is not found or contains invalid data
        """
        try:
            with open(self.config_file, "r") as f:
                config = yaml.safe_load(f)
                if not config or "servers" not in config:
                    logging.error("Config file must contain 'servers' key")
                    sys.exit(1)
                return config["servers"]
        except FileNotFoundError:
            logging.warning(f"Config file {self.config_file} not found!")
            logging.info("Creating sample config file...")
            self.create_sample_config()
            sys.exit(1)
        except yaml.YAMLError as e:
            logging.error(f"Error parsing YAML config: {e}")
            sys.exit(1)
        except Exception as e:
            logging.error(f"Error loading config: {e}")
            sys.exit(1)

    def create_sample_config(self):
        """
        Create a sample configuration file with example server entries.

        Creates a YAML file with two example server configurations to help users
        get started with the proper format.
        """
        sample = {
            "servers": [
                {
                    "name": "server1",
                    "ip": "192.168.1.10",
                    "user": "admin",
                    "type": "docker",
                    "description": "Docker host",
                },
                {
                    "name": "server2",
                    "ip": "192.168.1.11",
                    "user": "root",
                    "type": "proxmox",
                    "description": "Proxmox host",
                },
            ]
        }

        with open(self.config_file, "w") as f:
            yaml.dump(sample, f, default_flow_style=False)
        print(f"Sample config created: {self.config_file}")
        print("Please edit with your actual server details and run again.")

    def run_ssh_command(self, server: Dict[str, Any], command: str, retry_count: int = 0) -> Optional[str]:
        """
        Execute SSH command on remote server with retry logic.

        Args:
            server (dict): Server configuration containing 'user', 'ip', and 'name'
            command (str): Shell command to execute on remote server
            retry_count (int): Current retry attempt number

        Returns:
            str or None: Command output if successful, None if failed or timed out
        """
        # Build SSH command as a list for security (avoid shell=True)
        ssh_cmd = [
            "ssh",
            "-o", "ConnectTimeout=10",
            "-o", "BatchMode=yes",  # Fail if password is required
        ]

        # Add SSH key if specified
        if self.ssh_key_path:
            ssh_cmd.extend(["-i", self.ssh_key_path])

        ssh_cmd.extend([
            f"{server['user']}@{server['ip']}",
            command
        ])

        try:
            result = subprocess.run(
                ssh_cmd, capture_output=True, text=True, timeout=30
            )
            return result.stdout.strip() if result.returncode == 0 else None
        except subprocess.TimeoutExpired:
            if retry_count < self.max_retries:
                self.logger.debug(f"Timeout on {server['name']}, retrying ({retry_count + 1}/{self.max_retries})...")
                time.sleep(2 ** retry_count)  # Exponential backoff
                return self.run_ssh_command(server, command, retry_count + 1)
            self.logger.warning(f"Timeout connecting to {server['name']} after {self.max_retries} retries")
            return None
        except Exception as e:
            if retry_count < self.max_retries:
                self.logger.debug(f"Error on {server['name']}, retrying ({retry_count + 1}/{self.max_retries})...")
                time.sleep(2 ** retry_count)
                return self.run_ssh_command(server, command, retry_count + 1)
            self.logger.warning(f"Error running command on {server['name']}: {e}")
            return None

    def get_os_info(self, server):
        """
        Get operating system information from server.

        Args:
            server (dict): Server configuration

        Returns:
            dict: OS information including OS name, version, and kernel version
        """
        os_info = {}

        # Get OS name and version
        os_release = self.run_ssh_command(
            server,
            "cat /etc/os-release 2>/dev/null || cat /etc/lsb-release 2>/dev/null",
        )
        if os_release:
            for line in os_release.split("\n"):
                if "PRETTY_NAME" in line and "=" in line:
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        os_info["os"] = parts[1].strip('"')
                elif "VERSION_ID" in line and "=" in line:
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        os_info["version"] = parts[1].strip('"')

        # Get kernel version
        kernel = self.run_ssh_command(server, "uname -r")
        if kernel:
            os_info["kernel"] = kernel

        return os_info

    def get_hardware_info(self, server):
        """
        Get hardware information from server.

        Args:
            server (dict): Server configuration

        Returns:
            dict: Hardware details including CPU, RAM, disk usage, and uptime
        """
        hw_info = {}

        # CPU info
        cpu_model = self.run_ssh_command(
            server, "grep 'model name' /proc/cpuinfo | head -1 | cut -d':' -f2 | xargs"
        )
        cpu_cores = self.run_ssh_command(server, "nproc")
        if cpu_model:
            hw_info["cpu_model"] = cpu_model
        if cpu_cores:
            hw_info["cpu_cores"] = cpu_cores

        # RAM info (in MB for better precision, combined into single call)
        ram_info = self.run_ssh_command(server, "free -m | grep Mem | awk '{print $2, $3}'")
        if ram_info:
            try:
                parts = ram_info.split()
                if len(parts) == 2:
                    # Convert MB to GB for display
                    ram_total_gb = round(int(parts[0]) / 1024, 2)
                    ram_used_gb = round(int(parts[1]) / 1024, 2)
                    hw_info["ram_total_gb"] = ram_total_gb
                    hw_info["ram_used_gb"] = ram_used_gb
            except (ValueError, TypeError, IndexError):
                pass

        # Disk info
        disk = self.run_ssh_command(
            server, "df -h / | tail -1 | awk '{print $2, $3, $5}'"
        )
        if disk:
            parts = disk.split()
            if len(parts) >= 3:
                hw_info["disk_total"] = parts[0]
                hw_info["disk_used"] = parts[1]
                hw_info["disk_percent"] = parts[2]

        # Uptime
        uptime = self.run_ssh_command(server, "uptime -p")
        if uptime:
            hw_info["uptime"] = uptime

        return hw_info

    def get_network_info(self, server: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get network interface information from server.

        Args:
            server (dict): Server configuration

        Returns:
            dict: Network details including interfaces, IP addresses, and gateway
        """
        net_info = {}

        # Get network interfaces and IPs
        interfaces = self.run_ssh_command(
            server,
            "ip -br addr show | grep -v '^lo' | awk '{print $1, $3}'"
        )
        if interfaces:
            ifaces = []
            for line in interfaces.split("\n"):
                if line.strip():
                    parts = line.split()
                    if len(parts) >= 2:
                        ifaces.append({"interface": parts[0], "ip": parts[1]})
            net_info["interfaces"] = ifaces

        # Get default gateway
        gateway = self.run_ssh_command(server, "ip route | grep default | awk '{print $3}'")
        if gateway:
            net_info["gateway"] = gateway

        # Get hostname
        hostname = self.run_ssh_command(server, "hostname -f")
        if hostname:
            net_info["hostname"] = hostname

        return net_info

    def get_storage_info(self, server: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Get storage information for all mounted filesystems.

        Args:
            server (dict): Server configuration

        Returns:
            list: List of filesystem dictionaries with mount point, size, and usage
        """
        storage_list = []

        # Get all mounted filesystems (excluding tmpfs, devtmpfs, etc.)
        storage_raw = self.run_ssh_command(
            server,
            "df -h | grep '^/dev/' | awk '{print $1, $2, $3, $4, $5, $6}'"
        )

        if storage_raw:
            for line in storage_raw.split("\n"):
                if line.strip():
                    parts = line.split()
                    if len(parts) >= 6:
                        storage_list.append({
                            "device": parts[0],
                            "total": parts[1],
                            "used": parts[2],
                            "available": parts[3],
                            "percent": parts[4],
                            "mount": parts[5]
                        })

        return storage_list

    def get_docker_info(self, server):
        """
        Get Docker information from server.

        Args:
            server (dict): Server configuration

        Returns:
            dict or None: Docker details including version, running containers, and
                         compose file locations. Returns None if Docker is not installed.
        """
        docker_info = {}

        # Check if Docker is installed
        docker_version = self.run_ssh_command(server, "docker --version 2>/dev/null")
        if not docker_version:
            return None

        docker_info["version"] = docker_version

        # Get running containers
        containers_raw = self.run_ssh_command(
            server,
            "docker ps --format '{{.Names}}|||{{.Image}}|||{{.Status}}|||{{.Ports}}' 2>/dev/null",
        )

        containers = []
        if containers_raw:
            for line in containers_raw.split("\n"):
                if line.strip():
                    parts = line.split("|||")
                    if len(parts) >= 3:
                        containers.append(
                            {
                                "name": parts[0],
                                "image": parts[1],
                                "status": parts[2],
                                "ports": parts[3] if len(parts) > 3 else "",
                            }
                        )

        docker_info["containers"] = containers
        docker_info["container_count"] = len(containers)

        # Get docker compose files if they exist
        search_paths = " ".join(self.compose_search_paths)
        compose_files = self.run_ssh_command(
            server,
            f"find {search_paths} \\( -name 'docker-compose.yml' -o -name 'docker-compose.yaml' \\) 2>/dev/null | head -5",
        )
        if compose_files:
            docker_info["compose_files"] = compose_files.split("\n")

        return docker_info

    def get_proxmox_info(self, server):
        """
        Get Proxmox-specific information from server.

        Args:
            server (dict): Server configuration

        Returns:
            dict or None: Proxmox details including version, VMs, and LXC containers.
                         Returns None if Proxmox is not installed.
        """
        proxmox_info = {}

        # Check if Proxmox
        pve_version = self.run_ssh_command(server, "pveversion 2>/dev/null")
        if not pve_version:
            return None

        proxmox_info["version"] = pve_version

        # Get VMs
        vms = self.run_ssh_command(server, "qm list 2>/dev/null")
        if vms:
            proxmox_info["vms"] = vms

        # Get containers
        cts = self.run_ssh_command(server, "pct list 2>/dev/null")
        if cts:
            proxmox_info["containers"] = cts

        return proxmox_info

    def run_custom_commands(self, server: Dict[str, Any]) -> Dict[str, str]:
        """
        Run custom commands defined in server configuration.

        Args:
            server (dict): Server configuration potentially containing 'custom_commands'

        Returns:
            dict: Results of custom commands, keyed by command name
        """
        custom_results = {}

        if "custom_commands" in server:
            for cmd_name, cmd in server["custom_commands"].items():
                self.logger.debug(f"Running custom command '{cmd_name}' on {server['name']}")
                result = self.run_ssh_command(server, cmd)
                if result:
                    custom_results[cmd_name] = result

        return custom_results

    def scan_server(self, server):
        """
        Scan a single server and collect all information.

        Args:
            server (dict): Server configuration containing name, ip, user, type, etc.

        Returns:
            dict: Complete inventory information for the server including status,
                 OS details, hardware specs, and service-specific data
        """
        print(f"Scanning {server['name']} ({server['ip']})...")

        info = {
            "name": server["name"],
            "ip": server["ip"],
            "user": server["user"],
            "type": server["type"],
            "description": server.get("description", ""),
            "scan_time": datetime.now().isoformat(),
            "status": "online",
        }

        # Test connection
        if not self.run_ssh_command(server, "echo 'test'"):
            cross = "✗" if self.use_emojis else "[X]"
            print(f"  {cross} Cannot connect to {server['name']}")
            info["status"] = "offline"
            return info

        check = "✓" if self.use_emojis else "[OK]"
        print(f"  {check} Connected")

        # Get OS info
        info["os"] = self.get_os_info(server)

        # Get hardware info
        info["hardware"] = self.get_hardware_info(server)

        # Get network info
        network = self.get_network_info(server)
        if network:
            info["network"] = network

        # Get storage info
        storage = self.get_storage_info(server)
        if storage:
            info["storage"] = storage

        # Get Docker info (check for Docker regardless of type)
        docker = self.get_docker_info(server)
        if docker:
            info["docker"] = docker

        # Get Proxmox info (check for Proxmox regardless of type)
        proxmox = self.get_proxmox_info(server)
        if proxmox:
            info["proxmox"] = proxmox

        # Run custom commands if defined
        custom = self.run_custom_commands(server)
        if custom:
            info["custom"] = custom

        return info

    def scan_all(self, filter_servers: Optional[List[str]] = None, skip_offline: bool = False):
        """
        Scan all servers from the configuration file.

        Args:
            filter_servers (list): Optional list of server names to scan
            skip_offline (bool): Skip servers that are offline in output

        Returns:
            dict: Complete inventory data for all servers, keyed by server name
        """
        print(f"\n{'='*60}")
        print(
            f"Homelab Inventory Scanner - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        print(f"{'='*60}\n")

        # Filter servers if specified
        servers_to_scan = self.servers
        if filter_servers:
            servers_to_scan = [s for s in self.servers if s["name"] in filter_servers]
            self.logger.info(f"Filtering to {len(servers_to_scan)} servers: {filter_servers}")

        if self.parallel and len(servers_to_scan) > 1:
            # Parallel scanning
            self.logger.info(f"Scanning {len(servers_to_scan)} servers in parallel (max {self.max_workers} workers)")
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_server = {executor.submit(self.scan_server, server): server for server in servers_to_scan}

                for future in as_completed(future_to_server):
                    server = future_to_server[future]
                    try:
                        result = future.result()
                        self.inventory[server["name"]] = result
                        print()
                    except Exception as e:
                        self.logger.error(f"Error scanning {server['name']}: {e}")
        else:
            # Sequential scanning
            for server in servers_to_scan:
                self.inventory[server["name"]] = self.scan_server(server)
                print()

        # Filter offline servers if requested
        if skip_offline:
            self.inventory = {k: v for k, v in self.inventory.items() if v.get("status") == "online"}

        return self.inventory

    def save_json(self, filename="homelab_inventory.json"):
        """
        Save inventory to JSON file.

        Args:
            filename (str): Output filename for JSON data
        """
        with open(filename, "w") as f:
            json.dump(self.inventory, f, indent=2)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} JSON saved to {filename}")

    def save_markdown(self, filename="homelab_inventory.md"):
        """
        Save inventory to Markdown file with formatted tables and sections.

        Args:
            filename (str): Output filename for Markdown documentation
        """
        md = f"# Homelab Server Inventory\n\n"
        md += f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        md += "---\n\n"

        for name, info in self.inventory.items():
            md += f"## Server: {name}\n\n"

            # Status
            if self.use_emojis:
                status_icon = "🟢" if info["status"] == "online" else "🔴"
            else:
                status_icon = "[ONLINE]" if info["status"] == "online" else "[OFFLINE]"
            md += f"**Status:** {status_icon} {info['status'].upper()}\n\n"

            if info["status"] == "offline":
                md += "---\n\n"
                continue

            # Basic Info
            md += "### Basic Info\n"
            md += f"- **Hostname:** {name}\n"
            md += f"- **IP Address:** {info['ip']}\n"
            md += f"- **Type:** {info['type'].title()}\n"
            if info.get("description"):
                md += f"- **Description:** {info['description']}\n"

            # Hardware
            if "hardware" in info:
                hw = info["hardware"]
                md += f"\n### Hardware\n"
                if hw.get("cpu_model"):
                    md += f"- **CPU:** {hw['cpu_model']} ({hw.get('cpu_cores', '?')} cores)\n"
                if hw.get("ram_total_gb"):
                    md += f"- **RAM:** {hw['ram_used_gb']}GB / {hw['ram_total_gb']}GB used\n"
                if hw.get("disk_total"):
                    md += f"- **Disk:** {hw['disk_used']} / {hw['disk_total']} ({hw.get('disk_percent', '?')} used)\n"
                if hw.get("uptime"):
                    md += f"- **Uptime:** {hw['uptime']}\n"

            # OS Info
            if "os" in info:
                os = info["os"]
                md += f"\n### Operating System\n"
                if os.get("os"):
                    md += f"- **OS:** {os['os']}\n"
                if os.get("kernel"):
                    md += f"- **Kernel:** {os['kernel']}\n"

            # Docker Info
            if "docker" in info:
                docker = info["docker"]
                md += f"\n### Docker\n"
                md += f"- **Version:** {docker.get('version', 'Unknown')}\n"
                md += f"- **Running Containers:** {docker.get('container_count', 0)}\n"

                if docker.get("compose_files"):
                    md += f"- **Compose Files Found:**\n"
                    for cf in docker["compose_files"]:
                        md += f"  - `{cf}`\n"

                if docker.get("containers"):
                    md += f"\n#### Running Containers\n\n"
                    md += "| Name | Image | Status | Ports |\n"
                    md += "|------|-------|--------|-------|\n"
                    for c in docker["containers"]:
                        md += f"| {c['name']} | {c['image']} | {c['status']} | {c['ports']} |\n"

            # Proxmox Info
            if "proxmox" in info:
                pve = info["proxmox"]
                md += f"\n### Proxmox\n"
                md += f"- **Version:** {pve.get('version', 'Unknown')}\n"
                if pve.get("vms"):
                    md += f"\n**Virtual Machines:**\n```\n{pve['vms']}\n```\n"
                if pve.get("containers"):
                    md += f"\n**LXC Containers:**\n```\n{pve['containers']}\n```\n"

            md += "\n---\n\n"

        # Summary Table
        md += "## Summary\n\n"
        md += "| Server | Status | OS | Containers | Uptime |\n"
        md += "|--------|--------|----|-----------:|--------|\n"

        for name, info in self.inventory.items():
            if self.use_emojis:
                status = "🟢" if info["status"] == "online" else "🔴"
            else:
                status = "[ONLINE]" if info["status"] == "online" else "[OFFLINE]"
            os_name = info.get("os", {}).get("os", "Unknown")[:30]
            container_count = info.get("docker", {}).get("container_count", 0)
            uptime = info.get("hardware", {}).get("uptime", "N/A")
            md += f"| {name} | {status} | {os_name} | {container_count} | {uptime} |\n"

        with open(filename, "w") as f:
            f.write(md)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} Markdown saved to {filename}")

    def save_csv(self, filename="homelab_inventory.csv"):
        """
        Save inventory summary to CSV file.

        Args:
            filename (str): Output filename for CSV data
        """
        with open(filename, "w", newline='') as f:
            fieldnames = ["name", "ip", "status", "os", "kernel", "cpu_cores", "ram_gb", "disk_used", "uptime", "docker_containers"]
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            writer.writeheader()
            for name, info in self.inventory.items():
                writer.writerow({
                    "name": name,
                    "ip": info.get("ip", ""),
                    "status": info.get("status", ""),
                    "os": info.get("os", {}).get("os", ""),
                    "kernel": info.get("os", {}).get("kernel", ""),
                    "cpu_cores": info.get("hardware", {}).get("cpu_cores", ""),
                    "ram_gb": f"{info.get('hardware', {}).get('ram_used_gb', 0)}/{info.get('hardware', {}).get('ram_total_gb', 0)}",
                    "disk_used": info.get("hardware", {}).get("disk_percent", ""),
                    "uptime": info.get("hardware", {}).get("uptime", ""),
                    "docker_containers": info.get("docker", {}).get("container_count", 0)
                })

        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} CSV saved to {filename}")

    def save_html(self, filename="homelab_inventory.html"):
        """
        Save inventory to HTML file with styled tables and charts.

        Args:
            filename (str): Output filename for HTML documentation
        """
        html = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Homelab Server Inventory</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        h2 {
            color: #34495e;
            margin-top: 30px;
            border-left: 4px solid #3498db;
            padding-left: 10px;
        }
        h3 {
            color: #7f8c8d;
            font-size: 1.1em;
        }
        .timestamp {
            color: #7f8c8d;
            font-size: 0.9em;
            margin-bottom: 20px;
        }
        .server-card {
            background: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 6px;
            padding: 20px;
            margin: 20px 0;
        }
        .status-online {
            color: #27ae60;
            font-weight: bold;
        }
        .status-offline {
            color: #e74c3c;
            font-weight: bold;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        th {
            background: #3498db;
            color: white;
            font-weight: 600;
        }
        tr:hover {
            background: #f5f5f5;
        }
        .info-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
            margin: 15px 0;
        }
        .info-item {
            background: white;
            padding: 10px;
            border-left: 3px solid #3498db;
        }
        .info-label {
            font-weight: 600;
            color: #7f8c8d;
            font-size: 0.85em;
            text-transform: uppercase;
        }
        .info-value {
            font-size: 1.1em;
            color: #2c3e50;
            margin-top: 5px;
        }
        code {
            background: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Courier New', monospace;
        }
        .summary-table {
            background: white;
            margin: 20px 0;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🖥️ Homelab Server Inventory</h1>
        <p class="timestamp">Last Updated: """ + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + """</p>
"""

        # Server details
        for name, info in self.inventory.items():
            status_class = "status-online" if info.get("status") == "online" else "status-offline"
            status_icon = "🟢" if info.get("status") == "online" else "🔴"

            html += f"""
        <div class="server-card">
            <h2>{status_icon} {name}</h2>
            <p class="{status_class}">Status: {info.get('status', 'unknown').upper()}</p>
"""

            if info.get("status") == "online":
                html += """
            <div class="info-grid">
"""
                # Basic info
                html += f"""
                <div class="info-item">
                    <div class="info-label">IP Address</div>
                    <div class="info-value">{info.get('ip', 'N/A')}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Type</div>
                    <div class="info-value">{info.get('type', 'N/A').title()}</div>
                </div>
"""
                # Hardware info
                hw = info.get("hardware", {})
                if hw:
                    html += f"""
                <div class="info-item">
                    <div class="info-label">CPU</div>
                    <div class="info-value">{hw.get('cpu_cores', '?')} cores</div>
                </div>
                <div class="info-item">
                    <div class="info-label">RAM</div>
                    <div class="info-value">{hw.get('ram_used_gb', '?')} / {hw.get('ram_total_gb', '?')} GB</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Disk Usage</div>
                    <div class="info-value">{hw.get('disk_percent', 'N/A')}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Uptime</div>
                    <div class="info-value">{hw.get('uptime', 'N/A')}</div>
                </div>
"""

                # OS info
                os_info = info.get("os", {})
                if os_info:
                    html += f"""
                <div class="info-item">
                    <div class="info-label">Operating System</div>
                    <div class="info-value">{os_info.get('os', 'Unknown')}</div>
                </div>
"""

                html += """
            </div>
"""

                # Docker containers table
                docker = info.get("docker", {})
                if docker and docker.get("containers"):
                    html += f"""
            <h3>🐳 Docker Containers ({docker.get('container_count', 0)})</h3>
            <table>
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Image</th>
                        <th>Status</th>
                        <th>Ports</th>
                    </tr>
                </thead>
                <tbody>
"""
                    for c in docker["containers"][:10]:  # Limit to 10 for display
                        html += f"""
                    <tr>
                        <td><code>{c.get('name', '')}</code></td>
                        <td>{c.get('image', '')}</td>
                        <td>{c.get('status', '')}</td>
                        <td><code>{c.get('ports', '')}</code></td>
                    </tr>
"""
                    html += """
                </tbody>
            </table>
"""

                # Storage table
                storage = info.get("storage", [])
                if storage:
                    html += """
            <h3>💾 Storage</h3>
            <table>
                <thead>
                    <tr>
                        <th>Device</th>
                        <th>Mount</th>
                        <th>Total</th>
                        <th>Used</th>
                        <th>Available</th>
                        <th>Usage</th>
                    </tr>
                </thead>
                <tbody>
"""
                    for s in storage:
                        html += f"""
                    <tr>
                        <td><code>{s.get('device', '')}</code></td>
                        <td><code>{s.get('mount', '')}</code></td>
                        <td>{s.get('total', '')}</td>
                        <td>{s.get('used', '')}</td>
                        <td>{s.get('available', '')}</td>
                        <td>{s.get('percent', '')}</td>
                    </tr>
"""
                    html += """
                </tbody>
            </table>
"""

            html += """
        </div>
"""

        # Summary table
        html += """
        <h2>📊 Summary</h2>
        <table class="summary-table">
            <thead>
                <tr>
                    <th>Server</th>
                    <th>Status</th>
                    <th>OS</th>
                    <th>Containers</th>
                    <th>RAM Usage</th>
                    <th>Disk Usage</th>
                </tr>
            </thead>
            <tbody>
"""

        for name, info in self.inventory.items():
            status_icon = "🟢" if info.get("status") == "online" else "🔴"
            status_class = "status-online" if info.get("status") == "online" else "status-offline"
            html += f"""
                <tr>
                    <td><strong>{name}</strong></td>
                    <td class="{status_class}">{status_icon} {info.get('status', 'unknown').upper()}</td>
                    <td>{info.get('os', {}).get('os', 'Unknown')[:40]}</td>
                    <td>{info.get('docker', {}).get('container_count', 0)}</td>
                    <td>{info.get('hardware', {}).get('ram_used_gb', '?')}/{info.get('hardware', {}).get('ram_total_gb', '?')} GB</td>
                    <td>{info.get('hardware', {}).get('disk_percent', 'N/A')}</td>
                </tr>
"""

        html += """
            </tbody>
        </table>
    </div>
</body>
</html>
"""

        with open(filename, "w", encoding="utf-8") as f:
            f.write(html)

        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} HTML saved to {filename}")

    def compare_with_previous(self, previous_file: str) -> Dict[str, Any]:
        """
        Compare current inventory with a previous scan.

        Args:
            previous_file (str): Path to previous inventory JSON file

        Returns:
            dict: Dictionary containing changes detected
        """
        try:
            with open(previous_file, "r") as f:
                previous = json.load(f)

            changes = {
                "new_servers": [],
                "removed_servers": [],
                "status_changes": [],
                "container_changes": [],
                "uptime_changes": []
            }

            current_names = set(self.inventory.keys())
            previous_names = set(previous.keys())

            # New and removed servers
            changes["new_servers"] = list(current_names - previous_names)
            changes["removed_servers"] = list(previous_names - current_names)

            # Check for changes in existing servers
            for name in current_names & previous_names:
                curr = self.inventory[name]
                prev = previous[name]

                # Status changes
                if curr.get("status") != prev.get("status"):
                    changes["status_changes"].append({
                        "server": name,
                        "old": prev.get("status"),
                        "new": curr.get("status")
                    })

                # Container count changes
                curr_containers = curr.get("docker", {}).get("container_count", 0)
                prev_containers = prev.get("docker", {}).get("container_count", 0)
                if curr_containers != prev_containers:
                    changes["container_changes"].append({
                        "server": name,
                        "old": prev_containers,
                        "new": curr_containers,
                        "change": curr_containers - prev_containers
                    })

                # Uptime changes (likely rebooted if uptime is less)
                curr_uptime = curr.get("hardware", {}).get("uptime", "")
                prev_uptime = prev.get("hardware", {}).get("uptime", "")
                if curr_uptime and prev_uptime and "day" in prev_uptime and "hour" in curr_uptime:
                    changes["uptime_changes"].append({
                        "server": name,
                        "note": "Possible reboot detected"
                    })

            return changes

        except FileNotFoundError:
            self.logger.warning(f"Previous file {previous_file} not found")
            return {}
        except Exception as e:
            self.logger.error(f"Error comparing with previous scan: {e}")
            return {}


def main():
    """
    Main entry point for the Homelab Inventory Scanner CLI.

    Parses command-line arguments and executes the scanning process with the
    specified configuration options.
    """
    parser = argparse.ArgumentParser(
        description="Homelab Inventory Scanner - Automatically collect server information via SSH",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-c", "--config",
        default="servers.yaml",
        help="Path to server configuration YAML file (default: servers.yaml)"
    )

    parser.add_argument(
        "-o", "--output",
        default="homelab_inventory",
        help="Base name for output files (default: homelab_inventory)"
    )

    parser.add_argument(
        "--no-emojis",
        action="store_true",
        help="Disable emoji output for terminals that don't support them"
    )

    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Only generate JSON output (skip markdown)"
    )

    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="Only generate Markdown output (skip JSON)"
    )

    parser.add_argument(
        "--compose-paths",
        nargs="+",
        default=["/opt", "/home"],
        help="Paths to search for docker-compose files (default: /opt /home)"
    )

    parser.add_argument(
        "--test-connection",
        action="store_true",
        help="Only test SSH connectivity without full scanning"
    )

    parser.add_argument(
        "--ssh-key",
        help="Path to SSH private key file"
    )

    parser.add_argument(
        "--parallel",
        action="store_true",
        default=True,
        help="Enable parallel scanning (default: True)"
    )

    parser.add_argument(
        "--sequential",
        action="store_true",
        help="Disable parallel scanning, scan servers one at a time"
    )

    parser.add_argument(
        "--max-workers",
        type=int,
        default=5,
        help="Maximum number of parallel workers (default: 5)"
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Number of retry attempts for failed SSH commands (default: 2)"
    )

    parser.add_argument(
        "--filter",
        nargs="+",
        help="Only scan specific servers by name"
    )

    parser.add_argument(
        "--skip-offline",
        action="store_true",
        help="Skip offline servers in output files"
    )

    parser.add_argument(
        "--csv",
        action="store_true",
        help="Also generate CSV output"
    )

    parser.add_argument(
        "--html",
        action="store_true",
        help="Also generate HTML output"
    )

    parser.add_argument(
        "--diff",
        help="Compare with previous scan (provide path to previous JSON file)"
    )

    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Set logging level (default: INFO)"
    )

    parser.add_argument(
        "--log-file",
        help="Write logs to file instead of console"
    )

    args = parser.parse_args()

    # Configure logging
    log_config = {
        "level": getattr(logging, args.log_level),
        "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        "datefmt": "%Y-%m-%d %H:%M:%S"
    }

    if args.log_file:
        log_config["filename"] = args.log_file
        log_config["filemode"] = "a"

    logging.basicConfig(**log_config)

    # Create scanner instance
    scanner = HomelabScanner(
        config_file=args.config,
        use_emojis=not args.no_emojis,
        compose_search_paths=args.compose_paths,
        ssh_key_path=args.ssh_key,
        max_retries=args.retries,
        parallel=not args.sequential,
        max_workers=args.max_workers
    )

    # Test connection mode
    if args.test_connection:
        print(f"\n{'='*60}")
        print("Testing SSH Connections...")
        print(f"{'='*60}\n")
        for server in scanner.servers:
            test_result = scanner.run_ssh_command(server, "echo 'test'")
            check = "✓" if scanner.use_emojis else "[OK]"
            cross = "✗" if scanner.use_emojis else "[X]"
            status = f"{check} Connected" if test_result else f"{cross} Failed"
            print(f"{server['name']:20} {server['ip']:15} {status}")
        print()
        return

    # Full scan
    scanner.scan_all(filter_servers=args.filter, skip_offline=args.skip_offline)

    # Save outputs based on flags
    if not args.markdown_only and not args.csv and not args.html:
        scanner.save_json(f"{args.output}.json")

    if not args.json_only:
        scanner.save_markdown(f"{args.output}.md")

    if args.csv:
        scanner.save_csv(f"{args.output}.csv")

    if args.html:
        scanner.save_html(f"{args.output}.html")

    # Compare with previous scan if requested
    if args.diff:
        changes = scanner.compare_with_previous(args.diff)
        if changes:
            print(f"\n{'='*60}")
            print("CHANGES DETECTED:")
            print(f"{'='*60}\n")

            if changes.get("new_servers"):
                print(f"✨ New servers: {', '.join(changes['new_servers'])}")

            if changes.get("removed_servers"):
                print(f"❌ Removed servers: {', '.join(changes['removed_servers'])}")

            if changes.get("status_changes"):
                print("\n📊 Status changes:")
                for change in changes["status_changes"]:
                    print(f"  {change['server']}: {change['old']} → {change['new']}")

            if changes.get("container_changes"):
                print("\n🐳 Container changes:")
                for change in changes["container_changes"]:
                    sign = "+" if change["change"] > 0 else ""
                    print(f"  {change['server']}: {change['old']} → {change['new']} ({sign}{change['change']})")

            if changes.get("uptime_changes"):
                print("\n🔄 Possible reboots:")
                for change in changes["uptime_changes"]:
                    print(f"  {change['server']}: {change['note']}")

            print()

    print(f"\n{'='*60}")
    print("Scan complete!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
