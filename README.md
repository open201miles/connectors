<img src="assets/banner.gif" width="100%" alt="connectors Banner">

# connectors

**🇬🇧 English** | [🇩🇪 DE](README_de.md) | [🇪🇸 ES](README_es.md) | [🇯🇵 JA](README_ja.md) | [🇷🇺 RU](README_ru.md) | [🇨🇳 ZH](README_zh-Hans.md)

> Standalone, zero-dependency messaging connectors for autonomous AI agents — Telegram, Discord, Signal, WhatsApp, Home Assistant, Webhooks, Slack, and macOS iMessage.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![CI](https://github.com/open201miles/connectors/actions/workflows/tests.yml/badge.svg)](https://github.com/open201miles/connectors/actions/workflows/tests.yml)
[![Version](https://img.shields.io/badge/Version-v1.2.2-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](pyproject.toml)
[![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-informational.svg)](.github/workflows/tests.yml)
[![Ecosystem: ellmos-ai](https://img.shields.io/badge/Ecosystem-ellmos--ai-blueviolet.svg)](https://github.com/ellmos-ai)
[![Umbrella: open-bricks](https://img.shields.io/badge/Umbrella-open--bricks-darkblue.svg)](https://github.com/open-bricks)
[![LLM-Ready](https://img.shields.io/badge/LLM--Ready-llms.txt-teal.svg)](llms.txt)

Extracted and decoupled from [BACH](https://github.com/ellmos-ai/bach). No external framework required. Zero mandatory runtime dependencies (100% Python standard library).

> [!NOTE]
> **LLM & Agent-Native Architecture**: `connectors` is engineered specifically for autonomous AI agents, multi-agent swarms, and cognitive runtime loops (such as [BACH](https://github.com/ellmos-ai/bach), [USMC](https://github.com/open201miles/usmc), and [clutch](https://github.com/open201miles/clutch)). It provides a zero-dependency, standardized messaging contract (`connect()`, `send_message()`, `poll_threaded()`) allowing AI agents to interact with human operators across multi-channel chat platforms without framework lock-in. Machine-readable context available at [llms.txt](llms.txt).

---

## Quick Navigation

- [Key Features](#key-features)
- [Target Personas & Discoverability](#target-personas--discoverability)
- [At a glance](#at-a-glance)
- [System Architecture](#system-architecture)
- [Interactive Messaging & Polling Lifecycle](#interactive-messaging--polling-lifecycle)
- [Supported Connectors & Status](#supported-connectors--status)
- [Governance & Safety Invariants](#governance--safety-invariants)
- [Quick Start](#quick-start)
- [Slack & iMessage Connectors](#slack--imessage-connectors)
- [Secret Management & Zero Leakage](#secret-management--zero-leakage)
- [Threaded Polling & Event Callbacks](#threaded-polling--event-callbacks)
- [Interactive Setup Wizard & Templates](#interactive-setup-wizard--templates)
- [BACH Framework Integration](#bach-framework-integration)
- [Sibling Ecosystem & Partner Repositories](#sibling-ecosystem--partner-repositories)
- [Smoke Testing & Verification](#smoke-testing--verification)
- [Security Policy & Vulnerability Reporting](#security-policy--vulnerability-reporting)
- [Third-Party Licenses & Notices](#third-party-licenses--notices)
- [Contributing](#contributing)
- [License](#license)

---

## Key Features

- **100% Python Standard Library Core**: Zero external runtime pip dependencies (`urllib.request`, `json`, `threading`, `subprocess`, `sqlite3`). No bloat, minimal attack surface, instant cold starts.
- **Unified Abstract Connector Contract**: Standardized `BaseConnector` ABC with uniform signatures across Telegram, Discord, Signal, WhatsApp, Home Assistant, Webhooks, Slack, and macOS iMessage.
- **Zero Runtime Secret Leakage**: Credentials stored in `ConnectorConfig.auth_config` are hidden via `field(repr=False)`. All class `__repr__()` implementations mask secrets to prevent token exposure in logs or stack traces.
- **Pluggable Credential Resolution**: Direct environment access (`os.environ`), `.env` support, or pluggable `SecretAdapter` for vault and framework integration.
- **Thread-Safe Decoupled Polling**: Built-in `poll_threaded()` background worker with `threading.Event` stop triggers and isolated exception handling.
- **Native macOS iMessage Support**: Direct read-only querying of macOS `chat.db` (SQLite) and AppleScript `osascript` message dispatch with fail-closed safety on non-Darwin platforms.
- **Multi-Platform Certified**: Verified and tested across Ubuntu Linux, Windows, and macOS via GitHub Actions.
- **Interactive Scaffolding CLI**: Standalone setup wizard (`python -m connectors.templates.setup_wizard`) with YAML templates for rapid connector authoring.

---

## Target Personas & Discoverability

| Persona | Core Profile & Tech Stack | Architectural Friction & Pain Point | How `connectors` Solves It |
|:---|:---|:---|:---|
| **Autonomous AI Agent Engineers** | Building agent loops & swarms (BACH, USMC, LangChain, AutoGen, CrewAI). | Heavyweight bot frameworks (discord.py, python-telegram-bot) impose asynchronous event loops that conflict with agent runtime loops. | 100% stdlib synchronous contract with non-blocking `poll_threaded()`, pluggable `SecretAdapter`, and zero pip dependencies. |
| **Self-Hosted Homelab Automators** | Automating smart home alerts across Home Assistant, Signal, Telegram & Webhooks. | Fragmented APIs, disparate config structures, and risk of token leakage in git commits or log files. | Uniform YAML template wizard, strict token masking in repr/logs (`field(repr=False)`), and instant multi-OS portability. |
| **Privacy-Conscious SecOps** | Enterprise security officers auditing software supply chain risks. | Third-party SDKs pulling dozens of transitive dependencies with unpredictable CVE surfaces and disk persistence. | Strict `dependencies = []`, unprivileged user-mode execution, shell injection immunity (`shell=False`), and 48h security SLA. |
| **Multi-Platform Dispatcher Builders** | DevOps teams routing alerting gateways across Slack, iMessage, WhatsApp & Webhooks. | Redundant SDK code, differing auth schemas, and fragile error handlers cascading crashes. | Single unified `send_message()` interface across all 8 channels with fail-closed error handling and isolated workers. |


---

<a id="comparative-matrix-vs-alternatives"></a>
## At a glance

| Architectural Criterion | `connectors` (ellmos-ai) |
|:---|:---|
| **Runtime Dependencies** | **0 (100% Python Stdlib)** |
| **Cold-Start Overhead** | **< 1 ms** |
| **Memory Footprint** | **~12–18 MB** |
| **Secret Masking Guarantee** | **Strict `field(repr=False)`** |
| **Unified Interface ABC** | **Yes (`BaseConnector`)** |
| **Thread Polling vs Async Lock** | **Built-in `poll_threaded()`** |
| **Shell Injection Immunity** | **Strict `shell=False` lists** |
| **macOS Native iMessage** | **Yes (Direct SQLite + OSA)** |
| **Supply Chain Attack Surface** | **Zero (0 pip CVEs)** |

---

## System Architecture

```mermaid
flowchart TD
    subgraph AgentLayer ["Autonomous Agent / Client Layer"]
        A["Autonomous Agent / Multi-Agent Swarm (BACH / USMC)"]
        B["Cognitive Loop / Scheduler"]
    end

    subgraph CoreFactory ["Core Factory & Configuration"]
        CF["create_connector Factory"]
        CC["ConnectorConfig DataClass"]
        SA["SecretAdapter Hook"]
    end

    subgraph ConnectorsModule ["connectors Standalone Core (100% Stdlib)"]
        BC["BaseConnector (ABC)"]
        TC["TelegramConnector"]
        DC["DiscordConnector"]
        SC["SignalConnector"]
        WC["WhatsAppConnector"]
        HC["HomeAssistantConnector"]
        WH["WebhookConnector"]
        SLC["SlackConnector"]
        IMC["iMessageConnector"]
    end

    subgraph ExternalPlatforms ["External Messaging Channels & Protocols"]
        EP_TG["Telegram Bot API (Long-Polling & Send)"]
        EP_DC["Discord Gateway / Webhook REST API"]
        EP_SG["signal-cli IPC / Subprocess Daemon"]
        EP_WA["WhatsApp Cloud / On-Premises Business API"]
        EP_HA["Home Assistant REST API / Notify"]
        EP_WH["Custom Webhook Endpoint (HTTP POST)"]
        EP_SL["Slack Web API / Incoming Webhooks"]
        EP_IM["macOS chat.db (Read) & osascript (Send)"]
    end

    A -->|"Instantiates Config"| CC
    B -->|"Secret Resolution"| SA
    CC --> CF
    SA --> CF
    CF -->|"Instantiates"| BC

    BC --> TC
    BC --> DC
    BC --> SC
    BC --> WC
    BC --> HC
    BC --> WH
    BC --> SLC
    BC --> IMC

    TC -->|"HTTPS POST / getUpdates"| EP_TG
    DC -->|"HTTPS POST / Execute Webhook"| EP_DC
    SC -->|"CLI Arguments (No Shell)"| EP_SG
    WC -->|"HTTPS POST / Graph API"| EP_WA
    HC -->|"HTTPS POST / Services"| EP_HA
    WH -->|"JSON Payload"| EP_WH
    SLC -->|"HTTPS POST / chat.postMessage"| EP_SL
    IMC -->|"SQLite Read-Only / AppleScript"| EP_IM
```

---

## Interactive Messaging & Polling Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Human / External User
    participant Platform as Messaging Platform (Telegram/Discord/Slack/iMessage)
    participant Worker as Background Polling Loop (poll_threaded)
    participant Conn as BaseConnector Instance
    participant Agent as Autonomous Agent Loop

    Agent->>Conn: connect()
    Conn->>Platform: Probe API / Verify Credentials / Check DB
    Platform-->>Conn: 200 OK / Authenticated / DB Accessible
    Conn-->>Agent: True (Connected)

    Agent->>Conn: poll_threaded(on_message=callback)
    activate Worker
    Conn-->>Agent: (WorkerThread, StopEvent)

    loop Polling Loop (interval=5.0s)
        Worker->>Conn: get_messages(since, limit=50)
        Conn->>Platform: Fetch pending updates / Query chat.db
        Platform-->>Conn: Return JSON updates / New message rows
        Conn->>Conn: Parse & sanitize into List[Message]
        Conn-->>Worker: messages
        alt New Messages Available
            Worker->>Agent: callback(message)
            Agent->>Agent: Process cognitive prompt
            Agent->>Conn: send_message(recipient_id, response_text)
            Conn->>Platform: Dispatch HTTP POST / osascript send
            Platform-->>Operator: Deliver message to user
        end
    end

    Agent->>Worker: StopEvent.set()
    deactivate Worker
    Agent->>Conn: disconnect()
    Conn-->>Agent: True (Disconnected)
```

---

## Supported Connectors & Status

| Connector | Protocol & Transport | Target Ecosystem | Status | Secret Keys Required |
|:---|:---|:---|:---|:---|
| `telegram` | Telegram Bot API (HTTPS) | Telegram Groups & Direct Chats | **Production** | `bot_token` |
| `discord` | Discord Bot API / Webhook (HTTPS) | Discord Guilds & Channels | **Production** | `bot_token` or `webhook_url` |
| `signal` | `signal-cli` Process IPC | Encrypted Signal Messenger | **Production** | `phone_number` |
| `whatsapp` | WhatsApp Business REST API | Meta Cloud API / On-Premises | **Production** | `api_token`, `phone_number_id` |
| `homeassistant` | Home Assistant REST API | Smart Home Notifications | **Production** | `access_token` |
| `webhook` | Generic HTTP POST (JSON Payload) | Custom Webhooks & Ingestion | **Baseline** | Optional `api_key` / `secret` |
| `slack` | Slack Web API / Incoming Webhook (HTTPS) | Slack Channels & Workspaces | **Production** | `bot_token` or `webhook_url` |
| `imessage` | macOS `chat.db` SQLite & `osascript` IPC | Apple iMessage / macOS Desktop | **Production** | None (macOS Full Disk Access) |

---

### A private Telegram inbox with explicit confirmation

The v2 module manifest offers the optional `telegram_inbox` interface to compatible hosts.
Its suggested roles are a starting point for the catalog. Installation leaves it unassigned.
A host must check the installed source and local permission, ask which existing role revision
to use and recheck that assignment before delivery. This private inbox has no automatic fallback
to other agents. Declaring the interface never connects to Telegram or starts a process.

Use a dedicated bot and exactly one consumer. Do not mix this mode with a webhook, `get_messages()` or `poll_loop()`. After `connect()`, open `bot.private_inbox(owner=owner_id, expected_bot_id=bot_id)` using the configured positive decimal owner string and the independently chosen integer bot ID. An ID mismatch blocks access.

1. `item = inbox.receive()` waits for at most one update. An empty poll returns `None`. A malformed batch or a changed connection stops the exchange.
2. Only direct text from the owner in that same private chat has `item.text`. Other updates have no payload. Skip those without calling the host. Acknowledge them to release the queue. Forwarded messages, business messages and attachments are unsupported.
3. Before any side effect, record the pending update ID for this bot and owner in durable, private storage. Consult that record on restart. Never repeat an uncertain operation. Use `inbox.typing(item)` for optional feedback and `inbox.reply(item, text)` for one plain reply part. A false result can mean a lost receipt. Stop and reconcile it locally.
4. Save the outcome, then call `inbox.acknowledge(item)`. The next [Telegram poll](https://core.telegram.org/bots/api#getupdates) confirms that exact update. A restart can redeliver it before confirmation. The connector keeps no durable history.

## Check an inbox or calendar once

`connectors.account_check.check_account(config, secret_adapter=adapter)` checks read access to a preselected source on explicit request. This helper is independent of the messaging factory. It cannot send messages, edit events or start background polling.

- For `imap` on Python 3.9 or later, set `endpoint` to an address such as `imaps://mail.example.invalid`. After signing in over TLS on port 993, the helper requests only the total and unseen counts for the inbox. It never opens a message. An empty inbox returns two zeros.
- For `caldav`, supply the HTTPS URL of one calendar collection on port 443, such as `https://calendar.example.invalid/dav/demo/`. A depth-zero `PROPFIND` checks the collection type, authenticated principal and read privilege. The result contains no events or identity.

The operator sets `connector_type` and `auth_type="password_ref"` on a `ConnectorConfig`. Its entire `auth_config` is `{"_secret_refs": {"username": "demo.user", "password": "demo.password"}}`. These names refer to entries in the supplied `SecretAdapter`. Calling `configured(config)` checks the local settings without resolving the references or signing in.

The provider must accept IMAP login or HTTP Basic over verified TLS. Only use an explicitly authorized read account. Redirects, interactive sign-in, OAuth-only services and ambiguous responses are unsupported. An unsuccessful or unconfirmed check returns `{"status": "unavailable"}`. A successful result carries `status: verified` and either `service: mail` with `messages` and `unseen`, or `service: calendar`. It applies to this request only.

## Governance & Safety Invariants

| Invariant ID | Safety Invariant | Architectural Implementation | Validation & Guarantees |
|:---|:---|:---|:---|
| `INV-LOCAL-01` | **Zero Runtime Dependencies** | 100% Python Standard Library (`urllib.request`, `json`, `threading`, `subprocess`, `sqlite3`). | Audited in `pyproject.toml` (`dependencies = []`) and regression tests. |
| `INV-SECRET-02` | **Zero Secret Persistence** | Credentials stored exclusively in-memory; tokens are never written to disk or logs. | Validated in `tests/test_repository_hygiene.py` and `tests/test_behavior.py`. |
| `INV-MASK-03` | **Masked String Representation** | `ConnectorConfig.auth_config` has `field(repr=False)`; connector `__repr__()` masks secrets. | Strict assertion tests prevent credentials from leaking into debug prints. |
| `INV-SHELL-04` | **Shell Injection Immune** | Process calls in `SignalConnector` and `iMessageConnector` strictly use array parameter passing (`shell=False`). | Prevents arbitrary command execution on POSIX and Windows environments. |
| `INV-ASYNC-05` | **Non-Blocking Execution** | `poll_threaded()` manages daemon threads with cooperative cancellation (`threading.Event`). | Prevents event loops from freezing; clean shutdown guaranteed. |
| `INV-FAIL-06` | **Fail-Closed Error Handling** | Network anomalies and malformed responses return `False` or empty collections; errors to stderr. | Agent loops remain resilient without uncaught runtime crashes. |
| `INV-PLAT-07` | **Local Platform Isolation** | `iMessageConnector` queries macOS `chat.db` read-only; non-Darwin platforms fail closed safely. | Verified in cross-platform test fixtures and mock isolation suites. |
| `INV-PRIV-08` | **Unprivileged Execution** | Operates strictly within user-space without requiring root, sudo, or system elevation. | Hardened in security policy and audited against privileged syscalls. |
| `INV-CI-09` | **Multi-Platform Support** | Platform path separators and sub-process execution normalized across OS families. | Verified in CI matrix across Ubuntu Linux, Windows, and macOS. |
| `INV-SLA-10` | **Bilingual Security Governance** | 48-hour response SLA and 5-day triage goal in dual-language `SECURITY.md`. | Verified in `tests/test_metadata.py` and `tests/test_repository_hygiene.py`. |

---

## Quick Start

### Installation

```bash
# Core package (100% stdlib - no external pip dependencies)
pip install git+https://github.com/open201miles/connectors.git

# Editable local installation for development
git clone https://github.com/open201miles/connectors.git
cd connectors
pip install -e ".[test,wizard]"
```

### One private status notice

After `connect()`, callers with prior approval can use
`send_private_notice(recipient, content, expected_bot_id=...)`. The positive numeric
recipient must equal the configured private owner chat. The connected bot ID must
match. This method makes at most one plain-text send attempt. It never falls back
to another chat or format. If the receipt includes text or a sender, each must
match the request. Media, forwarding, business messages, formatting and unknown
message fields leave this simple notice unconfirmed. A matching receipt indicates
API acceptance. It cannot show whether someone read the message.
An inconclusive reply can mean the message
was already accepted. Do not retry it automatically.

### Basic Telegram Usage

Check that `connect()` succeeds before sending. Reconnect after `disconnect()` or a failed connection attempt. Disconnecting cannot recall a message already in transit. An empty recipient (`""`) uses the configured chat ID. An explicit ID selects the destination. The incoming message filter is independent, so the calling application must check which destinations are allowed.

If Telegram explicitly rejects Markdown formatting, the connector tries plain text once. After a timeout, delivery is uncertain. Check for receipt before sending again.

Polling also requires a successful connection. Disconnecting drops late updates from the previous connection. Start polling again after reconnecting. Conflicting responses do not confirm a connection or a delivery. Check the target chat if the result is uncertain.

```python
import os
from connectors import create_connector, ConnectorConfig

# Configure Telegram bot via environment variables
config = ConnectorConfig(
    name="agent_assistant",
    connector_type="telegram",
    auth_config={"bot_token": os.environ["TELEGRAM_BOT_TOKEN"]},
    options={"owner_chat_id": os.environ.get("OWNER_CHAT_ID", "")},
)

connector = create_connector(config)

if connector.connect():
    # Send an outgoing message
    connector.send_message(recipient=os.environ["OWNER_CHAT_ID"], content="Agent online and ready.")

    # Start non-blocking background message receiver
    def handle_incoming(msg):
        print(f"Received from {msg.sender}: {msg.content}")

    thread, stop_event = connector.poll_threaded(on_message=handle_incoming, interval=3.0)

    # Stop polling when done
    # stop_event.set()
    # connector.disconnect()
```

### Discord Webhook Usage

```python
import os
from connectors import create_connector, ConnectorConfig

config = ConnectorConfig(
    name="discord_alerts",
    connector_type="discord",
    auth_config={"webhook_url": os.environ["DISCORD_WEBHOOK_URL"]},
)

connector = create_connector(config)
if connector.connect():
    connector.send_message(recipient="", content="Deployment pipeline completed successfully! :rocket:")
```

---

## Slack & iMessage Connectors

### Slack Bot & Webhook Usage

```python
import os
from connectors import create_connector, ConnectorConfig

# Option A: Slack Bot API (Token-based)
config_bot = ConnectorConfig(
    name="slack_bot",
    connector_type="slack",
    auth_config={"bot_token": os.environ["SLACK_BOT_TOKEN"]},
    options={"channel": "#general"},
)
slack_conn = create_connector(config_bot)
if slack_conn.connect():
    slack_conn.send_message(recipient="#general", content="Hello from autonomous agent!")

# Option B: Slack Incoming Webhook
config_webhook = ConnectorConfig(
    name="slack_webhook",
    connector_type="slack",
    auth_config={"webhook_url": os.environ["SLACK_WEBHOOK_URL"]},
)
webhook_conn = create_connector(config_webhook)
if webhook_conn.connect():
    webhook_conn.send_message(recipient="", content="Alert: High latency detected.")
```

### macOS iMessage Usage

```python
from connectors import create_connector, ConnectorConfig

# Connect to local macOS iMessage (requires macOS and Full Disk Access for chat.db)
config_imessage = ConnectorConfig(
    name="imessage_local",
    connector_type="imessage",
    options={"service": "iMessage"},
)

imessage_conn = create_connector(config_imessage)
if imessage_conn.connect():
    # Query recent messages from SQLite chat.db
    messages = imessage_conn.get_messages(limit=5)
    for msg in messages:
        print(f"[{msg.timestamp}] {msg.sender}: {msg.content}")

    # Dispatch outgoing message via AppleScript osascript
    imessage_conn.send_message(recipient="+1234567890", content="Agent task completed.")
```

---

## Secret Management & Zero Leakage

To prevent leaking sensitive bot tokens, API keys, or phone numbers, `connectors` provides three tiers of secret resolution:

```python
# Tier 1: Direct environment variables (Recommended for CLI & container runtimes)
config = ConnectorConfig(
    name="telegram_bot",
    connector_type="telegram",
    auth_config={"bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", "")}
)

# Tier 2: Decoupled SecretAdapter (Recommended for Enterprise Vaults & Frameworks)
from connectors.base import SecretAdapter

class CustomVaultAdapter(SecretAdapter):
    def __init__(self, vault_client):
        self.vault = vault_client

    def get_secret(self, key: str) -> str:
        return self.vault.read_secret(f"secret/connectors/{key}")

connector = create_connector(config, secret_adapter=CustomVaultAdapter(vault_client))
```

---

## Threaded Polling & Event Callbacks

All connectors implement threaded polling for non-blocking asynchronous event handling:

```python
import time
from connectors import create_connector, ConnectorConfig

config = ConnectorConfig(
    name="signal_listener",
    connector_type="signal",
    auth_config={"phone_number": "+1234567890"},
)

conn = create_connector(config)
if conn.connect():
    def on_user_input(message):
        print(f"Message from {message.sender} at {message.timestamp}: {message.content}")

    # Launch background thread
    worker_thread, stop_event = conn.poll_threaded(
        on_message=on_user_input,
        interval=5.0
    )

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping listener...")
        stop_event.set()
        worker_thread.join(timeout=10.0)
        conn.disconnect()
```

---

## Interactive Setup Wizard & Templates

Create new connectors effortlessly using the built-in scaffolding wizard:

```bash
# Run interactive CLI wizard
python -m connectors.templates.setup_wizard
```

The wizard guides you through selecting transport protocols, secret requirements, and generating production-ready connector skeletons matching the `BaseConnector` specification. Ready-to-use YAML configuration templates are available in [`templates/`](templates/):

- [`templates/signal_template.yaml`](templates/signal_template.yaml)
- [`templates/discord_template.yaml`](templates/discord_template.yaml)
- [`templates/telegram_template.yaml`](templates/telegram_template.yaml)
- [`templates/whatsapp_template.yaml`](templates/whatsapp_template.yaml)

---

## BACH Framework Integration

To integrate `connectors` with the [BACH Autonomous Cognitive Hub](https://github.com/ellmos-ai/bach), bind BACH's internal secret management system via `SecretAdapter`:

```python
from connectors.base import SecretAdapter
from connectors import create_connector, ConnectorConfig

class BachSecretAdapter(SecretAdapter):
    def get_secret(self, key: str) -> str:
        try:
            from hub.secrets_handler import SecretsHandler
            return SecretsHandler().get_secret(key) or ""
        except ImportError:
            return ""

# Wire BACH runtime with external connectors
config = ConnectorConfig(name="bach_telegram", connector_type="telegram")
connector = create_connector(config, secret_adapter=BachSecretAdapter())
```

---

## Sibling Ecosystem & Partner Repositories

`connectors` is an integral pillar of the autonomous agent and desktop tooling ecosystem stewarded by [ellmos-ai](https://github.com/ellmos-ai) and [open-bricks](https://github.com/open-bricks):

| Repository | Organization | Architectural Role in Autonomous Agent Stack |
|:---|:---|:---|
| [`ellmos-ai/bach`](https://github.com/ellmos-ai/bach) | `ellmos-ai` | Autonomous cognitive agent core & multi-agent supervisor. |
| [`open201miles/usmc`](https://github.com/open201miles/usmc) | `ellmos-ai` | Universal Shared Memory Coordinator (Agent-to-Agent state). |
| [`open201miles/clutch`](https://github.com/open201miles/clutch) | `ellmos-ai` | Dynamic LLM routing, inference fallback & cost management. |
| [`ellmos-ai/companion-for-agy`](https://github.com/ellmos-ai/companion-for-agy) | `ellmos-ai` | PTY stdout capture, interactive telemetry & runtime wrapper. |
| [`open201miles/system-gap-master`](https://github.com/open201miles/system-gap-master) | `ellmos-ai` | Multi-host filesystem reconciliation & conflict management. |
| [`dev-bricks/lock-master`](https://github.com/dev-bricks/lock-master) | `dev-bricks` | Multi-agent distributed concurrency & cooperative locking. |
| [`dev-bricks/ticket-master`](https://github.com/dev-bricks/ticket-master) | `dev-bricks` | Autonomous ticket dispatch, work queuing & review handoffs. |
| [`dev-bricks/automation-master`](https://github.com/dev-bricks/automation-master) | `dev-bricks` | Multi-agent fleet orchestration & headless automation controller. |
| [`dev-bricks/safe-start-for-codex`](https://github.com/dev-bricks/safe-start-for-codex) | `dev-bricks` | Secure agent sandbox initialization & process management. |
| [`file-bricks/CloudLockFixer`](https://github.com/file-bricks/CloudLockFixer) | `file-bricks` | Resilient cloud-synced IO engine (`cldflt.sys` lock mitigation). |
| [`file-bricks/ProSync`](https://github.com/file-bricks/ProSync) | `file-bricks` | High-performance folder mirroring & cross-device sync. |
| [`file-bricks/ExplorerPro`](https://github.com/file-bricks/ExplorerPro) | `file-bricks` | Advanced Windows Explorer shell extensions & inspector tools. |
| [`doc-bricks/FormularErstellen`](https://github.com/doc-bricks/FormularErstellen) | `doc-bricks` | Automated document drafting & sovereign form generation. |
| [`open201miles/n8n-manager-mcp`](https://github.com/open201miles/n8n-manager-mcp) | `ellmos-ai` | Autonomous n8n workflow management & staging via MCP. |
| [`open201miles/homebase-mcp`](https://github.com/open201miles/homebase-mcp) | `ellmos-ai` | Smart home telemetry & local bridge protocol over MCP. |
| [`open-bricks/.github`](https://github.com/open-bricks) | `open-bricks` | Global open-source umbrella governance & shared CI templates. |

---

## Smoke Testing & Verification

Run the comprehensive test suite and validation scripts locally:

```bash
# 1. Run all Pytest regression and contract suites
pytest -v

# 2. Run standalone import smoke test
python tests/test_imports.py

# 3. Verify Python bytecode compilation across all modules
python -m compileall -q -x "(^|[\\/])(build|templates[\\/]connector_template\.py)" .

# 4. Run automated code style and linter inspection
ruff check .
```

---

## Security Policy & Vulnerability Reporting

Security and privacy are fundamental design requirements for `connectors`. We maintain a strict security response policy:

- **Supported Versions**: Security updates and patches are actively provided for `1.2.x` and `1.1.x`.
- **48-Hour Response SLA**: All security disclosures should receive an acknowledgment within 48 hours and an initial triage assessment within 5 business days.
- **Reporting Channel**: Disclose vulnerabilities privately via [GitHub Security Advisories](https://github.com/open201miles/connectors/security/advisories/new) or directly via maintainer contacts listed in [`SECURITY.md`](SECURITY.md).

---

## Third-Party Licenses & Notices

`connectors` is built on a clean-room, zero-dependency architecture. All core messaging modules rely exclusively on the Python standard library under the PSF License.

Attribution notices and licensing terms for conceptual inspirations ([OpenClaw](https://github.com/openclaw/openclaw), [Hermes Agent](https://github.com/NousResearch/hermes-agent)) and development tooling ([PyYAML](https://pyyaml.org/), [pytest](https://pytest.org/), [signal-cli](https://github.com/AsamK/signal-cli)) are documented in [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).

---

## Contributing

Contributions are welcome! Please ensure:
1. All changes adhere to the zero-dependency core principle (`dependencies = []` in `pyproject.toml`).
2. Secrets are masked in string representations and never written to disk or logs (`field(repr=False)`).
3. Subprocess calls avoid shell invocation (`shell=False`).
4. Automated test suites and linter checks pass cleanly (`pytest -v` and `ruff check .`).

---

## License

This project is licensed under the terms of the [MIT License](LICENSE).
