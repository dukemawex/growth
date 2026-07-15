from . import llm

SYS = (
    "You draft concise, warm, credible B2B outreach for an EdTech growth lead in Nigeria. "
    "First person as the sender. Reference the opportunity specifically. No fluff, no fake urgency. "
    'Return STRICT JSON only: {"subject": str, "body": str}. Body is plain text, 120-180 words, '
    "ends with the sender signature block provided."
)


def draft_outreach(opp, score, cfg, kind):
    s = cfg["startup"]["sender"]
    sig = f"{s['name']}\n{s['title']}\n{s['link']}"
    user = (
        f"Sender: {s['name']}, {s['title']}\n"
        f"Startup: {cfg['startup']['name']} — {cfg['startup']['one_liner']}\n"
        f"Opportunity: {opp['title']} ({opp['category']})\n"
        f"Why it matters: {score['rationale']}\n"
        f"Kind: {kind}\n"
        f"Signature to append:\n{sig}\n\n"
        "Write it. JSON only."
    )
    d = llm.chat_json("draft", [{"role": "user", "content": user}], system=SYS, max_tokens=600)
    d.setdefault("subject", f"{cfg['startup']['name']} x {opp['title'][:40]}")
    d.setdefault("body", "")
    return d
