"""Approved-draft delivery with explicit recipients and sequential idempotency."""
from __future__ import annotations

from .autonomy import valid_recipient


def latest_approved_drafts(con):
    """Return at most one latest approved draft per opportunity.

    Legacy approvals without a recipient are returned so the caller can report and
    skip them; they are never sent to a placeholder address.
    """
    order = con.draft_order_column
    rows = con.fetch_all(
        "SELECT a.opp_id,a.recipient,d.subject,d.body,d.created,d." + order + " "
        "FROM approvals a JOIN drafts d ON d.opp_id=a.opp_id "
        "WHERE a.status='approved' "
        "ORDER BY a.opp_id,d.created DESC,d." + order + " DESC"
    )
    latest = {}
    for row in rows:
        oid = row[0]
        if oid not in latest:
            latest[oid] = {
                "opp_id": oid,
                "recipient": row[1],
                "subject": row[2],
                "body": row[3],
            }
    return list(latest.values())


def already_sent(con, oid, recipient, subject):
    """Return whether this exact opportunity/recipient/subject was logged as sent."""
    return con.fetch_one(
        "SELECT 1 FROM sent_log WHERE opp_id=%s AND to_email=%s AND subject=%s",
        (oid, recipient, subject),
    ) is not None


def send_approved(con, cfg, mailer):
    """Send approved drafts once per opportunity/recipient/subject.

    This is sequential idempotency, not a distributed exactly-once email protocol.
    Run one worker at a time. Failed sends remain approved for a later retry.
    """
    sender = cfg["startup"]["sender"]
    result = {"sent": 0, "skipped": [], "failed": []}
    for draft in latest_approved_drafts(con):
        oid = draft["opp_id"]
        recipient = draft["recipient"]
        subject = draft["subject"]
        body = draft["body"]
        if not valid_recipient(recipient):
            result["skipped"].append(f"{oid}: missing or invalid approved recipient")
            continue
        if not isinstance(subject, str) or not subject.strip() or "\r" in subject or "\n" in subject:
            result["skipped"].append(f"{oid}: invalid subject")
            continue
        if not isinstance(body, str) or not body.strip():
            result["skipped"].append(f"{oid}: empty body")
            continue
        if already_sent(con, oid, recipient, subject):
            con.set_approval(oid, "sent", recipient)
            result["skipped"].append(f"{oid}: already sent")
            continue
        try:
            mailer.send_html(
                recipient,
                subject,
                body,
                sender["name"],
                sender["email_from"],
            )
            con.log_sent(oid, recipient, subject, "1")
            con.set_approval(oid, "sent", recipient)
            result["sent"] += 1
        except Exception as exc:
            result["failed"].append(f"{oid}: {exc}")
    return result
