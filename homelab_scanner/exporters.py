"""
Export inventory data to various formats.
"""

import json
import csv
from datetime import datetime
from typing import Dict, Any


class JSONExporter:
    """Export inventory to JSON format."""

    @staticmethod
    def export(inventory: Dict[str, Any], filename: str) -> None:
        """
        Save inventory to JSON file.

        Args:
            inventory: Inventory data dictionary
            filename: Output filename for JSON data
        """
        with open(filename, "w") as f:
            json.dump(inventory, f, indent=2)


class CSVExporter:
    """Export inventory summary to CSV format."""

    @staticmethod
    def export(inventory: Dict[str, Any], filename: str) -> None:
        """
        Save inventory summary to CSV file.

        Args:
            inventory: Inventory data dictionary
            filename: Output filename for CSV data
        """
        with open(filename, "w", newline='') as f:
            fieldnames = ["name", "ip", "status", "os", "kernel", "cpu_cores",
                         "ram_gb", "disk_used", "uptime", "docker_containers"]
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            writer.writeheader()
            for name, info in inventory.items():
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


class MarkdownExporter:
    """Export inventory to Markdown format."""

    @staticmethod
    def export(inventory: Dict[str, Any], filename: str, use_emojis: bool = True) -> None:
        """
        Save inventory to Markdown file with formatted tables and sections.

        Args:
            inventory: Inventory data dictionary
            filename: Output filename for Markdown documentation
            use_emojis: Whether to use emoji in output
        """
        md = f"# Homelab Server Inventory\n\n"
        md += f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        md += "---\n\n"

        for name, info in inventory.items():
            md += f"## Server: {name}\n\n"

            # Status
            if use_emojis:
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

        for name, info in inventory.items():
            if use_emojis:
                status = "🟢" if info["status"] == "online" else "🔴"
            else:
                status = "[ONLINE]" if info["status"] == "online" else "[OFFLINE]"
            os_name = info.get("os", {}).get("os", "Unknown")[:30]
            container_count = info.get("docker", {}).get("container_count", 0)
            uptime = info.get("hardware", {}).get("uptime", "N/A")
            md += f"| {name} | {status} | {os_name} | {container_count} | {uptime} |\n"

        with open(filename, "w") as f:
            f.write(md)


class HTMLExporter:
    """Export inventory to HTML format with styling."""

    @staticmethod
    def export(inventory: Dict[str, Any], filename: str) -> None:
        """
        Save inventory to HTML file with styled tables and charts.

        Args:
            inventory: Inventory data dictionary
            filename: Output filename for HTML documentation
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
        for name, info in inventory.items():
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
                # Basic info and hardware info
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

        for name, info in inventory.items():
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
