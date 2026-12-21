import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The production dependencies are installed in CI. Small import stubs keep this
# suite runnable with the Python standard library alone during offline audits.
try:
    import yaml  # noqa: F401
except ModuleNotFoundError:
    yaml = types.ModuleType("yaml")
    yaml.safe_load = lambda fh: json.load(fh)
    sys.modules["yaml"] = yaml
try:
    import requests  # noqa: F401
except ModuleNotFoundError:
    requests = types.ModuleType("requests")
    requests.post = lambda *args, **kwargs: (_ for _ in ()).throw(
        RuntimeError("network disabled in offline tests")
    )
    sys.modules["requests"] = requests

from scripts import growth_scout
from src import autonomy, config, db, delivery, drafting, scoring


def startup_config():
    return {
        "startup": {
            "name": "Example Startup",
            "one_liner": "An example product",
            "icp": "Example schools",
            "recipients": ["reports@example.org"],
            "sender": {
                "name": "Test Sender",
                "title": "Growth Lead",
                "link": "https://example.org",
                "email_from": "sender@example.org",
            },
        }
    }


def opportunity():
    return {
        "category": "grants",
        "title": "Example Grant",
        "source_url": "https://example.org/grant",
        "source_domain": "example.org",
        "summary": "A grant for schools",
    }


class ConfigTests(unittest.TestCase):
    def test_config_loads_json_which_is_also_valid_yaml(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(startup_config(), fh)
            path = fh.name
        try:
            self.assertEqual(config.load_config(path)["startup"]["name"], "Example Startup")
        finally:
            os.unlink(path)

    def test_config_rejects_missing_recipients(self):
        cfg = startup_config()
        cfg["startup"]["recipients"] = []
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(cfg, fh)
            path = fh.name
        try:
            with self.assertRaises(ValueError):
                config.load_config(path)
        finally:
            os.unlink(path)


class AutonomyTests(unittest.TestCase):
    def test_low_score_is_intel_only(self):
        decision = autonomy.classify({"score": 40, "recommended_action": "cold_outreach"})
        self.assertEqual(decision["tier"], 2)
        self.assertFalse(decision["make_draft"])

    def test_cold_outreach_needs_approval(self):
        decision = autonomy.classify({"score": 90, "recommended_action": "cold_outreach"})
        self.assertEqual(decision["tier"], 1)
        self.assertEqual(decision["status"], "pending_approval")
        self.assertFalse(decision["auto_send"])

    def test_recipientless_followup_needs_approval_even_when_send_enabled(self):
        with mock.patch.dict(os.environ, {"SEND_ENABLED": "1", "AUTO_FOLLOWUP_MIN": "85"}):
            decision = autonomy.classify({"score": 90, "recommended_action": "follow_up"})
        self.assertEqual(decision["tier"], 1)
        self.assertEqual(decision["status"], "pending_approval")
        self.assertFalse(decision["auto_send"])
        self.assertIsNone(decision["recipient"])

    def test_explicit_recipient_allows_tier_zero(self):
        with mock.patch.dict(os.environ, {"SEND_ENABLED": "1", "AUTO_FOLLOWUP_MIN": "85"}):
            decision = autonomy.classify(
                {"score": 90, "recommended_action": "follow_up"},
                "owner@example.org",
            )
        self.assertEqual(decision["tier"], 0)
        self.assertTrue(decision["auto_send"])
        self.assertEqual(decision["status"], "auto_send_ready")
        self.assertEqual(decision["recipient"], "owner@example.org")

    def test_invalid_recipient_does_not_allow_tier_zero(self):
        with mock.patch.dict(os.environ, {"SEND_ENABLED": "1", "AUTO_FOLLOWUP_MIN": "85"}):
            decision = autonomy.classify(
                {"score": 90, "recommended_action": "follow_up"}, "not-an-email"
            )
        self.assertEqual(decision["tier"], 1)
        self.assertFalse(decision["auto_send"])

    def test_tier_zero_blocked_when_send_disabled(self):
        with mock.patch.dict(os.environ, {"SEND_ENABLED": "0", "AUTO_FOLLOWUP_MIN": "85"}):
            decision = autonomy.classify(
                {"score": 90, "recommended_action": "follow_up"}, "owner@example.org"
            )
        self.assertEqual(decision["tier"], 0)
        self.assertFalse(decision["auto_send"])
        self.assertEqual(decision["status"], "auto_pending_send_disabled")

    def test_unknown_action_is_intel_only(self):
        decision = autonomy.classify({"score": 99, "recommended_action": "unknown"})
        self.assertEqual(decision["tier"], 2)
        self.assertEqual(decision["status"], "intel_only")

    def test_non_finite_score_is_rejected(self):
        for value in (float("nan"), float("inf"), True, "90"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                autonomy.classify({"score": value, "recommended_action": "pitch"})


class DatabaseDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:", use_postgres=False)
        self.oid, _ = db.upsert_opportunity(self.con, opportunity())
        self.cfg = startup_config()

    def tearDown(self):
        self.con.con.close()

    def approve_latest(self, recipient="owner@example.org"):
        db.set_approval(self.con, self.oid, "approved", recipient)

    def test_dedupe_hash_stable(self):
        self.assertEqual(
            db.opp_hash("Grant X", "example.org"),
            db.opp_hash(" grant x ", "EXAMPLE.ORG"),
        )

    def test_sqlite_is_explicitly_selected_even_with_database_url(self):
        with mock.patch.dict(os.environ, {"DATABASE_URL": "postgresql://invalid"}):
            con = db.connect(":memory:", use_postgres=False)
        try:
            self.assertEqual(con.draft_order_column, "rowid")
        finally:
            con.con.close()

    def test_latest_draft_is_selected_deterministically(self):
        db.save_draft(self.con, self.oid, "pitch", "Old subject", "Old body")
        db.save_draft(self.con, self.oid, "pitch", "New subject", "New body")
        self.approve_latest()
        drafts = delivery.latest_approved_drafts(self.con)
        self.assertEqual(len(drafts), 1)
        self.assertEqual(drafts[0]["subject"], "New subject")
        self.assertEqual(drafts[0]["recipient"], "owner@example.org")

    def test_approved_send_is_sequentially_idempotent(self):
        db.save_draft(self.con, self.oid, "pitch", "Subject", "Body")
        self.approve_latest()
        mailer = mock.Mock()
        first = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(first["sent"], 1)
        # Simulate a crash after the sent-log write but before status update.
        self.approve_latest()
        second = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(second["sent"], 0)
        self.assertEqual(mailer.send_html.call_count, 1)
        self.assertTrue(any("already sent" in msg for msg in second["skipped"]))

    def test_failed_send_remains_approved_and_can_retry(self):
        db.save_draft(self.con, self.oid, "pitch", "Subject", "Body")
        self.approve_latest()
        mailer = mock.Mock()
        mailer.send_html.side_effect = [RuntimeError("SMTP unavailable"), None]
        failed = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(len(failed["failed"]), 1)
        status = self.con.fetch_one("SELECT status FROM approvals WHERE opp_id=%s", (self.oid,))[0]
        self.assertEqual(status, "approved")
        retried = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(retried["sent"], 1)
        self.assertEqual(mailer.send_html.call_count, 2)

    def test_legacy_null_recipient_is_never_replaced_with_report_recipient(self):
        db.save_draft(self.con, self.oid, "pitch", "Subject", "Body")
        self.approve_latest(None)
        mailer = mock.Mock()
        result = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(result["sent"], 0)
        self.assertEqual(len(result["skipped"]), 1)
        mailer.send_html.assert_not_called()

    def test_invalid_draft_is_not_sent(self):
        db.save_draft(self.con, self.oid, "pitch", "Bad\nSubject", "Body")
        self.approve_latest()
        mailer = mock.Mock()
        result = delivery.send_approved(self.con, self.cfg, mailer)
        self.assertEqual(result["sent"], 0)
        mailer.send_html.assert_not_called()


class ScoringDraftingTests(unittest.TestCase):
    def test_evidence_must_match_actual_opportunity_source(self):
        evidence = [
            {"claim": "Exact", "source_url": "https://example.org/grant#details"},
            {"claim": "Invented", "source_url": "https://attacker.example/fake"},
            {"claim": "Wrong scheme", "source_url": "javascript:alert(1)"},
            {"claim": "", "source_url": "https://example.org/grant"},
        ]
        grounded = scoring.grounded_evidence(evidence, "https://example.org/grant/")
        self.assertEqual(grounded, [{"claim": "Exact", "source_url": "https://example.org/grant#details"}])

    def test_scorer_rejects_invalid_scores(self):
        opp = opportunity()
        for value in (float("nan"), float("inf"), True, "90"):
            response = {
                "score": value,
                "confidence_band": "high",
                "rationale": "test",
                "evidence": [{"claim": "source", "source_url": opp["source_url"]}],
                "recommended_action": "pitch",
            }
            with self.subTest(value=value), mock.patch.object(scoring.llm, "chat_json", return_value=response):
                with self.assertRaises(ValueError):
                    scoring.score_opportunity(opp, startup_config())

    def test_ungrounded_outreach_is_downgraded_to_intel(self):
        opp = opportunity()
        response = {
            "score": 90,
            "confidence_band": "high",
            "rationale": "test",
            "evidence": [{"claim": "fake", "source_url": "https://invalid.example"}],
            "recommended_action": "pitch",
        }
        with mock.patch.object(scoring.llm, "chat_json", return_value=response):
            result = scoring.score_opportunity(opp, startup_config())
        self.assertEqual(result["recommended_action"], "intel_only")
        self.assertEqual(result["evidence"], [])

    def test_draft_rejects_empty_and_multiline_subject(self):
        bad_responses = [
            None,
            {"subject": "", "body": "Body"},
            {"subject": "Bad\nSubject", "body": "Body"},
            {"subject": "Subject", "body": "  "},
        ]
        for response in bad_responses:
            with self.subTest(response=response), mock.patch.object(drafting.llm, "chat_json", return_value=response):
                with self.assertRaises(ValueError):
                    drafting.draft_outreach(opportunity(), {"rationale": "test"}, startup_config(), "pitch")

    def test_draft_signature_is_appended_in_code(self):
        response = {"subject": "Subject", "body": "A relevant message."}
        with mock.patch.object(drafting.llm, "chat_json", return_value=response):
            result = drafting.draft_outreach(opportunity(), {"rationale": "test"}, startup_config(), "pitch")
        self.assertTrue(result["body"].endswith("Test Sender\nGrowth Lead\nhttps://example.org"))


class DryRunTests(unittest.TestCase):
    def test_dry_run_uses_memory_and_disables_network_and_email(self):
        real_connect = db.connect
        calls = []

        def recording_connect(*args, **kwargs):
            calls.append((args, kwargs))
            return real_connect(*args, **kwargs)

        with mock.patch.dict(os.environ, {"DATABASE_URL": "postgresql://invalid", "SEND_ENABLED": "1"}), \
             mock.patch.object(growth_scout.config, "load_config", return_value=startup_config()), \
             mock.patch.object(growth_scout.db, "connect", side_effect=recording_connect), \
             mock.patch.object(growth_scout.sourcing, "source_all", side_effect=AssertionError("network used")), \
             mock.patch.object(growth_scout.mailer, "send_html") as send:
            summary = growth_scout.run_cycle("daily", dry_run=True, cfg_path="unused")
        self.assertIn("3 opportunities reviewed", summary)
        self.assertEqual(calls[0][0], (":memory:",))
        self.assertEqual(calls[0][1], {"use_postgres": False})
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
