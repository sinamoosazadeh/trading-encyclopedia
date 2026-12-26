"""GitHub repository connector (code/platform coverage).

Blocks H08 (Trading Platforms & Tools), H02 (Trading Systems
Engineering), parts of B01-B03 and C01-C05 need *software* links --
LE​AN/QuantConnect, Backtrader, VectorBT, NautilusTrader, ABIDES,
hftbacktest, vn.py, Freqtrade, TA-Lib wrappers, ... -- which journal
APIs never return. GitHub's repository search is the canonical index.

Notes:
* Unauthenticated search is heavily rate-limited (10 req/min); set
  GITHUB_TOKEN (fine-grained token with no extra scopes) for higher
  limits. The token is read from the environment only.
* `cited_by` carries the star count as a popularity proxy so the
  existing citation sort surfaces maintained, widely-used repos first.
  It is a star count, not a citation count -- see `doc_type="code_repository"`.
"""
import time

import requests
from utils import clean_title, is_valid_url, log
from config import API_KEYS, RESULTS_PER_QUERY, REQUEST_DELAY

BASE = "https://api.github.com/search/repositories"


def search(query, limit=RESULTS_PER_QUERY):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "TradingEncyclopedia/3.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = (API_KEYS.get("github") or "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    session = requests.Session()
    session.headers.update(headers)
    results = []
    page = 1
    per_page = min(limit, 100)
    while len(results) < limit:
        params = {
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": per_page,
            "page": page,
        }
        try:
            r = session.get(BASE, params=params, timeout=35)
        except Exception as exc:
            log.debug("GitHub error on %r: %s", query[:40], type(exc).__name__)
            break
        if r.status_code == 403:
            # Rate-limit (primary or secondary). Wait for reset if stated,
            # otherwise back off once and stop rather than hammering.
            reset = r.headers.get("X-RateLimit-Reset", "")
            log.warning("GitHub 403 on %r (rate limit, reset=%s)", query[:40], reset)
            break
        if r.status_code == 429:
            time.sleep(REQUEST_DELAY * 10)
            continue
        if r.status_code != 200:
            log.debug("GitHub HTTP %s on %r", r.status_code, query[:40])
            break
        try:
            items = r.json().get("items", [])
        except Exception:
            break
        if not items:
            break
        for item in items:
            url = item.get("html_url", "")
            name = clean_title(item.get("full_name", ""))
            if not name or not is_valid_url(url):
                continue
            desc = clean_title(item.get("description") or "")[:250]
            results.append({
                "source": "GitHub",
                "title": name,
                "authors": clean_title((item.get("owner") or {}).get("login", "")) or "-",
                "year": (item.get("created_at") or "")[:4],
                "pages": "-",
                "venue": "GitHub",
                "doc_type": "code_repository",
                "abstract": desc,
                "doi": "",
                "url": url,
                "cited_by": int(item.get("stargazers_count") or 0),
                "language": item.get("language") or "",
                "open_access": True,
                "keywords": "; ".join(
                    t for t in (item.get("topics") or [])[:8]
                ),
                "access_level": "OPEN",
            })
        page += 1
        if len(items) < per_page:
            break
        time.sleep(REQUEST_DELAY)
    return results[:limit]
