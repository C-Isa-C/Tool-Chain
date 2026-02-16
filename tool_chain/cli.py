#!/usr/bin/env python3
from __future__ import annotations
import argparse
import os
from datetime import datetime, timezone

from .core import quick_discovery, full_pipeline
from .exporters import export_urls_for_burp, export_summary, send_to_burp
from .utils import console, ensure_outdir
from .resolver_manager import load_resolvers
from .console import ReplConsole   # <-- FULL FEATURED REPL


# ---------------------------------------------------------
# Timestamp helper
# ---------------------------------------------------------
def timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# ---------------------------------------------------------
# Proxy ENV builder
# ---------------------------------------------------------
def build_env(proxy: str | None = None, proxy_mode: bool = False) -> dict | None:
    """
    Build environment dict for tools.
    If proxy_mode is True, automatically set HTTP/HTTPS proxy.
    """
    if not proxy and not proxy_mode:
        return None

    final_proxy = proxy if proxy else "http://127.0.0.1:8080"
    return {
        "HTTP_PROXY": final_proxy,
        "HTTPS_PROXY": final_proxy,
        "http_proxy": final_proxy,
        "https_proxy": final_proxy
    }



# ---------------------------------------------------------
# SEARCH (Fast discovery)
# ---------------------------------------------------------
# SEARCH (Fast discovery)
def cmd_search(args, env=None):
    outdir = args.output
    ensure_outdir(outdir)

    resolvers = load_resolvers(args.resolvers)
    console.log(f"[cyan]Using DNS resolvers: {resolvers}[/]")

    result = quick_discovery(
        args.target,
        outdir,
        env=env,          # pass env with proxy
        dry_run=args.dry_run
    )

    export_summary(outdir, {args.target: result}, dry_run=args.dry_run)
    export_urls_for_burp(outdir, result.get("hosts", {}).get("live_urls", []), dry_run=args.dry_run)

    console.log(f"[green]Quick discovery complete for {args.target}. Output: {outdir}[/]")

# RUN (Full pipeline)
def cmd_run(args, env=None):
    outdir = args.output
    ensure_outdir(outdir)

    resolvers = load_resolvers(args.resolvers)
    console.log(f"[cyan]Using DNS resolvers: {resolvers}[/]")

    result = full_pipeline(
        args.target,
        outdir,
        args.ports,
        env=env,          # pass env with proxy
        dry_run=args.dry_run
    )

    urls = result.get("hosts", {}).get("live_urls", [])

    export_summary(outdir, {args.target: result}, dry_run=args.dry_run)
    export_urls_for_burp(outdir, urls, dry_run=args.dry_run)

    if args.burp_api_url:
        send_to_burp(
            outdir,
            urls,
            burp_api_url=args.burp_api_url,
            api_key=args.burp_api_key,
            dry_run=args.dry_run
        )

    console.log(f"[green]Full scan complete for {args.target}. Output: {outdir}[/]")



# RUN (Full pipeline)
def cmd_run(args, env=None):
    outdir = args.output
    ensure_outdir(outdir)

    resolvers = load_resolvers(args.resolvers)
    console.log(f"[cyan]Using DNS resolvers: {resolvers}[/]")

    result = full_pipeline(
        args.target,
        outdir,
        args.ports,
        env=env,          # pass env with proxy
        dry_run=args.dry_run
    )

    urls = result.get("hosts", {}).get("live_urls", [])

    export_summary(outdir, {args.target: result}, dry_run=args.dry_run)
    export_urls_for_burp(outdir, urls, dry_run=args.dry_run)

    if args.burp_api_url:
        send_to_burp(
            outdir,
            urls,
            burp_api_url=args.burp_api_url,
            api_key=args.burp_api_key,
            dry_run=args.dry_run
        )

    console.log(f"[green]Full scan complete for {args.target}. Output: {outdir}[/]")

# SEARCH (Fast discovery)
def cmd_search(args, env=None):
    outdir = args.output
    ensure_outdir(outdir)

    resolvers = load_resolvers(args.resolvers)
    console.log(f"[cyan]Using DNS resolvers: {resolvers}[/]")

    result = quick_discovery(
        args.target,
        outdir,
        env=env,          # pass env with proxy
        dry_run=args.dry_run
    )

    export_summary(outdir, {args.target: result}, dry_run=args.dry_run)
    export_urls_for_burp(outdir, result.get("hosts", {}).get("live_urls", []), dry_run=args.dry_run)

    console.log(f"[green]Quick discovery complete for {args.target}. Output: {outdir}[/]")



# ---------------------------------------------------------
# INTERACTIVE MODE (Full REPL)
# ---------------------------------------------------------
def cmd_interactive(args):
    """
    Launch the full interactive console (ReplConsole)
    """
    console.log("[yellow]Launching interactive console[/yellow]")
    repl = ReplConsole()
    repl.cmdloop()


# ---------------------------------------------------------
# Build CLI parser
# ---------------------------------------------------------
def build_parser():
    parser = argparse.ArgumentParser(
        prog="tool_chain",
        description="Fast + Full Recon Pipeline"
    )

    # Global options
    parser.add_argument("-o", "--output", default="./enum_results", help="Output directory")
    parser.add_argument("--proxy", "-p", nargs="?", const="127.0.0.1:8080", default=None,
                        help="Optional proxy for HTTP-based tools (default if empty: 127.0.0.1:8080)")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without executing")
    parser.add_argument("--resolvers", default=None, help="Custom resolvers file")
    parser.add_argument("--burp-api-url", default=None, help="Burp Suite REST API endpoint")
    parser.add_argument("--burp-api-key", default=None, help="Burp Suite API key")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Launch full interactive REPL console"
    )

    # Subcommands
    sub = parser.add_subparsers(dest="command")

    # search
    p_search = sub.add_parser("search", help="Fast discovery (subfinder + dnsx)")
    p_search.add_argument("target", help="Domain or IP")
    p_search.set_defaults(func=cmd_search)

    # run
    p_run = sub.add_parser("run", help="Full scan pipeline")
    p_run.add_argument("target", help="Domain or IP")
    p_run.add_argument("--ports", default="80,443,8080,8443,8000", help="Ports for naabu")
    p_run.set_defaults(func=cmd_run)

    return parser

# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------
def main():
    parser = build_parser()
    args = parser.parse_args()

    # --- INTERACTIVE MODE ---
    if args.interactive:
        cmd_interactive(args)
        return

    # No command = show help
    if not hasattr(args, "func"):
        parser.print_help()
        return

    # --- BUILD ENVIRONMENT WITH GLOBAL PROXY ---
    env = os.environ.copy()
    if args.proxy:
        env["HTTP_PROXY"] = args.proxy
        env["HTTPS_PROXY"] = args.proxy

    # Execute subcommand, passing env
    args.func(args, env)



if __name__ == "__main__":
    main()

