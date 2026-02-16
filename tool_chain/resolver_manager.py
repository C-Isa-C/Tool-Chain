from __future__ import annotations
import os
from .utils import console

DEFAULT_RESOLVER_PATH = "/etc/resolvers.txt"   # your local preferred file


def load_resolvers(path: str | None = None) -> str:
    """
    Loads a resolver file. If user provides --resolvers FILE,
    that file is used. Otherwise fallback to default resolver file.

    Always returns a valid resolver filepath.
    """

    # 1. User-specified resolver file
    if path:
        if os.path.exists(path):
            console.log(f"[green]Using custom resolver file:[/] {path}")
            return path
        else:
            console.log(f"[red]Resolver file not found:[/] {path}, falling back to default.")

    # 2. Default resolver
    if os.path.exists(DEFAULT_RESOLVER_PATH):
        console.log(f"[cyan]Using default resolvers:[/] {DEFAULT_RESOLVER_PATH}")
        return DEFAULT_RESOLVER_PATH

    # 3. Last fallback: OS DNS (dnsx works without -r)
    console.log("[yellow]No resolver file found. dnsx will use system DNS.[/]")
    return ""   # empty → no -r argument in dnsx

