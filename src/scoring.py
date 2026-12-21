"""LLM opportunity scoring with strict output and source-grounding checks."""
from __future__ import annotations

import math
from urllib.parse import urlparse, urlunparse

from . import llm

SYS = (
    "You are a calibrated growth analyst. Score a growth opportunity 0-100 on: fit to ICP, "
    "reachability of decision-maker, timing/urgency, effort-to-value, and evidence strength. "
    "Be conservative; do not inflate. Return STRICT JSON only:\n"
    '{"score": int, "confidence_band": "low|medium|high", "rationale": str, '
    '"evidence": [{"claim": str, "source_url": str}], '
    '"recommended_action": "cold_outreach|follow_up|pitch|intel_only"}\n'
    "Every evidence item MUST use the exact source_url from the provided opportunity. "
    "If you cannot ground a claim in that URL, omit it. Never invent URLs."
)


def _http_url(value):
    if not isinstance(value, str):
        raise ValueError("URL must be a string")
    parsed = urlparse(value.strip())
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("only plain HTTP(S) URLs are allowed")
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((
        parsed.scheme.lower(), parsed.netloc.lower(), path,
        parsed.params, parsed.query, "",
    ))


def grounded_evidence(evidence, opportunity_url):
    """Keep only claims tied to the exact opportunity source, ignoring fragments."""
    expected = _http_url(opportunity_url)
    if not isinstance(evidence, list):
        return []
    grounded = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        claim = item.get("claim")
        try:
            actual = _http_url(item.get("source_url"))
        except ValueError:
            continue
        if actual == expected and isinstance(claim, str) and claim.strip():
            grounded.append({"claim": claim.strip(), "source_url": item["source_url"].strip()})
    return grounded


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
    sc = llm.chat_json(
        "reason", [{"role": "user", "content": user}], system=SYS, max_tokens=700
    )
    if not isinstance(sc, dict):
        raise ValueError("scorer response must be a JSON object")
    value = sc.get("score")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("score must be a finite number")
    sc["score"] = max(0, min(100, int(value)))
    if sc.get("confidence_band") not in ("low", "medium", "high"):
        sc["confidence_band"] = "low"
    evidence = grounded_evidence(sc.get("evidence", []), opp["source_url"])
    sc["evidence"] = evidence
    sc["rationale"] = str(sc.get("rationale", ""))
    if sc.get("recommended_action") not in (
        "cold_outreach", "follow_up", "pitch", "intel_only"
    ):
        sc["recommended_action"] = "intel_only"
    if not evidence and sc["recommended_action"] != "intel_only":
        sc["recommended_action"] = "intel_only"
        sc["rationale"] += " [Downgraded: no sourced evidence.]"
    return sc
