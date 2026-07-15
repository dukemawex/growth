import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import autonomy, db, config


def test_config_loads_and_validates():
    cfg = config.load_config("config.yaml")
    assert cfg["startup"]["name"]
    assert cfg["startup"]["recipients"]


def test_autonomy_tier2_block_low_score():
    d = autonomy.classify({"score": 40, "recommended_action": "cold_outreach"})
    assert d["tier"] == 2 and not d["make_draft"]


def test_autonomy_tier1_cold_needs_approval():
    d = autonomy.classify({"score": 90, "recommended_action": "cold_outreach"})
    assert d["tier"] == 1 and d["status"] == "pending_approval" and not d["auto_send"]


def test_autonomy_tier0_followup(monkeypatch):
    monkeypatch.setenv("SEND_ENABLED", "1")
    monkeypatch.setenv("AUTO_FOLLOWUP_MIN", "85")
    d = autonomy.classify({"score": 90, "recommended_action": "follow_up"})
    assert d["tier"] == 0 and d["auto_send"] is True


def test_autonomy_tier0_blocked_when_send_disabled(monkeypatch):
    monkeypatch.setenv("SEND_ENABLED", "0")
    d = autonomy.classify({"score": 90, "recommended_action": "follow_up"})
    assert d["tier"] == 0 and d["auto_send"] is False


def test_dedupe_hash_stable():
    a = db.opp_hash("Grant X", "example.org")
    b = db.opp_hash(" grant x ", "EXAMPLE.ORG")
    assert a == b
