from __future__ import annotations
import os
import sys
import shutil
import subprocess
import json
from typing import List, Optional, Tuple, Dict
from datetime import datetime, timezone
from rich.console import Console
from rich.theme import Theme

# Console lives here — utils.py is the lowest-level module
console = Console(theme=Theme({
    "info": "cyan",
    "warning": "yellow",
    "error": "bold red",
    "success": "bold green",
}))

def ensure_tool(tool_name: str, auto_install: bool = True) -> bool:
    """
    Ensures the given binary exists.
    If missing → offers installation using PDTM.
    If PDTM is missing → installs PDTM first.
    Returns True if available, False if still missing.
    """

    # Check if tool exists already
    if shutil.which(tool_name):
        return True

    console.log(f"[red]❌ Required tool not found: {tool_name}[/]")

    if not auto_install:
        return False

    console.log(f"[yellow]→ Attempting automatic installation using PDTM…[/]")

    # 1. Check PDTM itself
    if not shutil.which("pdtm"):
        console.log("[yellow]PDTM not found → installing PDTM…[/]")

        try:
            subprocess.run(
                "curl -sSfL https://raw.githubusercontent.com/projectdiscovery/pdtm/main/install.sh | sh",
                shell=True,
                check=True
            )
        except Exception:
            console.log("[red]❌ Failed to install PDTM automatically[/]")
            console.log("Please install manually:\n    https://github.com/projectdiscovery/pdtm")
            return False

        if not shutil.which("pdtm"):
            console.log("[red]❌ PDTM installation failed[/]")
            return False

        console.log("[green]✔ PDTM installed successfully[/]")

    # 2. Install the missing tool
    try:
        console.log(f"[yellow]Installing {tool_name} using: pdtm install {tool_name}[/]")
        subprocess.run(["pdtm", "install", tool_name], check=True)
    except Exception:
        console.log(f"[red]❌ Failed to install {tool_name} via PDTM[/]")
        return False

    # Re-check tool existence
    if shutil.which(tool_name):
        console.log(f"[green]✔ {tool_name} installed successfully[/]")
        return True

    console.log(f"[red]❌ {tool_name} still missing after installation[/]")
    return False
console = Console()

def utc_timestamp() -> str:
    """Return strict UTC timestamp used everywhere."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

TIMESTAMP = utc_timestamp()


def normalize_target(t: str) -> str:
    t = t.strip()
    t = t.replace("https://", "").replace("http://", "")
    t = t.strip("/")
    return t


def eprint(*args, **kwargs):
    """Print to stderr."""
    print(*args, file=sys.stderr, **kwargs)


def check_tool(name: str) -> bool:
    """Check if a binary is in PATH."""
    return shutil.which(name) is not None


def sanitize_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._- " else "_" for c in name).strip()


def ensure_outdir(path: str, dry_run: bool = False):
    """Ensure directory exists."""
    if dry_run:
        console.log(f"[yellow]dry-run:[/] mkdir {path}")
        return
    os.makedirs(path, exist_ok=True)


def write_text_file(path: str, lines: List[str], dry_run: bool = False):
    """Write list of lines to disk."""
    if dry_run:
        console.log(f"[yellow]dry-run:[/] write file {path} ({len(lines)} lines)")
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def load_lines(path: str) -> List[str]:
    """Load lines ignoring comments."""
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip() and not l.startswith("#")]


def dump_json(path: str, obj, dry_run: bool = False):
    if dry_run:
        console.log(f"[yellow]dry-run:[/] would write summary {path}")
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def run_cmd(
    cmd: List[str],
    env: Optional[Dict] = None,
    capture_stdout: bool = True,
    dry_run: bool = False
) -> Tuple[int, str, str]:

    """Run a command safely with logging."""
    command_str = " ".join(cmd)
    console.log(f"[cyan][RUN][/cyan] {command_str}")

    if dry_run:
        console.log(f"[yellow]dry-run:[/] skip exec")
        return 0, "", ""

    try:
        proc = subprocess.run(
            cmd,
            capture_output=capture_stdout,
            text=True,
            env=env or os.environ.copy(),
            check=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except FileNotFoundError:
        return 127, "", f"Command not found: {cmd[0]}"

