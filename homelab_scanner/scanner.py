"""
Main scanner class for orchestrating server inventory collection.
"""

import yaml
import logging
import json
import sys
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Any, Optional

from .collectors import (
    OSCollector,
    HardwareCollector,
    NetworkCollector,
    StorageCollector,
    DockerCollector,
    ProxmoxCollector,
    CustomCommandCollector
)
from .exporters import JSONExporter, CSVExporter, MarkdownExporter, HTMLExporter
from .utils import SSHRunner, compare_inventories

logger = logging.getLogger(__name__)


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
        self.parallel = parallel
        self.max_workers = max_workers
        self.servers = self.load_config()
        self.inventory = {}
        self.logger = logging.getLogger(__name__)

        # Initialize SSH runner
        self.ssh_runner = SSHRunner(ssh_key_path=ssh_key_path, max_retries=max_retries)

    def load_config(self) -> List[Dict[str, Any]]:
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

    def create_sample_config(self) -> None:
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

    def scan_server(self, server: Dict[str, Any]) -> Dict[str, Any]:
        """
        Scan a single server and collect all information.

        Args:
            server: Server configuration containing name, ip, user, type, etc.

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
        if not self.ssh_runner.run_command(server, "echo 'test'"):
            cross = "✗" if self.use_emojis else "[X]"
            print(f"  {cross} Cannot connect to {server['name']}")
            info["status"] = "offline"
            return info

        check = "✓" if self.use_emojis else "[OK]"
        print(f"  {check} Connected")

        # Get OS info
        info["os"] = OSCollector.collect(self.ssh_runner.run_command, server)

        # Get hardware info
        info["hardware"] = HardwareCollector.collect(self.ssh_runner.run_command, server)

        # Get network info
        network = NetworkCollector.collect(self.ssh_runner.run_command, server)
        if network:
            info["network"] = network

        # Get storage info
        storage = StorageCollector.collect(self.ssh_runner.run_command, server)
        if storage:
            info["storage"] = storage

        # Get Docker info (check for Docker regardless of type)
        docker = DockerCollector.collect(
            self.ssh_runner.run_command,
            server,
            self.compose_search_paths
        )
        if docker:
            info["docker"] = docker

        # Get Proxmox info (check for Proxmox regardless of type)
        proxmox = ProxmoxCollector.collect(self.ssh_runner.run_command, server)
        if proxmox:
            info["proxmox"] = proxmox

        # Run custom commands if defined
        custom = CustomCommandCollector.collect(self.ssh_runner.run_command, server)
        if custom:
            info["custom"] = custom

        return info

    def scan_all(self, filter_servers: Optional[List[str]] = None, skip_offline: bool = False) -> Dict[str, Any]:
        """
        Scan all servers from the configuration file.

        Args:
            filter_servers: Optional list of server names to scan
            skip_offline: Skip servers that are offline in output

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

    def save_json(self, filename: str = "homelab_inventory.json") -> None:
        """Save inventory to JSON file."""
        JSONExporter.export(self.inventory, filename)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} JSON saved to {filename}")

    def save_csv(self, filename: str = "homelab_inventory.csv") -> None:
        """Save inventory to CSV file."""
        CSVExporter.export(self.inventory, filename)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} CSV saved to {filename}")

    def save_markdown(self, filename: str = "homelab_inventory.md") -> None:
        """Save inventory to Markdown file."""
        MarkdownExporter.export(self.inventory, filename, self.use_emojis)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} Markdown saved to {filename}")

    def save_html(self, filename: str = "homelab_inventory.html") -> None:
        """Save inventory to HTML file."""
        HTMLExporter.export(self.inventory, filename)
        check = "✓" if self.use_emojis else "[OK]"
        print(f"{check} HTML saved to {filename}")

    def compare_with_previous(self, previous_file: str) -> Dict[str, Any]:
        """
        Compare current inventory with a previous scan.

        Args:
            previous_file: Path to previous inventory JSON file

        Returns:
            dict: Dictionary containing changes detected
        """
        try:
            with open(previous_file, "r") as f:
                previous = json.load(f)
            return compare_inventories(self.inventory, previous)
        except FileNotFoundError:
            self.logger.warning(f"Previous file {previous_file} not found")
            return {}
        except Exception as e:
            self.logger.error(f"Error comparing with previous scan: {e}")
            return {}
