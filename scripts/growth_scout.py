#!/usr/bin/env python3
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import config, db, sourcing, scoring, drafting, autonomy, report, mailer


def run_cycle(cycle="daily", dry_run=False, cfg_path="config.yaml"):
    cfg = config.load_config(cfg_path)
    con = db.connect()

    # Send drafts approved via the dashboard since last cycle (Tier 1 -> approved)
    if not dry_run:
        _send_approved(con, cfg)

    if dry_run:
        opps = _stub_opps()
    else:
        opps = sourcing.source_all(cfg)

    rows = []
    for opp in opps:
        oid, _new = db.upsert_opportunity(con, opp)
        sc = _stub_score(opp) if dry_run else scoring.score_opportunity(opp, cfg)
        db.save_score(con, oid, sc)
        decision = autonomy.classify(sc)
        draft = None
        if decision["make_draft"]:
            draft = _stub_draft(opp) if dry_run else drafting.draft_outreach(opp, sc, cfg, decision["kind"])
            db.save_draft(con, oid, decision["kind"], draft["subject"], draft["body"])
        if decision["status"] in ("pending_approval", "auto_pending_send_disabled"):
            db.set_approval(con, oid, "pending")
        # Tier 0 auto-send
        if decision["auto_send"] and draft and not dry_run:
            for to in cfg["startup"]["recipients"][:1]:  # follow-up target placeholder
                mailer.send_html(to, draft["subject"], draft["body"], cfg["startup"]["sender"]["name"], cfg["startup"]["sender"]["email_from"])
                db.log_sent(con, oid, to, draft["subject"], "0")
        rows.append({"opp": opp, "score": sc, "decision": decision, "draft": draft})

    html_report, summary = report.build_report(cfg, cycle, rows)

    if dry_run:
        print("=== DRY RUN (no network, nothing sent) ===")
        print(summary)
        print(f"\n[report HTML: {len(html_report)} chars, send_enabled={config.send_enabled()}]")
        return summary

    for to in cfg["startup"]["recipients"]:
        mailer.send_html(to, f"Growth Scout — {cycle.title()} Cycle", html_report,
                         cfg["startup"]["sender"]["name"], cfg["startup"]["sender"]["email_from"])
    print(summary)
    return summary


def _stub_opps():
    return [
        {"category": "grants", "title": "African EdTech Fellowship 2026 open", "source_url": "https://example.org/fellowship", "source_domain": "example.org", "summary": "Grants for African edtech startups in 2026."},
        {"category": "partnerships", "title": "State exam board digital pilot", "source_url": "https://example.gov.ng/pilot", "source_domain": "example.gov.ng", "summary": "Board seeks LMS partners for CBT pilot."},
        {"category": "competitor_gaps", "title": "uLesson pricing complaints thread", "source_url": "https://example.com/thread", "source_domain": "example.com", "summary": "Users unhappy with pricing."},
    ]


def _stub_score(opp):
    high = {"grants": 88, "partnerships": 82, "competitor_gaps": 55}
    action = {"grants": "follow_up", "partnerships": "cold_outreach", "competitor_gaps": "intel_only"}
    return {"score": high[opp["category"]], "confidence_band": "medium", "rationale": "stubbed",
            "evidence": [{"claim": "source", "source_url": opp["source_url"]}],
            "recommended_action": action[opp["category"]]}


def _stub_draft(opp):
    return {"subject": f"Re: {opp['title'][:40]}", "body": "Stub draft body.\n\nDuke Emmanuel Effiom"}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cycle", choices=["daily", "weekly"], default="daily")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", default="config.yaml")
    a = p.parse_args()
    run_cycle(a.cycle, a.dry_run, a.config)


def _send_approved(con, cfg):
    try:
        rows = con.con.execute(
            "SELECT a.opp_id, d.subject, d.body FROM approvals a "
            "JOIN drafts d ON d.opp_id=a.opp_id WHERE a.status='approved'"
        ).fetchall()
    except Exception as e:
        print("[approved] query failed:", e); return
    for r in rows:
        oid = r[0]; subject = r[1]; body = r[2]
        for to in cfg["startup"]["recipients"][:1]:
            try:
                mailer.send_html(to, subject, body, cfg["startup"]["sender"]["name"], cfg["startup"]["sender"]["email_from"])
                db.log_sent(con, oid, to, subject, "1")
                con.set_approval(oid, "sent")
                print(f"[approved] sent {oid} -> {to}")
            except Exception as e:
                print(f"[approved] send failed {oid}: {e}")
