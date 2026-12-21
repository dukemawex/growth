"""Autonomy tiers with explicit recipients and approval for outreach."""
from __future__ import annotations

import math
import re

from . import config

_ACTIONS = {"follow_up", "cold_outreach", "pitch", "intel_only"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_recipient(value):
    return isinstance(value, str) and len(value) <= 254 and bool(_EMAIL.fullmatch(value))


def classify(score, recipient=None):
    value = score["score"]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("score must be a finite number")
    action = score["recommended_action"]
    if action not in _ACTIONS:
        action = "intel_only"
    min_surface = config.env_int("MIN_SURFACE")
    auto_min = config.env_int("AUTO_FOLLOWUP_MIN")
    if value < min_surface or action == "intel_only":
        return {
            "tier": 2, "auto_send": False, "make_draft": False,
            "kind": None, "status": "intel_only", "recipient": None,
        }
    if action == "follow_up" and value >= auto_min and valid_recipient(recipient):
        send = config.send_enabled()
        return {
            "tier": 0, "auto_send": send, "make_draft": True, "kind": "follow_up",
            "status": "auto_send_ready" if send else "auto_pending_send_disabled",
            "recipient": recipient,
        }
    # Without an explicit target, even a follow-up requires human approval.
    kind = action if action in {"follow_up", "pitch"} else "cold_outreach"
    return {
        "tier": 1, "auto_send": False, "make_draft": True, "kind": kind,
        "status": "pending_approval", "recipient": None,
    }
