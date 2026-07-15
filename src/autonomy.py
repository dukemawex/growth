from . import config

# Tiers:
# 0 auto  -> warm follow_up, score >= AUTO_FOLLOWUP_MIN, sends if SEND_ENABLED
# 1 approval -> cold outreach / pitch / new contact -> pending_approval, never auto-send
# 2 block -> score < MIN_SURFACE -> intel only, no draft


def classify(score):
    s = score["score"]
    action = score["recommended_action"]
    min_surface = config.env_int("MIN_SURFACE")
    auto_min = config.env_int("AUTO_FOLLOWUP_MIN")
    if s < min_surface or action == "intel_only":
        return {"tier": 2, "auto_send": False, "make_draft": False, "kind": None, "status": "intel_only"}
    if action == "follow_up" and s >= auto_min:
        return {"tier": 0, "auto_send": config.send_enabled(), "make_draft": True, "kind": "follow_up",
                "status": "auto_sent" if config.send_enabled() else "auto_pending_send_disabled"}
    kind = "pitch" if action == "pitch" else "cold_outreach"
    return {"tier": 1, "auto_send": False, "make_draft": True, "kind": kind, "status": "pending_approval"}
