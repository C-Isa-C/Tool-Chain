from __future__ import annotations
import os
import json
from typing import List, Dict, Optional

# Import helpers — SAFE (no circular imports here)
from .utils import (
    write_text_file,
    dump_json,
    utc_timestamp,  # upgraded timestamp
)

# Optional Burp REST communication
try:
    import requests
except Exception:
    requests = None


# =============================================================================
# Helper: Lazy console import (prevents circular imports)
# =============================================================================
def get_console():
    """
    Late importer to avoid circular dependency:
    exporters → console → core → exporters
    """
    from .utils import console  # ALWAYS safe to import here
    return console


# =============================================================================
# EXPORT: URL LIST FOR BURP
# =============================================================================
def export_urls_for_burp(outdir: str, urls: List[str], dry_run: bool = False) -> str:
    console = get_console()

    os.makedirs(outdir, exist_ok=True)

    if not urls:
        console.log("[yellow]Warning: no URLs available to export.[/]")
    
    filename = f"urls_for_burp_{utc_timestamp()}.txt"
    path = os.path.join(outdir, filename)

    write_text_file(path, urls, dry_run=dry_run)

    if dry_run:
        console.log(f"[yellow]dry-run:[/] Would export URLs → {path}")
    else:
        console.log(f"[green]Exported URLs for BurpSuite:[/] {path}")

    return path


# =============================================================================
# EXPORT: SUMMARY JSON
# =============================================================================
def export_summary(outdir: str, summary: Dict, dry_run: bool = False) -> str:
    console = get_console()

    os.makedirs(outdir, exist_ok=True)

    filename = f"summary_{utc_timestamp()}.json"
    path = os.path.join(outdir, filename)

    dump_json(path, summary, dry_run=dry_run)

    if dry_run:
        console.log(f"[yellow]dry-run:[/] Would write summary → {path}")
    else:
        console.log(f"[green]Summary exported:[/] {path}")

    return path


# =============================================================================
# EXPORT TO BURP REST API
# =============================================================================
def send_to_burp(
    outdir: str,
    urls: List[str],
    burp_api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    dry_run: bool = False,
    save_on_failure: bool = True,
    verify_ssl: bool = True,
) -> Dict[str, Optional[str]]:

    console = get_console()
    os.makedirs(outdir, exist_ok=True)

    timestamp = utc_timestamp()
    backup_path = os.path.join(outdir, f"urls_for_burp_{timestamp}.txt")

    if not urls:
        console.log("[yellow]No URLs available for Burp upload.[/]")
        return {"status": "skipped", "url": burp_api_url, "response": None, "saved_file": None}

    if not burp_api_url:
        console.log("[yellow]No Burp API URL provided → skipping upload.[/]")
        return {"status": "skipped", "url": None, "response": None, "saved_file": None}

    payload = {"urls": urls}

    # ---------------------------------------------------------------------
    # Dry-run
    # ---------------------------------------------------------------------
    if dry_run:
        console.log(f"[yellow]dry-run:[/] Would POST {len(urls)} URLs → {burp_api_url}")
        console.log(f"[yellow]dry-run:[/] Would save backup → {backup_path}")
        return {
            "status": "dry-run",
            "url": burp_api_url,
            "response": None,
            "saved_file": backup_path,
        }

    # ---------------------------------------------------------------------
    # Requests not installed
    # ---------------------------------------------------------------------
    if requests is None:
        err = "Python 'requests' not installed; cannot upload to Burp."
        console.log(f"[red]{err}[/]")

        if save_on_failure:
            write_text_file(backup_path, urls)
            console.log(f"[green]Backup saved →[/] {backup_path}")

        return {
            "status": "error",
            "url": burp_api_url,
            "response": err,
            "saved_file": backup_path if save_on_failure else None,
        }

    # ---------------------------------------------------------------------
    # Prepare HTTP Headers
    # ---------------------------------------------------------------------
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "ToolChain/4.0-Advanced",
    }

    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key

    # ---------------------------------------------------------------------
    # POST to Burp
    # ---------------------------------------------------------------------
    try:
        console.log(f"[cyan]POST →[/cyan] {burp_api_url} (urls={len(urls)})")

        resp = requests.post(
            burp_api_url,
            headers=headers,
            json=payload,
            timeout=30,
            verify=verify_ssl,
        )

    except Exception as exc:
        err = f"Burp API request failed: {exc}"
        console.log(f"[red]{err}[/]")

        if save_on_failure:
            write_text_file(backup_path, urls)
            console.log(f"[green]Backup saved →[/] {backup_path}")

        return {
            "status": "error",
            "url": burp_api_url,
            "response": str(exc),
            "saved_file": backup_path if save_on_failure else None,
        }

    # ---------------------------------------------------------------------
    # Response Handling
    # ---------------------------------------------------------------------
    if 200 <= resp.status_code < 300:
        console.log(f"[green]Burp accepted {len(urls)} URLs (HTTP {resp.status_code}).[/]")
        write_text_file(backup_path, urls)  # Always keep a local copy
        return {"status": "ok", "url": burp_api_url, "response": resp.text, "saved_file": backup_path}

    # Non‑200 responses
    console.log(f"[red]Burp returned HTTP {resp.status_code}:[/] {resp.text}")

    if save_on_failure:
        write_text_file(backup_path, urls)
        console.log(f"[green]Backup saved →[/] {backup_path}")

    return {
        "status": "error",
        "url": burp_api_url,
        "response": resp.text,
        "saved_file": backup_path if save_on_failure else None,
    }

