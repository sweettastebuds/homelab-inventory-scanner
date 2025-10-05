"""
Utility functions for SSH communication and helpers.
"""

import subprocess
import time
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class SSHRunner:
    """Handle SSH command execution with retry logic."""

    def __init__(self, ssh_key_path: Optional[str] = None, max_retries: int = 2):
        """
        Initialize SSH runner.

        Args:
            ssh_key_path: Path to SSH private key file
            max_retries: Maximum number of retry attempts for SSH commands
        """
        self.ssh_key_path = ssh_key_path
        self.max_retries = max_retries

    def run_command(self, server: Dict[str, Any], command: str, retry_count: int = 0) -> Optional[str]:
        """
        Execute SSH command on remote server with retry logic.

        Args:
            server: Server configuration containing 'user', 'ip', and 'name'
            command: Shell command to execute on remote server
            retry_count: Current retry attempt number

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
                logger.debug(f"Timeout on {server['name']}, retrying ({retry_count + 1}/{self.max_retries})...")
                time.sleep(2 ** retry_count)  # Exponential backoff
                return self.run_command(server, command, retry_count + 1)
            logger.warning(f"Timeout connecting to {server['name']} after {self.max_retries} retries")
            return None
        except Exception as e:
            if retry_count < self.max_retries:
                logger.debug(f"Error on {server['name']}, retrying ({retry_count + 1}/{self.max_retries})...")
                time.sleep(2 ** retry_count)
                return self.run_command(server, command, retry_count + 1)
            logger.warning(f"Error running command on {server['name']}: {e}")
            return None


def compare_inventories(current: Dict[str, Any], previous: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare current inventory with a previous scan.

    Args:
        current: Current inventory data
        previous: Previous inventory data

    Returns:
        dict: Dictionary containing changes detected
    """
    changes = {
        "new_servers": [],
        "removed_servers": [],
        "status_changes": [],
        "container_changes": [],
        "uptime_changes": []
    }

    current_names = set(current.keys())
    previous_names = set(previous.keys())

    # New and removed servers
    changes["new_servers"] = list(current_names - previous_names)
    changes["removed_servers"] = list(previous_names - current_names)

    # Check for changes in existing servers
    for name in current_names & previous_names:
        curr = current[name]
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
