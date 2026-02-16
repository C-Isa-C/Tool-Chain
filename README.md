# 🛠️ Tool Chain — Automated Reconnaissance & Web Security Pipeline
***Latest Version — Full Proxy Support + Resolver Fallback + LLM Analysis Mode***

Tool Chain is a modular, automation‑focused reconnaissance and enumeration pipeline built for bug bounty hunters, pentesters, and red teamers.
It integrates industry‑standard tools into a single, clean workflow and adds powerful features such as:

* 🔗 Automatic subdomain enumeration

* 🌐 DNS resolution with intelligent fallback resolvers

* 🚀 Port scanning

* 🧪 HTTP probing

* 🕸 Full‑site crawling

* 🔥 BurpSuite proxy integration (global!)

* 🤖 LLM‑powered security analysis (Gemini)

* 🧩 Interactive console mode

* 📁 Clean output directory per target

This version includes full proxy propagation for all tools, automatic resolver fallback, improved compatibility, and a redesigned CLI.

## ✨ Features
🔍 Subdomain Enumeration

Uses subfinder to enumerate subdomains.

## 🌐 DNS Resolution

Uses dnsx with:

* System resolvers

* If empty → automatic fallback to custom or /etc/resolvers.txt

## 🚀 Port Scanning

Uses naabu to detect open ports.

## 🧪 HTTP Probing

Uses httpx to identify live hosts and extract title + status code.

## 🕸️ Crawling

Uses katana to crawl discovered hosts.

## 🔥 BurpSuite


Used in:
✔ subfinder
✔ dnsx
✔ naabu
✔ httpx
✔ katana

## 🤖 LLM Analysis (Gemini)

Security review using Google Gemini LLM:

```--llm-backend gemini --gemini-key <API_KEY>```

## 💻 Interactive Console

Start the REPL:

```./run.sh --interactive```


Then run:
```
toolchain> run example.com
toolchain> llm analyze
toolchain> quit
```
## 📦 Installation

Ensure ProjectDiscovery tools exist in your PATH:
``
subfinder
dnsx
naabu
httpx
katana
``

Example installation (Go-based):
``
go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
go install -v github.com/projectdiscovery/dnsx/cmd/dnsx@latest
go install -v github.com/projectdiscovery/naabu/v2/cmd/naabu@latest
go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest
go install -v github.com/projectdiscovery/katana/cmd/katana@latest
``

Ensure ```~/go/bin``` is in your PATH.

## 🚀 Usage
### Basic Scan
``./run.sh run target.com`` 

### Use BurpSuite Proxy
``./run.sh --proxy 127.0.0.1:8080 run target.com
``

Tools internally run like:

``-proxy http://127.0.0.1:8080``

### Use LLM Mode (Gemini)
./run.sh --llm-backend gemini --gemini-key AIzaSyXXXX run target.com

### Combine Everything
``
./run.sh --proxy 127.0.0.1:8080 \
         --llm-backend gemini \
         --gemini-key <KEY> \
         run target.com
``
Interactive Console
``./run.sh --interactive
``
## 📁 Output Structure

Outputs go into:

``enum_results/<target>/``


Files include:
``
subfinder.txt
dnsx.txt
naabu.txt
httpx.txt
katana.txt
summary.json
``
## 🧠 LLM Analysis Mode

After a scan:
```
toolchain> llm analyze
```

It uses the Gemini API to produce security insights such as:

* attack surface summary

* possible vulnerabilities

* misconfigurations

* risky endpoints

* prioritization suggestions

## 🔧 Proxy Details

When using:

``--proxy 127.0.0.1:8080
``

The tool automatically converts it into:
``
http://127.0.0.1:8080
``

And injects into all tools via:
``
-proxy http://127.0.0.1:8080
``

It also exports:
``
HTTP_PROXY
HTTPS_PROXY
http_proxy
https_proxy
``
## 📝 Example Full Workflow
``
./run.sh --proxy 127.0.0.1:8080 run example.com
cat enum_results/example.com/httpx.txt
./run.sh --interactive
toolchain> llm analyze
``
## 🛡️ Requirements

* Python 3.10+

* All ProjectDiscovery tools installed

* Optional: Google Gemini API Key for LLM analysis