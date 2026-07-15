import datetime
from urllib.parse import urlparse
import requests
from . import config

NIMBLE_URL = "https://api.webit.live/api/v1/realtime/serp"

QUERIES = {
    "partnerships": "EdTech partnership opportunities Nigeria exam prep schools {year}",
    "grants": "EdTech grants accelerators Africa education startups {year}",
    "competitor_gaps": "{competitors} weaknesses complaints reviews {year}",
    "distribution": "reach Nigerian secondary schools students distribution channel edtech {year}",
}


def _domain(url):
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def search_category(category, cfg, limit=8):
    year = datetime.date.today().year
    q = QUERIES[category].format(year=year, competitors=" ".join(cfg["startup"].get("competitors", [])))
    key = config.env("NIMBLE_API_KEY")
    if not key:
        raise RuntimeError("NIMBLE_API_KEY is required")
    r = requests.post(NIMBLE_URL, timeout=30,
                      headers={"Authorization": f"Basic {key}", "Content-Type": "application/json"},
                      json={"query": q, "parse": True, "search_engine": "google_search", "country": "NG", "locale": "en"})
    r.raise_for_status()
    data = r.json()
    results = (data.get("parsing", {}) or {}).get("entities", {}).get("OrganicResult", []) or []
    out = []
    for item in results[:limit]:
        url = item.get("url") or ""
        title = item.get("title") or ""
        snippet = item.get("snippet") or ""
        if not url or not title:
            continue
        # current-year staleness filter: drop obvious prior-year artifacts
        if any(str(y) in (title + snippet) for y in range(2018, year - 1)) and str(year) not in (title + snippet):
            continue
        out.append({"category": category, "title": title, "source_url": url,
                    "source_domain": _domain(url), "summary": snippet})
    return out


def source_all(cfg):
    found = []
    for cat in cfg["startup"].get("target_categories", []):
        try:
            found.extend(search_category(cat, cfg))
        except Exception as e:  # noqa
            print(f"[sourcing] {cat} failed: {e}")
    return found
