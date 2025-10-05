# Homelab Inventory Scanner

A powerful, feature-rich Python tool for automatically scanning and documenting your homelab infrastructure via SSH. Collect detailed information about servers, Docker containers, Proxmox VMs, hardware specs, and more.

## Features

- 🚀 **Parallel Scanning** - Scan multiple servers simultaneously for fast results
- 🔄 **Automatic Retry** - Built-in retry logic with exponential backoff for reliable SSH connections
- 📊 **Multiple Output Formats** - JSON, Markdown, CSV, and HTML reports
- 🐳 **Docker Support** - Detect containers, images, and docker-compose files
- 🖥️ **Proxmox Support** - List VMs and LXC containers
- 💾 **Detailed Hardware Info** - CPU, RAM, disk usage, uptime, network interfaces
- 🔍 **Change Detection** - Compare scans to detect new servers, container changes, reboots
- 🎨 **Beautiful HTML Reports** - Styled dashboards with tables and cards
- 🔐 **Secure** - SSH key authentication, no credentials stored
- ⚡ **Custom Commands** - Run custom commands on servers via config
- 📝 **Comprehensive Logging** - Configurable log levels and file output

## Quick Start

### Prerequisites

- Python 3.7+
- SSH access to target servers (key-based authentication recommended)
- PyYAML library

### Installation

```bash
# Clone the repository
git clone <your-repo-url>
cd homelab-inventory-scanner

# Install dependencies
pip install -r requirements.txt

# Run the scanner (creates sample config on first run)
python homelab-inventory-scanner.py
```

### First Run

On first run, a sample `servers.yaml` will be created. Edit it with your server details:

```yaml
servers:
  - name: server1
    ip: 192.168.1.10
    user: admin
    type: docker
    description: Docker host
    custom_commands:  # Optional
      disk_usage: "du -sh /var/lib/docker"

  - name: server2
    ip: 192.168.1.11
    user: root
    type: proxmox
    description: Proxmox host
```

**⚠️ Important:** Never commit `servers.yaml` to version control - it contains sensitive information.

### Basic Usage

```bash
# Simple scan (generates JSON and Markdown)
python homelab-inventory-scanner.py

# Generate HTML dashboard
python homelab-inventory-scanner.py --html

# Scan specific servers only
python homelab-inventory-scanner.py --filter server1 server2

# Test SSH connectivity
python homelab-inventory-scanner.py --test-connection
```

See [USAGE_EXAMPLES.md](USAGE_EXAMPLES.md) for comprehensive examples.

## Code Structure

The project is organized as a Python package for maintainability and extensibility:

```
homelab-inventory-scanner/
├── homelab_scanner/          # Main package
│   ├── __init__.py          # Package initialization
│   ├── scanner.py           # Main Scanner class
│   ├── collectors.py        # Information collectors (OS, Hardware, Docker, Proxmox, etc.)
│   ├── exporters.py         # Output formatters (JSON, CSV, Markdown, HTML)
│   └── utils.py             # SSH runner and utility functions
├── homelab-inventory-scanner.py  # CLI entry point
├── requirements.txt         # Python dependencies
├── servers.yaml             # Server configuration (not in repo)
├── LICENSE.md              # GPL-3.0 License
└── README.md               # This file
```

### Module Overview

- **scanner.py** - Orchestrates the scanning process, manages configuration
- **collectors.py** - Modular collectors for different system components:
  - `OSCollector` - Operating system information
  - `HardwareCollector` - CPU, RAM, disk, uptime
  - `NetworkCollector` - Network interfaces and routing
  - `StorageCollector` - All mounted filesystems
  - `DockerCollector` - Docker containers and compose files
  - `ProxmoxCollector` - VMs and LXC containers
  - `CustomCommandCollector` - User-defined commands
- **exporters.py** - Clean separation of output formats:
  - `JSONExporter` - Structured data export
  - `CSVExporter` - Spreadsheet-friendly format
  - `MarkdownExporter` - Human-readable documentation
  - `HTMLExporter` - Styled web dashboard
- **utils.py** - SSH communication with retry logic and comparison utilities

This modular design makes it easy to:
- Add new collectors for different platforms (ESXi, TrueNAS, etc.)
- Add new export formats (PDF, Excel, etc.)
- Extend functionality without modifying core logic
- Write unit tests for individual components

## Configuration

### Server Configuration Options

| Field | Required | Description |
|-------|----------|-------------|
| `name` | Yes | Unique server identifier |
| `ip` | Yes | IP address or hostname |
| `user` | Yes | SSH username |
| `type` | Yes | Server type (docker, proxmox, or generic) |
| `description` | No | Human-readable description |
| `custom_commands` | No | Dictionary of custom commands to run |

### Custom Commands Example

```yaml
servers:
  - name: monitoring
    ip: 192.168.1.50
    user: admin
    type: docker
    custom_commands:
      check_updates: "apt list --upgradable 2>/dev/null | grep -v Listing"
      memory_details: "free -h"
      top_processes: "ps aux --sort=-%mem | head -10"
```

## Command-Line Options

### Essential Options

- `-c, --config PATH` - Path to configuration file (default: servers.yaml)
- `-o, --output NAME` - Base name for output files (default: homelab_inventory)
- `--test-connection` - Test SSH connectivity without scanning

### Output Format Options

- `--json-only` - Generate only JSON output
- `--markdown-only` - Generate only Markdown output
- `--csv` - Also generate CSV output
- `--html` - Also generate HTML dashboard

### Performance Options

- `--parallel` - Enable parallel scanning (default: enabled)
- `--sequential` - Disable parallel scanning
- `--max-workers N` - Maximum parallel workers (default: 5)
- `--retries N` - Number of retry attempts (default: 2)

### Filtering Options

- `--filter SERVER [SERVER ...]` - Only scan specific servers
- `--skip-offline` - Exclude offline servers from output

### Advanced Options

- `--ssh-key PATH` - Path to SSH private key
- `--compose-paths PATH [PATH ...]` - Paths to search for docker-compose files
- `--diff PATH` - Compare with previous scan
- `--log-level LEVEL` - Set log level (DEBUG, INFO, WARNING, ERROR)
- `--log-file PATH` - Write logs to file
- `--no-emojis` - Disable emoji output

### Complete Example

```bash
python homelab-inventory-scanner.py \
  -c production.yaml \
  -o weekly-scan \
  --html \
  --csv \
  --filter server1 server2 server3 \
  --ssh-key ~/.ssh/homelab_key \
  --log-level INFO \
  --diff last-week.json
```

## Output Files

### JSON Output
Contains complete structured data - ideal for programmatic access and archival.

### Markdown Output
Human-readable report with tables and sections - great for documentation.

### CSV Output
Summary data in spreadsheet format - perfect for analysis and graphing.

### HTML Output
Beautiful styled dashboard with cards and tables - best for sharing with others.

## Contributing

We welcome contributions! Please follow these guidelines:

### Getting Started

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Test thoroughly
5. Commit with clear messages
6. Push to your fork
7. Open a Pull Request

### Contribution Guidelines

#### Code Style

- Follow PEP 8 style guidelines
- Use type hints for function parameters and returns
- Add docstrings to all functions and classes
- Keep functions focused and under 50 lines when possible
- Use meaningful variable names

#### Commit Messages

Format:
```
<type>: <brief description>

<detailed description>

Collaborators: <Name> (<github-handle>)
```

Types:
- `feat` - New feature
- `fix` - Bug fix
- `docs` - Documentation changes
- `refactor` - Code refactoring
- `test` - Adding tests
- `chore` - Maintenance tasks

Example:
```
feat: Add support for custom SSH ports

Allow users to specify custom SSH ports per server in the
configuration file. Defaults to port 22 if not specified.

Collaborators: Jane Doe (janedoe)
```

#### Security Guidelines

**Critical Security Rules:**

1. **Never commit sensitive data:**
   - No IP addresses in examples (use 192.168.1.x, 10.0.0.x)
   - No real hostnames or server names
   - No credentials, keys, or tokens
   - Use `.gitignore` to exclude config files

2. **Code security:**
   - Never use `shell=True` in subprocess calls
   - Validate all user inputs
   - Use parameterized commands
   - Sanitize output before displaying

3. **SSH security:**
   - Prefer key-based authentication
   - Support custom key paths
   - Use `BatchMode=yes` to prevent password prompts
   - Set reasonable timeouts

#### Testing

Before submitting a PR:

1. Test with at least 3 different servers
2. Test both parallel and sequential modes
3. Test all output formats (JSON, MD, CSV, HTML)
4. Test error conditions (offline servers, SSH failures)
5. Verify no sensitive data in output files

#### Pull Request Checklist

- [ ] Code follows PEP 8 style
- [ ] All functions have docstrings
- [ ] Type hints added where applicable
- [ ] No sensitive data in commits
- [ ] Tested on multiple servers
- [ ] All output formats tested
- [ ] README updated if needed
- [ ] USAGE_EXAMPLES.md updated if needed
- [ ] Commit messages follow guidelines

### What We're Looking For

**High Priority:**
- Additional platform support (ESXi, TrueNAS, etc.)
- Performance improvements
- Better error handling
- Unit tests
- Integration tests

**Medium Priority:**
- Additional output formats (PDF, Excel)
- Web UI for viewing reports
- Alerting/notification features
- Scheduled scanning support

**Nice to Have:**
- Package as pip-installable module
- Docker container version
- Ansible integration
- Terraform provider

### Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on the code, not the person
- Help newcomers learn and grow
- Keep discussions on-topic

### Questions?

- Open an issue for bugs or feature requests
- Use discussions for questions
- Check existing issues before creating new ones

## Security

### Reporting Vulnerabilities

If you discover a security vulnerability:

1. **DO NOT** open a public issue
2. Email the maintainers directly (see SECURITY.md)
3. Include detailed steps to reproduce
4. Allow time for fix before public disclosure

### Security Best Practices

When using this tool:

1. **Protect your config files:**
   ```bash
   chmod 600 servers.yaml
   ```

2. **Use dedicated SSH keys:**
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/homelab_scanner -C "scanner"
   ```

3. **Limit SSH user permissions:**
   - Create dedicated user with read-only access
   - Use sudo only when necessary
   - Restrict to specific commands if possible

4. **Secure output files:**
   - Don't share raw output files publicly
   - Redact sensitive info before sharing
   - Store in secure locations

5. **Review custom commands:**
   - Audit custom commands before running
   - Avoid commands that modify system state
   - Test in safe environment first

## Troubleshooting

### Common Issues

**"Config file must contain 'servers' key"**
- Check YAML syntax in config file
- Ensure proper indentation (use spaces, not tabs)

**"Permission denied (publickey)"**
- Verify SSH key is set up correctly
- Check `~/.ssh/authorized_keys` on target server
- Try manual SSH first: `ssh user@server`

**"Connection timeout"**
- Verify server is online and accessible
- Check firewall rules
- Ensure SSH service is running

**"No output for some fields"**
- Some commands require root/sudo access
- Check SSH user has necessary permissions
- Review logs with `--log-level DEBUG`

**Parallel scanning issues**
- Try `--sequential` mode
- Reduce workers with `--max-workers 2`
- Check system resource usage

## License

This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)**.

This means:
- ✅ You can use this software for free (personal or commercial)
- ✅ You can modify and contribute to this project
- ✅ You must share your modifications under the same GPL-3.0 license
- ❌ You cannot create proprietary/closed-source versions for sale

See [LICENSE.md](LICENSE.md) for the full license text.

## Credits

Created by [Your Name]

### Collaborators

- Claude (anthropics) - AI assistant

### Acknowledgments

- Thanks to all contributors
- Built with Python, PyYAML, and SSH

## Roadmap

### v1.0 (Current)
- ✅ Basic server scanning
- ✅ Docker and Proxmox support
- ✅ Multiple output formats
- ✅ Parallel scanning
- ✅ Change detection

### v1.1 (Planned)
- [ ] Unit test suite
- [ ] ESXi support
- [ ] Email notifications
- [ ] Web UI

### v2.0 (Future)
- [ ] Database backend
- [ ] Historical trending
- [ ] Alerting system
- [ ] REST API

## Support

- 📖 Documentation: [USAGE_EXAMPLES.md](USAGE_EXAMPLES.md)
- 🐛 Bug Reports: [GitHub Issues](issues)
- 💡 Feature Requests: [GitHub Discussions](discussions)
- 📧 Contact: [your-email]

---

**Made with ❤️ for homelabbers everywhere**
