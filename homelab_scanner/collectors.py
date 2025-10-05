"""
Information collectors for various server components.
"""

from typing import Dict, List, Any, Optional


class OSCollector:
    """Collect operating system information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get operating system information from server.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration

        Returns:
            dict: OS information including OS name, version, and kernel version
        """
        os_info = {}

        # Get OS name and version
        os_release = ssh_runner(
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
        kernel = ssh_runner(server, "uname -r")
        if kernel:
            os_info["kernel"] = kernel

        return os_info


class HardwareCollector:
    """Collect hardware information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get hardware information from server.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration

        Returns:
            dict: Hardware details including CPU, RAM, disk usage, and uptime
        """
        hw_info = {}

        # CPU info
        cpu_model = ssh_runner(
            server, "grep 'model name' /proc/cpuinfo | head -1 | cut -d':' -f2 | xargs"
        )
        cpu_cores = ssh_runner(server, "nproc")
        if cpu_model:
            hw_info["cpu_model"] = cpu_model
        if cpu_cores:
            hw_info["cpu_cores"] = cpu_cores

        # RAM info (in MB for better precision, combined into single call)
        ram_info = ssh_runner(server, "free -m | grep Mem | awk '{print $2, $3}'")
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
        disk = ssh_runner(
            server, "df -h / | tail -1 | awk '{print $2, $3, $5}'"
        )
        if disk:
            parts = disk.split()
            if len(parts) >= 3:
                hw_info["disk_total"] = parts[0]
                hw_info["disk_used"] = parts[1]
                hw_info["disk_percent"] = parts[2]

        # Uptime
        uptime = ssh_runner(server, "uptime -p")
        if uptime:
            hw_info["uptime"] = uptime

        return hw_info


class NetworkCollector:
    """Collect network information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get network interface information from server.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration

        Returns:
            dict: Network details including interfaces, IP addresses, and gateway
        """
        net_info = {}

        # Get network interfaces and IPs
        interfaces = ssh_runner(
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
        gateway = ssh_runner(server, "ip route | grep default | awk '{print $3}'")
        if gateway:
            net_info["gateway"] = gateway

        # Get hostname
        hostname = ssh_runner(server, "hostname -f")
        if hostname:
            net_info["hostname"] = hostname

        return net_info


class StorageCollector:
    """Collect storage information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Get storage information for all mounted filesystems.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration

        Returns:
            list: List of filesystem dictionaries with mount point, size, and usage
        """
        storage_list = []

        # Get all mounted filesystems (excluding tmpfs, devtmpfs, etc.)
        storage_raw = ssh_runner(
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


class DockerCollector:
    """Collect Docker information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any], compose_search_paths: List[str]) -> Optional[Dict[str, Any]]:
        """
        Get Docker information from server.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration
            compose_search_paths: Paths to search for docker-compose files

        Returns:
            dict or None: Docker details including version, running containers, and
                         compose file locations. Returns None if Docker is not installed.
        """
        docker_info = {}

        # Check if Docker is installed
        docker_version = ssh_runner(server, "docker --version 2>/dev/null")
        if not docker_version:
            return None

        docker_info["version"] = docker_version

        # Get running containers
        containers_raw = ssh_runner(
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
        search_paths = " ".join(compose_search_paths)
        compose_files = ssh_runner(
            server,
            f"find {search_paths} \\( -name 'docker-compose.yml' -o -name 'docker-compose.yaml' \\) 2>/dev/null | head -5",
        )
        if compose_files:
            docker_info["compose_files"] = compose_files.split("\n")

        return docker_info


class ProxmoxCollector:
    """Collect Proxmox information."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Get Proxmox-specific information from server.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration

        Returns:
            dict or None: Proxmox details including version, VMs, and LXC containers.
                         Returns None if Proxmox is not installed.
        """
        proxmox_info = {}

        # Check if Proxmox
        pve_version = ssh_runner(server, "pveversion 2>/dev/null")
        if not pve_version:
            return None

        proxmox_info["version"] = pve_version

        # Get VMs
        vms = ssh_runner(server, "qm list 2>/dev/null")
        if vms:
            proxmox_info["vms"] = vms

        # Get containers
        cts = ssh_runner(server, "pct list 2>/dev/null")
        if cts:
            proxmox_info["containers"] = cts

        return proxmox_info


class CustomCommandCollector:
    """Run custom commands defined in configuration."""

    @staticmethod
    def collect(ssh_runner, server: Dict[str, Any]) -> Dict[str, str]:
        """
        Run custom commands defined in server configuration.

        Args:
            ssh_runner: SSH command runner function
            server: Server configuration potentially containing 'custom_commands'

        Returns:
            dict: Results of custom commands, keyed by command name
        """
        custom_results = {}

        if "custom_commands" in server:
            for cmd_name, cmd in server["custom_commands"].items():
                result = ssh_runner(server, cmd)
                if result:
                    custom_results[cmd_name] = result

        return custom_results
