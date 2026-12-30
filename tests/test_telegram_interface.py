"""The private Telegram interface is discoverable without connecting a bot."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_telegram_offer_is_versioned_at_its_canonical_public_source():
    manifest = json.loads((ROOT / "ellmos-module.v2.json").read_text(encoding="utf-8"))
    assert manifest["id"] == "connectors"
    assert manifest["version"] == "1.2.2"
    assert manifest["source_of_truth"] == {
        "type": "git-repository",
        "path": ".",
        "repository": "https://github.com/open201miles/connectors",
    }


def test_telegram_offer_grants_no_access_or_fallback():
    manifest = json.loads((ROOT / "ellmos-module.v2.json").read_text(encoding="utf-8"))
    assert manifest["interface_slots"] == [
        {
            "id": "telegram_inbox",
            "label": "Telegram",
            "surface": "connector",
            "default_integrated_roles": ["personal-assistant", "ticket-master", "boss-coordinator"],
            "allow_unassigned": True,
            "supports_fallbacks": False,
            "preoccupied_on_install": False,
        }
    ]
