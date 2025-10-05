#!/usr/bin/env python3
"""
Homelab Inventory Scanner
Automatically collects server information via SSH and generates inventory documentation
"""

import argparse
import logging
from homelab_scanner import HomelabScanner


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
            test_result = scanner.ssh_runner.run_command(server, "echo 'test'")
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
