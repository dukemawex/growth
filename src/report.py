import html


def _esc(x):
    return html.escape(str(x or ""))


def build_report(cfg, cycle, rows):
    """rows: list of dicts {opp, score, decision, draft}"""
    s = cfg["startup"]
    top = sorted([r for r in rows if r["decision"]["tier"] < 2], key=lambda r: -r["score"]["score"])
    auto = [r for r in rows if r["decision"]["status"] == "auto_sent"]
    pending = [r for r in rows if r["decision"]["status"] == "pending_approval"]
    intel = [r for r in rows if r["decision"]["tier"] == 2]

    def opp_block(r):
        sc = r["score"]
        ev = "".join(f'<li><a href="{_esc(e["source_url"])}">{_esc(e["claim"])}</a></li>' for e in sc["evidence"])
        return (f'<div style="margin:0 0 16px;padding:12px;border:1px solid #eee;border-radius:8px">'
                f'<b>{_esc(r["opp"]["title"])}</b> '
                f'<span style="color:#888">({_esc(r["opp"]["category"])})</span><br>'
                f'Score <b>{sc["score"]}</b> · {_esc(sc["confidence_band"])} confidence · '
                f'{_esc(sc["recommended_action"])}<br>'
                f'<div style="margin:6px 0;color:#333">{_esc(sc["rationale"])}</div>'
                f'<ul style="margin:4px 0;color:#555;font-size:13px">{ev}</ul></div>')

    def section(title, items, empty="None this cycle."):
        body = "".join(opp_block(r) for r in items) if items else f'<p style="color:#999">{empty}</p>'
        return f'<h3 style="margin:20px 0 8px">{title}</h3>{body}'

    summary = (f"Growth Scout {cycle} cycle: {len(rows)} opportunities reviewed, "
               f"{len(top)} actionable, {len(pending)} awaiting your approval, "
               f"{len(auto)} auto-sent, {len(intel)} intel-only.")

    return (f'<div style="font-family:Arial,sans-serif;max-width:680px;margin:auto;color:#222">'
            f'<h2>Growth Scout — {_esc(cycle).title()} Cycle</h2>'
            f'<p>{_esc(summary)}</p>'
            f'{section("Top opportunities", top)}'
            f'{section("Awaiting your approval", pending)}'
            f'{section("Auto-sent this cycle", auto)}'
            f'{section("Intel only", intel)}'
            f'<hr><p style="color:#888;font-size:12px">{_esc(s["sender"]["name"])} · '
            f'{_esc(s["sender"]["title"])} · <a href="{_esc(s["sender"]["link"])}">{_esc(s["sender"]["link"])}</a></p>'
            f'</div>'), summary
