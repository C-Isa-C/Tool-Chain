# tool_chain/core.py
from __future__ import annotations
import os
from typing import List, Dict, Optional, Tuple

from .utils import (
    run_cmd,
    ensure_outdir,
    sanitize_filename,
    write_text_file,
    load_lines,
    console,
)

from .resolver_manager import load_resolvers  # fallback resolver file


# Try to import ensure_tool from utils; if not present, provide a no-op that logs.
try:
    from .utils import ensure_tool  # type: ignore
except Exception:
    def ensure_tool(name: str) -> None:
        console.log(f"[yellow]ensure_tool: helper not available, skipping check for:[/] {name}")


# ===========================================================
# helper: normalize proxy value for CLI tools (no scheme -> add http://)
# ===========================================================
def _proxy_flag_from_env(env: Optional[dict]) -> Optional[str]:
    if not env:
        return None
    # check HTTP_PROXY or http_proxy
    proxy = env.get("HTTP_PROXY") or env.get("http_proxy") or env.get("HTTPS_PROXY") or env.get("https_proxy")
    if not proxy:
        return None
    if not proxy.startswith("http://") and not proxy.startswith("https://"):
        proxy = f"http://{proxy}"
    return proxy


# ===========================================================
# DNS RESOLUTION WITH FALLBACK
# ===========================================================
def dns_resolve_with_fallback(
    subs: List[str],
    tdir: str,
    dry_run: bool,
    env: Optional[dict] = None,
    resolvers: Optional[str] = None
) -> tuple[list[str], str]:
    """
    Resolve subdomains using dnsx:
      1. Try system/default resolvers
      2. If empty → retry with either provided resolvers or fallback resolvers
    Returns (resolved_list, resolver_source)
    """
    dnsx_in = os.path.join(tdir, "dnsx_in.txt")
    write_text_file(dnsx_in, subs, dry_run=dry_run)

    # build base command
    cmd_base = ["dnsx", "-a", "-resp", "-silent", "-l", dnsx_in]

    # add proxy flag if supplied via env
    proxy_flag = _proxy_flag_from_env(env)
    if proxy_flag:
        cmd_base += ["-proxy", proxy_flag]

    # ensure dnsx exists
    ensure_tool("dnsx")

    # Attempt 1: default/system resolvers
    rc, out, err = run_cmd(cmd_base, dry_run=dry_run, env=env)
    if rc != 0:
        console.log(f"[red]dnsx attempt 1 failed (rc={rc}):[/] {err.strip()}")

    resolved = [line.split()[0] for line in (out or "").splitlines() if line.strip()] if out else []

    if resolved:
        return resolved, "(system DNS)"

    # Attempt 2: custom resolvers or fallback file
    resolver_path = resolvers or load_resolvers()
    if not resolver_path:
        console.log("[red]No resolvers available for fallback! dnsx will use system DNS only.[/]")
        return [], "(system DNS / no resolvers)"

    console.log("[yellow]System DNS returned zero results → retrying with fallback resolvers[/]")

    cmd_retry = ["dnsx", "-a", "-resp", "-silent", "-r", resolver_path, "-l", dnsx_in]
    if proxy_flag:
        cmd_retry += ["-proxy", proxy_flag]

    rc2, out2, err2 = run_cmd(cmd_retry, dry_run=dry_run, env=env)
    if rc2 != 0:
        console.log(f"[red]dnsx retry failed (rc={rc2}):[/] {err2.strip()}")

    resolved2 = [line.split()[0] for line in (out2 or "").splitlines() if line.strip()] if out2 else []

    return resolved2, f"(fallback resolvers: {resolver_path})"


# ===========================================================
# QUICK DISCOVERY (subfinder + dnsx)
# ===========================================================
def quick_discovery(
    target: str,
    outdir: str,
    env: Optional[dict] = None,
    dry_run: bool = False,
    resolvers: Optional[str] = None
) -> Dict:
    ensure_outdir(outdir, dry_run=dry_run)
    tdir = os.path.join(outdir, sanitize_filename(target))
    ensure_outdir(tdir, dry_run=dry_run)

    summary: Dict = {"target": target, "files": {}, "hosts": {}}

    # subfinder
    sf_file = os.path.join(tdir, "subfinder.txt")
    ensure_tool("subfinder")
    rc, out, err = run_cmd(["subfinder", "-d", target, "-silent"], dry_run=dry_run, env=env)
    if rc != 0:
        console.log(f"[red]subfinder failed:[/] {err.strip()}")
    subs = out.splitlines() if out else []
    write_text_file(sf_file, subs, dry_run=dry_run)
    summary["files"]["subfinder"] = sf_file

    if not subs:
        subs = [target]

    # dnsx with fallback/custom resolvers
    resolved, source = dns_resolve_with_fallback(subs, tdir, dry_run, env, resolvers=resolvers)
    dnsx_file = os.path.join(tdir, "dnsx.txt")
    write_text_file(dnsx_file, resolved, dry_run=dry_run)
    summary["files"]["dnsx"] = dnsx_file

    summary["hosts"] = {
        "subdomains": subs,
        "resolved": resolved,
        "resolver_source": source,
    }

    console.log(f"[green]Quick discovery for {target}: {len(subs)} subs → {len(resolved)} resolved {source}[/]")
    return summary


# ===========================================================
# FULL PIPELINE
# ===========================================================
def full_pipeline(
    target: str,
    outdir: str,
    ports: str,
    env: Optional[dict] = None,
    dry_run: bool = False,
    resolvers: Optional[str] = None
) -> Dict:
    ensure_outdir(outdir, dry_run=dry_run)
    tdir = os.path.join(outdir, sanitize_filename(target))
    ensure_outdir(tdir, dry_run=dry_run)

    summary: Dict = {"target": target, "files": {}, "hosts": {}}

    # ---------------------
    # subfinder
    # ---------------------
    sf_file = os.path.join(tdir, "subfinder.txt")
    ensure_tool("subfinder")
    rc, out, err = run_cmd(["subfinder", "-d", target, "-silent"], dry_run=dry_run, env=env)
    if rc != 0:
        console.log(f"[red]subfinder failed:[/] {err.strip()}")
    subs = out.splitlines() if out else []
    write_text_file(sf_file, subs, dry_run=dry_run)
    summary["files"]["subfinder"] = sf_file

    if not subs:
        subs = [target]

    # ---------------------
    # dnsx with fallback/custom resolvers (re-use helper)
    # ---------------------
    resolved, source = dns_resolve_with_fallback(subs, tdir, dry_run, env, resolvers=resolvers)
    dnsx_file = os.path.join(tdir, "dnsx.txt")
    write_text_file(dnsx_file, resolved, dry_run=dry_run)
    summary["files"]["dnsx"] = dnsx_file

    # ---------------------
    # naabu
    # ---------------------
    naabu_hosts = os.path.join(tdir, "naabu_hosts.txt")
    write_text_file(naabu_hosts, resolved or subs, dry_run=dry_run)
    naabu_out = os.path.join(tdir, "naabu.txt")
    ensure_tool("naabu")
    naabu_cmd = ["naabu", "-list", naabu_hosts, "-p", ports, "-silent"]

    proxy_flag = _proxy_flag_from_env(env)
    if proxy_flag:
        # naabu supports a -proxy option (projectdiscovery tools usually accept -proxy)
        naabu_cmd += ["-proxy", proxy_flag]

    rc_na, out_na, err_na = run_cmd(naabu_cmd, dry_run=dry_run, env=env)
    if rc_na != 0:
        console.log(f"[red]naabu failed:[/] {err_na.strip()}")
    ports_list = [line.strip() for line in (out_na or "").splitlines() if line.strip()] if out_na else []
    write_text_file(naabu_out, ports_list, dry_run=dry_run)
    summary["files"]["naabu"] = naabu_out

    # ---------------------
    # httpx (prepare input)
    # ---------------------
    httpx_in = os.path.join(tdir, "httpx_in.txt")
    if ports_list:
        # normalize ports_list to host:port form for httpx
        hp_lines = []
        for p in ports_list:
            # ports_list entries may be "host:port" or "host port" depending on naabu output
            if ":" in p:
                hp_lines.append(p.strip())
            else:
                # if output is only ports, skip (unexpected) — default to target hosts
                hp_lines.append(p.strip())
        write_text_file(httpx_in, hp_lines, dry_run=dry_run)
    else:
        default_hp = []
        for h in (resolved or subs):
            default_hp.append(f"{h}:80")
            default_hp.append(f"{h}:443")
        write_text_file(httpx_in, default_hp, dry_run=dry_run)

    httpx_out = os.path.join(tdir, "httpx.txt")
    ensure_tool("httpx")
    httpx_cmd = [
        "httpx",
        "-l", httpx_in,
        "-silent",
        "-timeout", "10",
        "-status-code",
        "-title",
        "-o", httpx_out,
    ]
    if proxy_flag:
        httpx_cmd += ["-proxy", proxy_flag]

    rc_hx, out_hx, err_hx = run_cmd(httpx_cmd, dry_run=dry_run, env=env)
    if rc_hx != 0:
        console.log(f"[red]httpx failed:[/] {err_hx.strip()}")

    live = load_lines(httpx_out) if os.path.exists(httpx_out) else []
    summary["files"]["httpx"] = httpx_out

    # ---------------------
    # katana (crawling)
    # ---------------------
    katana_in = os.path.join(tdir, "katana_in.txt")
    write_text_file(katana_in, live, dry_run=dry_run)
    katana_out = os.path.join(tdir, "katana.txt")
    ensure_tool("katana")
    katana_cmd = ["katana", "-list", katana_in, "-silent", "-o", katana_out]
    if proxy_flag:
        katana_cmd += ["-proxy", proxy_flag]

    rc_kt, out_kt, err_kt = run_cmd(katana_cmd, dry_run=dry_run, env=env)
    if rc_kt != 0:
        console.log(f"[red]katana failed:[/] {err_kt.strip()}")

    crawled = load_lines(katana_out) if os.path.exists(katana_out) else []
    summary["files"]["katana"] = katana_out

    # ---------------------
    # Summary / return
    # ---------------------
    summary["hosts"] = {
        "resolved": resolved,
        "resolver_source": source,
        "host_ports": ports_list,
        "live_urls": live,
        "crawled": crawled,
    }

    console.log(f"[green]Pipeline finished for {target}: {len(live)} live, {len(crawled)} crawled {source}[/]")

    return summary
