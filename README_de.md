<img src="assets/banner.gif" width="100%" alt="connectors Banner">

# connectors

[🇬🇧 EN](README.md) | **🇩🇪 Deutsch** | [🇪🇸 ES](README_es.md) | [🇯🇵 JA](README_ja.md) | [🇷🇺 RU](README_ru.md) | [🇨🇳 ZH](README_zh-Hans.md)

> Standalone, abhängigkeitsfreie Messaging-Connectoren für autonome KI-Agenten — Telegram, Discord, Signal, WhatsApp, Home Assistant, Webhooks, Slack und macOS iMessage.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![CI](https://github.com/open201miles/connectors/actions/workflows/tests.yml/badge.svg)](https://github.com/open201miles/connectors/actions/workflows/tests.yml)
[![Version](https://img.shields.io/badge/Version-v1.2.2-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](pyproject.toml)
[![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-informational.svg)](.github/workflows/tests.yml)
[![Ecosystem: ellmos-ai](https://img.shields.io/badge/Ecosystem-ellmos--ai-blueviolet.svg)](https://github.com/ellmos-ai)
[![Umbrella: open-bricks](https://img.shields.io/badge/Umbrella-open--bricks-darkblue.svg)](https://github.com/open-bricks)
[![LLM-Ready](https://img.shields.io/badge/LLM--Ready-llms.txt-teal.svg)](llms.txt)

Extrahiert und entkoppelt aus [BACH](https://github.com/ellmos-ai/bach). Kein übergeordnetes Framework erforderlich. Null zwingende Laufzeit-Abhängigkeiten (100% Python-Standardbibliothek).

> [!NOTE]
> **LLM- & Agent-native Architektur**: `connectors` wurde speziell für autonome KI-Agenten, Multi-Agenten-Schwärme und kognitive Ausführungsschleifen (wie [BACH](https://github.com/ellmos-ai/bach), [USMC](https://github.com/open201miles/usmc) und [clutch](https://github.com/open201miles/clutch)) entwickelt. Es stellt einen abhängigkeitsfreien, standardisierten Messaging-Vertrag bereit (`connect()`, `send_message()`, `poll_threaded()`), der es Agenten ermöglicht, mit menschlichen Operatoren über plattformübergreifende Chat-Kanäle ohne Framework-Lock-in zu interagieren. Maschinenlesbarer Kontext unter [llms.txt](llms.txt).

---

## Schnellnavigation

- [Hauptmerkmale](#hauptmerkmale)
- [Zielgruppen & Auffindbarkeit](#zielgruppen--auffindbarkeit)
- [Eigenschaften im Überblick](#vergleichsmatrix-gegenueber-alternativen)
- [Systemarchitektur](#systemarchitektur)
- [Interaktiver Nachrichten- & Polling-Lebenszyklus](#interaktiver-nachrichten---polling-lebenszyklus)
- [Unterstützte Connectoren & Status](#unterstuetzte-connectoren--status)
- [Governance- & Sicherheits-Invarianten](#governance---sicherheits-invarianten)
- [Schnellstart](#schnellstart)
- [Slack- & iMessage-Connectoren](#slack---imessage-connectoren)
- [Geheimnis-Verwaltung & Null Datenabfluss](#geheimnis-verwaltung--null-datenabfluss)
- [Thread-Polling & Event-Callbacks](#thread-polling--event-callbacks)
- [Interaktiver Setup-Wizard & Vorlagen](#interaktiver-setup-wizard--vorlagen)
- [BACH-Framework-Integration](#bach-framework-integration)
- [Geschwister-Ökosystem & Partner-Repositories](#geschwister-oekosystem--partner-repositories)
- [Smoke-Testing & Verifikation](#smoke-testing--verifikation)
- [Sicherheitsrichtlinie & Meldeprozess](#sicherheitsrichtlinie--meldeprozess)
- [Drittanbieter-Lizenzen & Hinweise](#drittanbieter-lizenzen--hinweise)
- [Mitwirken](#mitwirken)
- [Lizenz](#lizenz)

---

## Hauptmerkmale

- **100% Python-Standardbibliothek**: Null externe Laufzeit-Pip-Abhängigkeiten (`urllib.request`, `json`, `threading`, `subprocess`, `sqlite3`). Kein Overhead, minimale Angriffsfläche, sofortige Kaltstartfähigkeit.
- **Einheitlicher abstrakter Connector-Vertrag**: Standardisierte `BaseConnector`-Basisklasse mit konsistenten Signaturen für Telegram, Discord, Signal, WhatsApp, Home Assistant, Webhooks, Slack und macOS iMessage.
- **Null Geheimnis-Persistierung & Datenabflussschutz**: Zugangsdaten in `ConnectorConfig.auth_config` sind durch Dataclass `field(repr=False)` geschützt. Alle Klassen-`__repr__()`-Methoden maskieren Tokens, um Credential-Leaks in Protokollen oder Tracebacks zu verhindern.
- **Pluggable Credential-Resolution**: Direkter Zugriff über Umgebungsvariablen (`os.environ`), `.env`-Unterstützung oder entkoppelte `SecretAdapter`-Schnittstelle für externe Vaults.
- **Thread-sicheres, entkoppeltes Polling**: Integrierter `poll_threaded()`-Hintergrund-Worker mit `threading.Event`-Stopp-Signalisierung und isolierter Ausnahmebehandlung.
- **Native macOS iMessage-Integration**: Direktes, schreibgeschütztes Abfragen der macOS `chat.db` (SQLite) und Nachrichtenversand via AppleScript `osascript` mit sicherem Fail-Closed-Verhalten auf Nicht-Darwin-Plattformen.
- **Multi-Plattform-Zertifizierung**: Vollständig getestet und verifiziert unter Ubuntu Linux, Windows und macOS via GitHub Actions.
- **Interaktive Scaffolding-CLI**: Standalone-Setup-Assistent (`python -m connectors.templates.setup_wizard`) mit YAML-Vorlagen für schnelle Connector-Entwicklung.

---

<a id="zielgruppen--auffindbarkeit"></a>
## Zielgruppen & Auffindbarkeit

| Zielgruppe / Persona | Profil & Technologie-Stack | Typischer Schmerzpunkt / Reibung | Wie `connectors` das Problem löst |
|:---|:---|:---|:---|
| **Autonome KI-Agenten-Entwickler** | Entwicklung von Agentenschleifen & Schwärmen (BACH, USMC, LangChain, AutoGen, CrewAI). | Schwergewichtige Bot-Frameworks (discord.py, python-telegram-bot) erzwingen asynchrone Event-Loops, die mit Agenten-Laufzeiten kollidieren. | 100% Stdlib synchroner Standardvertrag mit nicht-blockierendem `poll_threaded()`, austauschbarem `SecretAdapter` und null Pip-Abhängigkeiten. |
| **Self-Hosted Homelab-Automatisierer** | Benachrichtigungen & Aktionen über Home Assistant, Signal, Telegram & Webhooks. | Fragmentierte APIs, uneinheitliche Konfigurationen und ständige Gefahr von Token-Leaks in Git-Commits oder Logdateien. | Einheitlicher YAML-Template-Wizard, strikte Token-Maskierung in Repr/Logs (`field(repr=False)`) und sofortige Multi-OS-Portabilität. |
| **Datenschutzorientierte Enterprise-SecOps** | Sicherheitsverantwortliche mit Fokus auf Software-Lieferkettenrisiken und Compliance. | Drittanbieter-SDKs ziehen Dutzende transitive Abhängigkeiten mit unvorhersehbarer CVE-Angriffsfläche und unkontrollierter Persistenz. | Strikte `dependencies = []`, unprivilegierte Ausführung im Benutzerkontext, Shell-Injection-Immunität (`shell=False`) und 48h-Sicherheits-SLA. |
| **Multi-Plattform Incident-Response-Entwickler** | DevOps-Teams für unternehmenskritische Alarmierungsketten über Slack, iMessage, WhatsApp & Webhooks. | Redundanter SDK-Code, divergierende Authentifizierungen und fragile Fehlerbehandlung, die bei Netzfehlern abstürzt. | Einheitliche `send_message()`-Schnittstelle über alle 8 Kanäle mit sicherem Fail-Closed-Verhalten und isolierten Hintergrund-Threads. |


---

<a id="vergleichsmatrix-gegenueber-alternativen"></a>
## Eigenschaften im Überblick

| Architektur-Kriterium | `connectors` (ellmos-ai) |
|:---|:---|
| **Laufzeit-Abhängigkeiten** | **0 (100% Python-Standardbibliothek)** |
| **Kaltstart-Latenz** | **< 1 ms** |
| **Speicher-Footprint** | **~12–18 MB** |
| **Geheimnis-Maskierungsgarantie** | **Striktes `field(repr=False)`** |
| **Einheitlicher ABC-Vertrag** | **Ja (`BaseConnector`)** |
| **Thread-Polling vs. Async-Zwang** | **Integriertes `poll_threaded()`** |
| **Shell-Injection-Immunität** | **Strikte `shell=False`-Listen** |
| **macOS Native iMessage** | **Ja (Direktes SQLite + OSA)** |
| **Supply-Chain-Angriffsfläche** | **Null (0 Pip-CVEs)** |

---

## Systemarchitektur

```mermaid
flowchart TD
    subgraph AgentLayer ["Autonome Agenten- & Client-Schicht"]
        A["Autonomer Agent / Multi-Agenten-Schwarm (BACH / USMC)"]
        B["Kognitive Schleife / Scheduler"]
    end

    subgraph CoreFactory ["Kern-Factory & Konfiguration"]
        CF["create_connector Factory"]
        CC["ConnectorConfig Dataclass"]
        SA["SecretAdapter Schnittstelle"]
    end

    subgraph ConnectorsModule ["connectors Standalone-Kern (100% Stdlib)"]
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

    subgraph ExternalPlatforms ["Externe Messaging-Kanäle & Protokolle"]
        EP_TG["Telegram Bot API (Long-Polling & Senden)"]
        EP_DC["Discord Gateway / Webhook REST API"]
        EP_SG["signal-cli IPC / Subprozess-Daemon"]
        EP_WA["WhatsApp Cloud / On-Premises Business API"]
        EP_HA["Home Assistant REST API / Notify"]
        EP_WH["Benutzerdefinierter Webhook-Endpunkt (HTTP POST)"]
        EP_SL["Slack Web API / Eingehende Webhooks"]
        EP_IM["macOS chat.db (Lesen) & osascript (Senden)"]
    end

    A -->|"Instanziiert Konfiguration"| CC
    B -->|"Geheimnis-Auflösung"| SA
    CC --> CF
    SA --> CF
    CF -->|"Erzeugt Instanz"| BC

    BC --> TC
    BC --> DC
    BC --> SC
    BC --> WC
    BC --> HC
    BC --> WH
    BC --> SLC
    BC --> IMC

    TC -->|"HTTPS POST / getUpdates"| EP_TG
    DC -->|"HTTPS POST / Webhook ausführen"| EP_DC
    SC -->|"CLI-Argumente (Keine Shell)"| EP_SG
    WC -->|"HTTPS POST / Graph API"| EP_WA
    HC -->|"HTTPS POST / Services"| EP_HA
    WH -->|"JSON Payload"| EP_WH
    SLC -->|"HTTPS POST / chat.postMessage"| EP_SL
    IMC -->|"SQLite Nur-Lesen / AppleScript"| EP_IM
```

---

## Interaktiver Nachrichten- & Polling-Lebenszyklus

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Mensch / Externer Benutzer
    participant Platform as Messaging-Plattform (Telegram/Discord/Slack/iMessage)
    participant Worker as Hintergrund-Polling-Loop (poll_threaded)
    participant Conn as BaseConnector Instanz
    participant Agent as Kognitive Agenten-Schleife

    Agent->>Conn: connect()
    Conn->>Platform: API testen / Zugangsdaten prüfen / DB öffnen
    Platform-->>Conn: 200 OK / Authentifiziert / DB lesbar
    Conn-->>Agent: True (Verbunden)

    Agent->>Conn: poll_threaded(on_message=callback)
    activate Worker
    Conn-->>Agent: (WorkerThread, StopEvent)

    loop Polling-Schleife (interval=5.0s)
        Worker->>Conn: get_messages(since, limit=50)
        Conn->>Platform: Ausstehende Updates abrufen / chat.db abfragen
        Platform-->>Conn: JSON-Updates / Neue Nachrichtenzeilen liefern
        Conn->>Conn: Validieren & Umwandeln in List[Message]
        Conn-->>Worker: messages
        alt Neue Nachrichten verfügbar
            Worker->>Agent: callback(message)
            Agent->>Agent: Kognitiven Prompt verarbeiten
            Agent->>Conn: send_message(recipient_id, response_text)
            Conn->>Platform: HTTP POST / osascript ausführen
            Platform-->>Operator: Nachricht an Benutzer zustellen
        end
    end

    Agent->>Worker: StopEvent.set()
    deactivate Worker
    Agent->>Conn: disconnect()
    Conn-->>Agent: True (Getrennt)
```

---

<a id="unterstuetzte-connectoren--status"></a>
## Unterstützte Connectoren & Status

| Connector | Protokoll & Transport | Ziel-Ökosystem | Status | Erforderliche Zugangsdaten |
|:---|:---|:---|:---|:---|
| `telegram` | Telegram Bot API (HTTPS) | Telegram-Gruppen & Direktnachrichten | **Produktion** | `bot_token` |
| `discord` | Discord Bot API / Webhook (HTTPS) | Discord-Server & Kanäle | **Produktion** | `bot_token` oder `webhook_url` |
| `signal` | `signal-cli` Prozess-IPC | Ende-zu-Ende verschlüsselter Signal Messenger | **Produktion** | `phone_number` |
| `whatsapp` | WhatsApp Business REST API | Meta Cloud API / On-Premises | **Produktion** | `api_token`, `phone_number_id` |
| `homeassistant` | Home Assistant REST API | Smart-Home-Benachrichtigungen & Steuerung | **Produktion** | `access_token` |
| `webhook` | Generischer HTTP POST (JSON Payload) | Eigene Webhooks & Ingestion | **Basis** | Optional `api_key` / `secret` |
| `slack` | Slack Web API / Eingehender Webhook (HTTPS) | Slack-Kanäle & Workspaces | **Produktion** | `bot_token` oder `webhook_url` |
| `imessage` | macOS `chat.db` SQLite & `osascript` IPC | Apple iMessage / macOS Desktop | **Produktion** | Keine (macOS Festplattenvollzugriff) |

---

### Privater Telegram-Eingang mit ausdrücklicher Bestätigung

Das Modul bietet im Manifest die optionale Schnittstelle `telegram_inbox` an. Die genannten
Rollen sind Vorschläge für den Katalog. Nach der Installation bleibt der Eingang unbesetzt.
Ein geeigneter Host prüft die installierte Quelle und die lokale Freigabe. Er fragt, welche
gespeicherte Rollenfassung den Eingang betreuen soll, und prüft die Zuordnung vor jeder
Übergabe. Der private Eingang wechselt nie von selbst zu einem anderen Agenten. Der Eintrag
im Katalog startet keinen Prozess und stellt keine Verbindung zu Telegram her.

Verwende einen eigenen Bot mit genau einem Empfänger für die eingehenden Nachrichten. Webhook, `get_messages()` und `poll_loop()` dürfen diesen Bot nicht gleichzeitig abrufen. Nach `connect()` öffnest du den Eingang mit `bot.private_inbox(owner=owner_id, expected_bot_id=bot_id)`. Übergib die konfigurierte positive Chatnummer als Dezimalzeichenfolge und die unabhängig gewählte Botnummer als Ganzzahl. Bei einer Abweichung bleibt der Eingang gesperrt.

1. `item = inbox.receive()` wartet auf höchstens ein Ereignis. Ein leerer Abruf ergibt `None`. Eine fehlerhafte Antwort oder ein Verbindungswechsel beendet den Austausch.
2. Nur direkter Text des Eigentümers im zugehörigen Privatchat erscheint in `item.text`. Andere Ereignisse enthalten keinen Nutzinhalt. Überspringe und bestätige sie ohne Aufruf des Hosts. Weiterleitungen, Geschäftsnachrichten und Anhänge werden nicht verarbeitet.
3. Halte die offene Ereignisnummer für diesen Bot und Eigentümer vor jeder Änderung dauerhaft und privat fest. Prüfe den Beleg nach einem Neustart. Wiederhole eine unklare Aktion nie automatisch. Mit `inbox.typing(item)` kannst du die Schreibanzeige einschalten. `inbox.reply(item, text)` sendet einen Teil der Antwort als Klartext. Bei fehlender Bestätigung kann die Nachricht bereits zugestellt sein. Halte an und prüfe das Ergebnis vor Ort.
4. Speichere das Ergebnis und rufe anschließend `inbox.acknowledge(item)` auf. Der nächste [Abruf bei Telegram](https://core.telegram.org/bots/api#getupdates) bestätigt genau dieses Ereignis. Bis dahin kann es nach einem Neustart wieder eintreffen. Der Connector selbst speichert keinen dauerhaften Verlauf.

## Posteingang oder Kalender einmal prüfen

`connectors.account_check.check_account(config, secret_adapter=adapter)` prüft auf ausdrücklichen Aufruf den Lesezugang zu einer festgelegten Quelle. Dieser Baustein steht neben der Nachrichtenfunktion. Über ihn lassen sich keine Nachrichten versenden, Termine ändern oder Hintergrundabfragen starten.

- Für `imap` ab Python 3.9 erwartet `endpoint` beispielsweise `imaps://mail.example.invalid`. Nach der Anmeldung über TLS auf Port 993 fragt der Baustein ausschließlich die Gesamtzahl und die Zahl der ungelesenen Nachrichten im Posteingang ab. Er öffnet keine Nachricht. Ein leerer Posteingang liefert zweimal null.
- Für `caldav` ist die vollständige HTTPS-Adresse einer Kalender-Sammlung auf Port 443 erforderlich, etwa `https://calendar.example.invalid/dav/demo/`. Der Aufruf prüft mit `PROPFIND` und Tiefe 0 die Kalenderart, die angemeldete Identität und das Leserecht. Die Antwort enthält keine Termine und keine Identität.

Der Betreiber hinterlegt im `ConnectorConfig` die Art der Verbindung als `connector_type` und setzt `auth_type` auf `password_ref`. `auth_config` enthält ausschließlich `{"_secret_refs": {"username": "demo.user", "password": "demo.password"}}`. Die Namen sind Verweise für den bereitgestellten `SecretAdapter`. `configured(config)` prüft die Einstellungen lokal, ohne die Verweise aufzulösen. Dafür ist keine Anmeldung nötig.

Der Dienst muss IMAP-Anmeldung beziehungsweise HTTP Basic über geprüftes TLS unterstützen. Verwende nur einen ausdrücklich freigegebenen Lesezugang. Weiterleitungen, interaktive Anmeldungen, reine OAuth-Dienste und mehrdeutige Antworten werden nicht unterstützt. Für einen abgelehnten oder unbestätigten Abruf lautet das Ergebnis `{"status": "unavailable"}`. Bei Erfolg gelten `status: verified` und `service: mail` mit `messages` und `unseen` oder `service: calendar` ausschließlich für diesen Abruf.

<a id="governance---sicherheits-invarianten"></a>
## Governance- & Sicherheits-Invarianten

| Invarianten-ID | Sicherheits-Invariante | Architektonische Umsetzung | Nachweise & Garantien |
|:---|:---|:---|:---|
| `INV-LOCAL-01` | **Null Laufzeit-Abhängigkeiten** | 100% Python-Standardbibliothek (`urllib.request`, `json`, `threading`, `subprocess`, `sqlite3`). | Geprüft in `pyproject.toml` (`dependencies = []`) und Regressionstests. |
| `INV-SECRET-02` | **Null Geheimnis-Persistierung** | Zugangsdaten liegen ausschließlich flüchtig im Speicher; keine Datei- oder SQLite-Ablage. | Getestet in `tests/test_repository_hygiene.py` und `tests/test_behavior.py`. |
| `INV-MASK-03` | **Maskierte String-Darstellung** | `ConnectorConfig.auth_config` nutzt `field(repr=False)`; Klassen-`__repr__()` maskiert Tokens. | Strikte Assertion-Tests verhindern Token-Leaks in Log-Ausgaben. |
| `INV-SHELL-04` | **Immun gegen Shell-Injection** | Prozessaufrufe in `SignalConnector` und `iMessageConnector` übergeben Parameterlisten (`shell=False`). | Verhindert Befehlsinjektionen unter POSIX- und Windows-Umgebungen. |
| `INV-ASYNC-05` | **Nicht-blockierende Ausführung** | `poll_threaded()` verwaltet Daemon-Threads mit kooperativem Abbruch (`threading.Event`). | Verhindert Blockaden von Event-Loops; sicheres Herunterfahren garantiert. |
| `INV-FAIL-06` | **Fail-Closed Fehlerbehandlung** | Netzwerkfehler und ungültige Payloads liefern `False` oder leere Listen ohne Abstürze. | Agentenschleifen bleiben stabil ohne unbehandelte Laufzeitfehler. |
| `INV-PLAT-07` | **Lokale Plattform-Isolation** | `iMessageConnector` liest macOS `chat.db` strikt read-only; Nicht-Darwin-Systeme schlagen sicher fehl. | Verifiziert in plattformübergreifenden Test-Suites und Isolationstests. |
| `INV-PRIV-08` | **Unprivilegierte Ausführung** | Vollständiger Betrieb im normalen Benutzerkontext ohne Root-, Sudo- oder Admin-Rechte. | Festgeschrieben in der Sicherheitsrichtlinie und ohne privilegierte Syscalls auditiert. |
| `INV-CI-09` | **Multi-Plattform-Unterstützung** | Pfadtrenner und Subprozess-Verhalten über Betriebssystemfamilien hinweg normalisiert. | Kontinuierlich geprüft in CI-Matrix über Ubuntu Linux, Windows und macOS. |
| `INV-SLA-10` | **Bilinguale Sicherheits-Governance** | 48-Stunden-Reaktions-SLA und 5-Werktage-Triage-Zielfrist in zweisprachiger `SECURITY.md`. | Automatisch verifiziert in `tests/test_metadata.py` und `tests/test_repository_hygiene.py`. |

---

## Schnellstart

### Installation

```bash
# Kernpaket (100% Standardbibliothek - keine externen Pip-Abhängigkeiten)
pip install git+https://github.com/open201miles/connectors.git

# Editierbare lokale Entwicklungsinstallation
git clone https://github.com/open201miles/connectors.git
cd connectors
pip install -e ".[test,wizard]"
```

### Eine private Statusmeldung

Nach `connect()` kann eine Anwendung mit vorheriger Freigabe
`send_private_notice(recipient, content, expected_bot_id=...)` verwenden. Die
positive numerische Zielkennung muss mit dem eingerichteten privaten Chat
übereinstimmen. Auch die Kennung des verbundenen Bots muss passen. Der Aufruf
versucht den Versand genau einmal als Klartext, ohne Wechsel von Chat oder Format.
Wenn die Antwort einen Text oder Absender enthält, muss er zum Auftrag passen.
Bei Medien, Weiterleitungen, geschäftlichen Absendern, Formatierungen oder
unbekannten Nachrichtenfeldern bleibt die Meldung unbestätigt.
Eine passende Quittung bestätigt die Annahme durch die API. Sie sagt nichts darüber
aus, ob jemand die Nachricht gelesen hat. Auch bei einer unklaren Antwort kann
die Meldung schon angekommen sein. Deshalb nie automatisch wiederholen.

### Grundlegende Telegram-Nutzung

Rufe vor dem Senden `connect()` auf und prüfe das Ergebnis. Nach `disconnect()` oder einem fehlgeschlagenen Verbindungsversuch ist dafür eine neue erfolgreiche Verbindung nötig. Eine bereits übertragene Nachricht lässt sich durch Trennen nicht zurückholen. Ein leerer Empfänger (`""`) verwendet die konfigurierte Chat-ID. Eine ausdrücklich angegebene ID wählt den Zielchat. Der Filter für eingehende Nachrichten bleibt davon unabhängig. Prüfe deshalb in der aufrufenden Anwendung, welche Ziele erlaubt sind.

Wenn Telegram die Markdown-Formatierung ausdrücklich ablehnt, versucht der Connector es einmal mit Klartext. Bei Zeitüberschreitung bleibt die Zustellung ungewiss. Prüfe den Empfang, bevor du erneut sendest.

Der Abruf setzt ebenfalls eine erfolgreiche Verbindung voraus. Nach dem Trennen verwirft der Connector verspätete Antworten des alten Abrufs. Startest du eine neue Verbindung, starte auch den Abruf neu. Bei widersprüchlichen Antworten meldet der Connector keinen Erfolg. Prüfe bei einer unklaren Rückmeldung den Zielchat.

```python
import os
from connectors import create_connector, ConnectorConfig

# Telegram-Bot über Umgebungsvariablen konfigurieren
config = ConnectorConfig(
    name="agent_assistant",
    connector_type="telegram",
    auth_config={"bot_token": os.environ["TELEGRAM_BOT_TOKEN"]},
    options={"owner_chat_id": os.environ.get("OWNER_CHAT_ID", "")},
)

connector = create_connector(config)

if connector.connect():
    # Ausgehende Nachricht versenden
    connector.send_message(recipient=os.environ["OWNER_CHAT_ID"], content="Agent online und einsatzbereit.")

    # Nicht-blockierenden Hintergrund-Empfänger starten
    def handle_incoming(msg):
        print(f"Empfangen von {msg.sender}: {msg.content}")

    thread, stop_event = connector.poll_threaded(on_message=handle_incoming, interval=3.0)

    # Polling bei Bedarf beenden
    # stop_event.set()
    # connector.disconnect()
```

### Discord Webhook-Nutzung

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
    connector.send_message(recipient="", content="Bereitstellungs-Pipeline erfolgreich abgeschlossen! :rocket:")
```

---

## Slack- & iMessage-Connectoren

### Slack Bot- & Webhook-Nutzung

```python
import os
from connectors import create_connector, ConnectorConfig

# Option A: Slack Bot API (Token-basiert)
config_bot = ConnectorConfig(
    name="slack_bot",
    connector_type="slack",
    auth_config={"bot_token": os.environ["SLACK_BOT_TOKEN"]},
    options={"channel": "#general"},
)
slack_conn = create_connector(config_bot)
if slack_conn.connect():
    slack_conn.send_message(recipient="#general", content="Hallo vom autonomen Agenten!")

# Option B: Slack Eingehender Webhook
config_webhook = ConnectorConfig(
    name="slack_webhook",
    connector_type="slack",
    auth_config={"webhook_url": os.environ["SLACK_WEBHOOK_URL"]},
)
webhook_conn = create_connector(config_webhook)
if webhook_conn.connect():
    webhook_conn.send_message(recipient="", content="Warnung: Hohe Latenz festgestellt.")
```

### macOS iMessage-Nutzung

```python
from connectors import create_connector, ConnectorConfig

# Verbindung zu lokalem macOS iMessage (erfordert macOS und Festplattenvollzugriff für chat.db)
config_imessage = ConnectorConfig(
    name="imessage_local",
    connector_type="imessage",
    options={"service": "iMessage"},
)

imessage_conn = create_connector(config_imessage)
if imessage_conn.connect():
    # Aktuelle Nachrichten aus SQLite chat.db abfragen
    messages = imessage_conn.get_messages(limit=5)
    for msg in messages:
        print(f"[{msg.timestamp}] {msg.sender}: {msg.content}")

    # Ausgehende Nachricht über AppleScript osascript versenden
    imessage_conn.send_message(recipient="+1234567890", content="Agenten-Aufgabe abgeschlossen.")
```

---

## Geheimnis-Verwaltung & Null Datenabfluss

Um das versehentliche Offenlegen von Bot-Tokens, API-Schlüsseln oder Telefonnummern auszuschließen, bietet `connectors` drei Stufen der Geheimnis-Auflösung:

```python
# Stufe 1: Direkte Umgebungsvariablen (Empfohlen für CLI & Container)
config = ConnectorConfig(
    name="telegram_bot",
    connector_type="telegram",
    auth_config={"bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", "")}
)

# Stufe 2: Entkoppelter SecretAdapter (Empfohlen für Enterprise-Vaults & Frameworks)
from connectors.base import SecretAdapter

class CustomVaultAdapter(SecretAdapter):
    def __init__(self, vault_client):
        self.vault = vault_client

    def get_secret(self, key: str) -> str:
        return self.vault.read_secret(f"secret/connectors/{key}")

connector = create_connector(config, secret_adapter=CustomVaultAdapter(vault_client))
```

---

## Thread-Polling & Event-Callbacks

Alle Connectoren implementieren Threaded Polling für asynchrone, nicht-blockierende Ereignisverarbeitung:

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
        print(f"Nachricht von {message.sender} um {message.timestamp}: {message.content}")

    # Hintergrund-Thread starten
    worker_thread, stop_event = conn.poll_threaded(
        on_message=on_user_input,
        interval=5.0
    )

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Empfang wird beendet...")
        stop_event.set()
        worker_thread.join(timeout=10.0)
        conn.disconnect()
```

---

## Interaktiver Setup-Wizard & Vorlagen

Erstellen Sie neue Connectoren mühelos mit dem integrierten Scaffolding-Assistenten:

```bash
# Interaktiven CLI-Wizard ausführen
python -m connectors.templates.setup_wizard
```

Der Assistent führt durch die Auswahl von Transportprotokollen, Zugangsdaten und generiert produktionsreife Connector-Skelette gemäß der `BaseConnector`-Spezifikation. Fertige YAML-Konfigurationsvorlagen finden sich in [`templates/`](templates/):

- [`templates/signal_template.yaml`](templates/signal_template.yaml)
- [`templates/discord_template.yaml`](templates/discord_template.yaml)
- [`templates/telegram_template.yaml`](templates/telegram_template.yaml)
- [`templates/whatsapp_template.yaml`](templates/whatsapp_template.yaml)

---

## BACH-Framework-Integration

Um `connectors` in den [BACH Autonomous Cognitive Hub](https://github.com/ellmos-ai/bach) zu integrieren, binden Sie BACHs internes Geheimnis-Management über den `SecretAdapter` an:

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

# BACH-Laufzeit mit externen Connectoren verknüpfen
config = ConnectorConfig(name="bach_telegram", connector_type="telegram")
connector = create_connector(config, secret_adapter=BachSecretAdapter())
```

---

<a id="geschwister-oekosystem--partner-repositories"></a>
## Geschwister-Ökosystem & Partner-Repositories

`connectors` ist ein zentraler Baustein des Open-Source-Ökosystems für autonome Agenten und Desktop-Werkzeuge unter [ellmos-ai](https://github.com/ellmos-ai) und [open-bricks](https://github.com/open-bricks):

| Repository | Organisation | Architektonische Rolle im Autonomen Agenten-Stack |
|:---|:---|:---|
| [`ellmos-ai/bach`](https://github.com/ellmos-ai/bach) | `ellmos-ai` | Kognitiver Kern für autonome Agenten & Multi-Agenten-Supervisor. |
| [`open201miles/usmc`](https://github.com/open201miles/usmc) | `ellmos-ai` | Universal Shared Memory Coordinator (Agent-zu-Agent-Zustand). |
| [`open201miles/clutch`](https://github.com/open201miles/clutch) | `ellmos-ai` | Dynamisches LLM-Routing, Fallback-Management & Kostenoptimierung. |
| [`ellmos-ai/companion-for-agy`](https://github.com/ellmos-ai/companion-for-agy) | `ellmos-ai` | PTY-stdout-Erfassung, interaktive Telemetrie & Laufzeit-Wrapper. |
| [`open201miles/system-gap-master`](https://github.com/open201miles/system-gap-master) | `ellmos-ai` | Multi-Host-Dateisystemabgleich & Konflikt-Management. |
| [`dev-bricks/lock-master`](https://github.com/dev-bricks/lock-master) | `dev-bricks` | Verteilte Multi-Agenten-Parallelität & kooperatives Locking. |
| [`dev-bricks/ticket-master`](https://github.com/dev-bricks/ticket-master) | `dev-bricks` | Asynchrone Ticketwarteschlangen & Aufgabenverteilung. |
| [`dev-bricks/automation-master`](https://github.com/dev-bricks/automation-master) | `dev-bricks` | Multi-Agenten-Flottenorchestrierung & Headless-Controller. |
| [`dev-bricks/safe-start-for-codex`](https://github.com/dev-bricks/safe-start-for-codex) | `dev-bricks` | Sichere Agenten-Sandbox-Initialisierung & Prozessverwaltung. |
| [`file-bricks/CloudLockFixer`](https://github.com/file-bricks/CloudLockFixer) | `file-bricks` | Resiliente Cloud-Dateisperren-Handhabung (`cldflt.sys`). |
| [`file-bricks/ProSync`](https://github.com/file-bricks/ProSync) | `file-bricks` | Performante Ordnerspiegelung & geräteübergreifender Dateisync. |
| [`file-bricks/ExplorerPro`](https://github.com/file-bricks/ExplorerPro) | `file-bricks` | Erweiterte Windows Explorer Shell-Erweiterungen & Datei-Inspektoren. |
| [`doc-bricks/FormularErstellen`](https://github.com/doc-bricks/FormularErstellen) | `doc-bricks` | Automatisierte Dokumentenerstellung & formularbasierte Workflows. |
| [`open201miles/n8n-manager-mcp`](https://github.com/open201miles/n8n-manager-mcp) | `ellmos-ai` | Autonome n8n-Workflow-Verwaltung & Staging über MCP. |
| [`open201miles/homebase-mcp`](https://github.com/open201miles/homebase-mcp) | `ellmos-ai` | Lokales Smart-Home-Gateway & Telemetrie-Schnittstelle über MCP. |
| [`open-bricks/.github`](https://github.com/open-bricks) | `open-bricks` | Zentrale Open-Source-Governance & geteilte CI-Vorlagen. |

---

## Smoke-Testing & Verifikation

Führen Sie die umfassende Testsuite und Validierungsschritte lokal aus:

```bash
# 1. Alle Pytest-Regressions- und Vertragstests ausführen
pytest -v

# 2. Standalone-Import-Smoketest ausführen
python tests/test_imports.py

# 3. Python-Bytecode-Kompilierung aller Module prüfen
python -m compileall -q -x "(^|[\\/])(build|templates[\\/]connector_template\.py)" .

# 4. Automatisierte Codestil- und Linter-Prüfung durchführen
ruff check .
```

---

## Sicherheitsrichtlinie & Meldeprozess

Sicherheit und Datenschutz sind fundamentale Designprinzipien von `connectors`. Wir verfolgen eine strikte Richtlinie:

- **Unterstützte Versionen**: Sicherheitsupdates und Patches werden aktiv für `1.2.x` und `1.1.x` bereitgestellt.
- **48-Stunden-Reaktions-SLA**: Jede Meldung erhält innerhalb von 48 Stunden eine Eingangsbestätigung und innerhalb von 5 Werktagen eine Ersteinschätzung.
- **Meldekanal**: Sicherheitslücken bitte vertraulich über [GitHub Security Advisories](https://github.com/open201miles/connectors/security/advisories/new) oder direkt über die in [`SECURITY.md`](SECURITY.md) hinterlegten Maintainer-Kontakte melden.

---

## Drittanbieter-Lizenzen & Hinweise

`connectors` basiert auf einer Clean-Room-Architektur ohne Laufzeit-Abhängigkeiten. Sämtliche Kernmodule nutzen ausschließlich die Python-Standardbibliothek unter der PSF-Lizenz.

Attributionen und Lizenzbedingungen für konzeptionelle Vorbilder ([OpenClaw](https://github.com/openclaw/openclaw), [Hermes Agent](https://github.com/NousResearch/hermes-agent)) sowie Entwicklungswerkzeuge ([PyYAML](https://pyyaml.org/), [pytest](https://pytest.org/), [signal-cli](https://github.com/AsamK/signal-cli)) sind in [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) dokumentiert.

---

## Mitwirken

Beiträge sind herzlich willkommen! Bitte stellen Sie sicher:
1. Alle Änderungen wahren das Prinzip der abhängigkeitsfreien Standardbibliothek (`dependencies = []` in `pyproject.toml`).
2. Zugangsdaten sind in String-Darstellungen maskiert und werden niemals persistiert (`field(repr=False)`).
3. Subprozess-Aufrufe vermeiden Shell-Ausführungen (`shell=False`).
4. Automatisierte Testsuiten und Linter-Prüfungen laufen fehlerfrei durch (`pytest -v` und `ruff check .`).

---

## Lizenz

Dieses Projekt ist unter den Bedingungen der [MIT-Lizenz](LICENSE) lizenziert.
