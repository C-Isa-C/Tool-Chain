# tool_chain/console.py

from __future__ import annotations
import os
import shlex
import random

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style

# NEVER import utils here (avoids circular import)
# console instance belongs HERE

from rich.console import Console
from rich.theme import Theme

# Create global console object
console = Console(theme=Theme({
    "info": "cyan",
    "warning": "yellow",
    "error": "bold red",
    "success": "bold green",
}))

# Lazy imports (safe)
def load_pipeline():
    from .core import quick_discovery, full_pipeline
    return quick_discovery, full_pipeline

# LLM imports (safe)
from .exporters import export_urls_for_burp
from .llm import LLMClient, LLMConfig

# Prompt style
prompt_style = Style.from_dict({
    "prompt": "#00afff bold",
})


# -------------------------------------------------------------------
# ASCII BANNER
# -------------------------------------------------------------------
BANNER_COLORS = ["red", "green", "yellow", "blue", "magenta", "cyan", "white"]
BANNER_TEXT = r"""
$$\   $$\                                                   
$$$\  $$ |                                                  
$$$$\ $$ | $$$$$$\  $$\   $$\ $$\   $$\  $$$$$$$\  $$$$$$\  
$$ $$\$$ |$$  __$$\ $$ |  $$ |$$ |  $$ |$$  _____| \____$$\ 
$$ \$$$$ |$$$$$$$$ |$$ |  $$ |$$ |  $$ |\$$$$$$\   $$$$$$$ |
$$ |\$$$ |$$   ____|$$ |  $$ |$$ |  $$ | \____$$\ $$  __$$ |
$$ | \$$ |\$$$$$$$\ \$$$$$$$ |\$$$$$$  |$$$$$$$  |\$$$$$$$ |
\__|  \__| \_______| \____$$ | \______/ \_______/  \_______|
                    $$\   $$ |                              
                    \$$$$$$  |                              
                     \______/    
"""


# -------------------------------------------------------------------
# MAIN REPL CLASS
# -------------------------------------------------------------------
class ReplConsole:
    def __init__(self, config: dict | None = None, gemini_key: str | None = None):
        self.config = config or {}
        self.targets = []
        self.last_summary = {}

        self.outdir = self.config.get("outdir", "./enum_results")
        self.proxy = self.config.get("burp_proxy")
        self.ports = self.config.get("default_ports", "80,443,8080,8443,8000")

        # Gemini key handling
        self.gemini_key = gemini_key or self.config.get("llm", {}).get("gemini_api_key")

        # Interactive prompt setup
        self.session = PromptSession(history=FileHistory(".tool_chain_history"))
        self.completer = WordCompleter(
            ["search", "run", "list", "set", "show", "export", "llm", "help", "exit", "quit"],
            ignore_case=True,
        )
        self.style = Style.from_dict({"": "#00ff66"})


    # --------------------------------------------------------------
    # BANNER
    # --------------------------------------------------------------
    def banner(self):
        color = random.choice(BANNER_COLORS)
        console.print(f"[bold {color}]{BANNER_TEXT}[/]")
        console.print("[green]Type 'help' for commands. Example: run example.com\n[/]")


    # --------------------------------------------------------------
    # MAIN LOOP
    # --------------------------------------------------------------
    def cmdloop(self):
        self.banner()

        while True:
            try:
                text = self.session.prompt("toolchain> ", completer=self.completer, style=self.style)
            except (KeyboardInterrupt, EOFError):
                console.print("\nExiting...")
                return

            if not text.strip():
                continue

            parts = shlex.split(text)
            cmd, args = parts[0].lower(), parts[1:]

            if cmd in ("exit", "quit"):
                console.print("Goodbye!")
                return

            try:
                getattr(self, f"cmd_{cmd}")(args)
            except AttributeError:
                console.print(f"[red]Unknown command:[/] {cmd}. Type 'help'.")
            except Exception as e:
                console.print(f"[red]Error:[/] {e}")


    # --------------------------------------------------------------
    # HELP
    # --------------------------------------------------------------
    def cmd_help(self, args):
        console.print('''
Commands:
  search <domain>            - subfinder + dnsx
  run <domain>               - Full pipeline (subfinder → dnsx → naabu → httpx → katana)
  list                       - List scanned targets
  set proxy <host:port>      - Set proxy for HTTP-based tools
  set gemini_key <API_KEY>   - Set LLM key
  show config                - Show config
  export urls                - Export URLs for BurpSuite
  llm analyze                - Send URLs for AI security analysis
  exit                       - Quit
''')


    # --------------------------------------------------------------
    # RUN FULL PIPELINE
    # --------------------------------------------------------------
    def cmd_run(self, args):
        if not args:
            console.print("Usage: run <domain>")
            return

        domain = args[0]
        console.print(f"[blue]Running full pipeline for {domain}...[/]")

        quick, full = load_pipeline()

        # Build environment including proxy/proxy_mode
        env = os.environ.copy()
        if getattr(self, "proxy_mode", False) or getattr(self, "proxy", None):
            final_proxy = self.proxy if self.proxy else "http://127.0.0.1:8080"
            env["HTTP_PROXY"] = final_proxy
            env["HTTPS_PROXY"] = final_proxy

        summary = full(domain, self.outdir, self.ports, env=env)
        self.last_summary = summary
        self.targets.append(domain)

        console.print("[green]Run complete. Use 'export urls' to generate Burp file.[/]")



    # --------------------------------------------------------------
    # QUICK DISCOVERY
    # --------------------------------------------------------------
    def cmd_search(self, args):
        if not args:
            console.print("Usage: search <domain>")
            return

        domain = args[0]
        console.print(f"[blue]Quick discovery for {domain}...[/]")

        quick, full = load_pipeline()
        summary = quick(domain, self.outdir)

        self.targets.append(domain)
        self.last_summary = summary

        console.print(f"[green]Discovery complete. Results stored in {self.outdir}/{domain}[/]")


    # --------------------------------------------------------------
    # LIST TARGETS
    # --------------------------------------------------------------
    def cmd_list(self, args):
        console.print("Targets: " + ", ".join(self.targets or ["<none>"]))


    # --------------------------------------------------------------
    # SET VALUES (proxy, gemini_key)
    # --------------------------------------------------------------
    def cmd_set(self, args):
        if len(args) >= 2 and args[0] == "proxy":
            self.proxy = args[1]
            console.print(f"[green]Proxy set to:[/] {self.proxy}")
        elif len(args) >= 2 and args[0] == "proxy_mode":
            self.proxy_mode = args[1].lower() in ("true", "1", "yes")
            console.print(f"[green]Proxy mode enabled:[/] {self.proxy_mode}")
        elif len(args) >= 2 and args[0] == "gemini_key":
            self.gemini_key = args[1]
            os.environ["GEMINI_API_KEY"] = self.gemini_key
            console.print("[green]Gemini API key updated.[/]")
        else:
            console.print("Usage:\n  set proxy <host:port>\n  set proxy_mode <true/false>\n  set gemini_key <API_KEY>")



    # --------------------------------------------------------------
    # SHOW CONFIG
    # --------------------------------------------------------------
    def cmd_show(self, args):
        if args and args[0] == "config":
            cfg = dict(self.config)
            if self.gemini_key:
                cfg.setdefault("llm", {})["gemini_api_key"] = "***hidden***"
            console.print(cfg)
        else:
            console.print("Usage: show config")


    # --------------------------------------------------------------
    # EXPORT URLS FOR BURP
    # --------------------------------------------------------------
    def cmd_export(self, args):
        if not self.last_summary:
            console.print("[red]Nothing to export. Run a scan first.[/]")
            return

        urls = self.last_summary.get("hosts", {}).get("live_urls", [])
        path = export_urls_for_burp(self.outdir, urls)
        console.print(f"[green]Exported URLs →[/] {path}")


    # --------------------------------------------------------------
    # LLM ANALYSIS
    # --------------------------------------------------------------
    def cmd_llm(self, args):
        if not args or args[0] != "analyze":
            console.print("[yellow]Usage: llm analyze[/yellow]")
            return

        if not self.last_summary:
            console.print("[red]No scan results available.[/]")
            return

        urls = self.last_summary.get("hosts", {}).get("live_urls", [])
        if not urls:
            console.print("[yellow]No live URLs to analyze.[/]")
            return

        llm_cfg = self.config.get("llm", {"backend": "mock"})
        backend = llm_cfg.get("backend", "mock")
        key = self.gemini_key or llm_cfg.get("gemini_api_key")

        client = LLMClient(
            LLMConfig(
                backend=backend,
                gemini_api_key=key,
                model=llm_cfg.get("model", "gemini-2.5-flash"),
            )
        )

        console.print("[blue]Running LLM security analysis...[/]")

        result = client.rank_endpoints(urls)  # <-- note: rank_endpoints, not analyze_endpoints
        import json
        console.print_json(json.dumps(result))
