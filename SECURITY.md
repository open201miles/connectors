# Security Policy / Sicherheitsrichtlinie

> **Response times:** This is a small open-source project. All response times named in this repository are goals, not commitments.
>
> **Antwortzeiten:** Dies ist ein kleines Open-Source-Projekt. Alle in diesem Repository genannten Antwortzeiten sind Ziele, keine Zusagen.

**Project:** `connectors` (`ellmos-connectors`)
**Ecosystem:** [ellmos-ai](https://github.com/ellmos-ai)
**Umbrella:** [open-bricks](https://github.com/open-bricks)
**Last Updated:** 2026-09-14

---

## Supported Versions / Unterstützte Versionen

| Version | Supported / Unterstützt | Status |
|:---|:---|:---|
| `1.2.x` | :white_check_mark: Yes | Current Active Release Line |
| `1.1.x` | :white_check_mark: Yes | Maintenance Release Line |
| `< 1.1.0` | :x: No | End of Life / Upgrade Recommended |

---

## Reporting a Vulnerability / Sicherheitslücke Melden

If you discover a security vulnerability in this project, please do **not** put vulnerability details into a public GitHub issue. / Bitte **keine** Schwachstellendetails in ein öffentliches GitHub-Issue schreiben.

### Preferred Channels / Bevorzugte Meldewege

1. **GitHub Security Advisory (Recommended / Empfohlen):**
   Open a private advisory via [GitHub Security Advisories](https://github.com/open201miles/connectors/security/advisories/new).
2. **Fallback if the advisory link shows no reporting form / Ausweichweg, falls der Link kein Meldeformular zeigt** (private reporting is not enabled for this repository / private Meldungen sind für dieses Repository nicht aktiviert):
   Open a [detail-free security contact request](https://github.com/open201miles/connectors/issues/new?title=Security%20contact%20request) that contains only the words "Security contact request" - no vulnerability details, logs, paths or data. A maintainer will then arrange a private channel. / Eine detailfreie Anfrage eröffnen, die nur „Security contact request“ enthält; ein Maintainer vereinbart dann einen vertraulichen Kanal.
   There is currently no monitored security mailbox; please do not report by e-mail. / Derzeit gibt es kein überwachtes Sicherheitspostfach; bitte nicht per E-Mail melden.

### Information to Provide / Erforderliche Angaben

Please include as much detail as possible in the private advisory or channel:
- Type of vulnerability (e.g., credential exposure, SSRF, command injection, path traversal)
- Affected connector module (`telegram_connector.py`, `discord_connector.py`, `signal_connector.py`, `slack_connector.py`, `imessage_connector.py`, etc.)
- Step-by-step reproduction instructions and minimal proof-of-concept
- Potential impact and threat model
- Suggested mitigation or patch (if available)

### Response Targets / Reaktionsziele

- **Acknowledgment:** Within 48 hours (Empfangsbestätigung innerhalb von 48 Stunden)
- **Initial Assessment & Triage:** Within 5 business days (Ersteinschätzung innerhalb von 5 Werktagen)
- **Fix & Advisory Release:** Coordinated disclosure following verified resolution

These are best-effort maintainer targets, not a contractual guarantee. / Dies sind Best-Effort-Ziele der Maintainer, keine vertragliche Zusage.

---

## Security Guarantees & Token Architecture / Sicherheitsgarantien & Token-Architektur

1. **Zero Runtime Secret Persistence:**
   `connectors` never writes API tokens, bot credentials, or session data to disk or persistent state stores.
2. **Repr & Log Leak Prevention:**
   `ConnectorConfig.auth_config` is defined with `field(repr=False)`. All connector classes ensure their `__repr__()` implementations mask secrets and only expose identifier and status metadata.
3. **Pluggable Secret Resolution:**
   Secrets can be resolved via environment variables (`os.environ`), `.env` files, or through the decoupled `SecretAdapter` interface for external key vaults.
4. **Injection Safety:**
   Process invocations in `SignalConnector` and `iMessageConnector` strictly pass arguments as structured arrays to `subprocess.run` (without `shell=True`) to prevent shell injection.
5. **Zero Mandatory Runtime Dependencies:**
   The core library relies exclusively on Python standard library modules (`urllib`, `json`, `threading`, `subprocess`, `sqlite3`, etc.), minimizing supply-chain attack surfaces.
6. **Local Platform & SQLite Isolation:**
   `iMessageConnector` queries local macOS `chat.db` in read-only mode using strict parameterized queries, never modifies database records, and immediately fails closed with safe status on non-Darwin platforms.
7. **Encrypted Transport:**
   All HTTP-based connectors (`SlackConnector`, `TelegramConnector`, `DiscordConnector`, `WhatsAppConnector`, `WebhookConnector`, `HomeAssistantConnector`) enforce TLS/HTTPS endpoints.

---

## Out-of-Scope / Nicht im Sicherheitsbereich

- Third-party platform infrastructure outages or security incidents (Slack, Telegram, Discord, Meta WhatsApp, Signal Network, Home Assistant).
- Vulnerabilities within external system binaries such as `signal-cli` (report upstream to [AsamK/signal-cli](https://github.com/AsamK/signal-cli)).
- Insecure storage of secrets in user code, configuration files, or environment variable management outside this library's boundaries.
