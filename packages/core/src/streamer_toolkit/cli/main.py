from __future__ import annotations

import argparse
import sys

import uvicorn

from streamer_toolkit.dashboard.app import create_app
from streamer_toolkit.plugins.discovery import discover_all
from streamer_toolkit.processes.registry import registry
from streamer_toolkit.processes.runner import run_processes
from streamer_toolkit.sdk.config_store import get_config_store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Streamer toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list", help="List registered publishers and subscribers")

    run_parser = subparsers.add_parser("run", help="Run one or more registered processes")
    run_parser.add_argument(
        "module_ids",
        nargs="*",
        help="Module IDs to run (default: all enabled modules)",
    )
    group = run_parser.add_mutually_exclusive_group()
    group.add_argument("--publishers", action="store_true", help="Run all publishers")
    group.add_argument("--subscribers", action="store_true", help="Run all subscribers")

    dashboard_parser = subparsers.add_parser("dashboard", help="Run the admin dashboard")
    dashboard_parser.add_argument("--host", default="127.0.0.1")
    dashboard_parser.add_argument("--port", type=int, default=9000)
    dashboard_parser.add_argument("--reload", action="store_true")

    return parser


def cmd_list() -> int:
    discover_all()
    publishers = registry.all_publishers()
    subscribers = registry.all_subscribers()

    print("Publishers:")
    if publishers:
        for spec in publishers:
            print(f"  {spec.module_id:<20} {spec.description}")
    else:
        print("  (none)")

    print()
    print("Subscribers:")
    if subscribers:
        for spec in subscribers:
            print(f"  {spec.module_id:<20} {spec.description}")
    else:
        print("  (none)")

    return 0


def cmd_run(args: argparse.Namespace) -> int:
    discover_all()
    config_store = get_config_store()

    if args.publishers:
        specs = registry.all_publishers()
    elif args.subscribers:
        specs = registry.all_subscribers()
    elif args.module_ids:
        try:
            specs = registry.resolve(args.module_ids)
        except KeyError as exc:
            print(exc, file=sys.stderr)
            return 1
    else:
        enabled_ids = {
            spec.module_id
            for spec in registry.all_processes()
            if config_store.is_enabled(spec.module_id)
        }
        specs = [spec for spec in registry.all_processes() if spec.module_id in enabled_ids]
        if not specs:
            specs = registry.all_processes()

    if not specs:
        print("No matching processes found.", file=sys.stderr)
        return 1

    return run_processes(specs)


def cmd_dashboard(args: argparse.Namespace) -> int:
    app = create_app()
    uvicorn.run(app, host=args.host, port=args.port, reload=args.reload)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "list":
        return cmd_list()
    if args.command == "run":
        return cmd_run(args)
    if args.command == "dashboard":
        return cmd_dashboard(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
