from . import llm

SYS = (
    "You are a calibrated growth analyst. Score a growth opportunity 0-100 on: fit to ICP, "
    "reachability of decision-maker, timing/urgency, effort-to-value, and evidence strength. "
    "Be conservative; do not inflate. Return STRICT JSON only:\n"
    '{"score": int, "confidence_band": "low|medium|high", "rationale": str, '
    '"evidence": [{"claim": str, "source_url": str}], '
    '"recommended_action": "cold_outreach|follow_up|pitch|intel_only"}\n'
    "Every evidence item MUST have a real source_url from the provided material. "
    "If you cannot ground a claim in a source_url, omit it. Never invent URLs."
)


def score_opportunity(opp, cfg):
    user = (
        f"Startup: {cfg['startup']['name']} — {cfg['startup']['one_liner']}\n"
        f"ICP: {cfg['startup']['icp']}\n\n"
        f"Opportunity category: {opp['category']}\n"
        f"Title: {opp['title']}\n"
        f"Source URL: {opp['source_url']}\n"
        f"Summary: {opp['summary']}\n\n"
        "Score it. JSON only."
    )
    sc = llm.chat_json("reason", [{"role": "user", "content": user}], system=SYS, max_tokens=700)
    # sanitize / enforce contract
    sc["score"] = max(0, min(100, int(sc.get("score", 0))))
    if sc.get("confidence_band") not in ("low", "medium", "high"):
        sc["confidence_band"] = "low"
    ev = [e for e in sc.get("evidence", []) if isinstance(e, dict) and e.get("source_url")]
    sc["evidence"] = ev
    sc.setdefault("rationale", "")
    if sc.get("recommended_action") not in ("cold_outreach", "follow_up", "pitch", "intel_only"):
        sc["recommended_action"] = "intel_only"
    # no grounded evidence => cannot recommend outreach
    if not ev and sc["recommended_action"] != "intel_only":
        sc["recommended_action"] = "intel_only"
        sc["rationale"] += " [Downgraded: no sourced evidence.]"
    return sc
