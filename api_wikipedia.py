"""Wikipedia connector.

Why this exists: the scholarly APIs (Crossref/OpenAlex/arXiv/CORE/...)
structurally cannot cover the practitioner half of the taxonomy --
Wyckoff/VSA, Elliott Wave, Ichimoku, Gann, Renko, Heikin-Ashi, chart
patterns, market profile, scalping, MT4/MT5, prop-firm rules, ... .
Those terms have almost no presence in journal indexes (in the
2026-10-15 corpus, F06 titles with any finance word: 6.2%), so no amount
of extra Crossref querying fills them. Wikipedia/Wikimedia has a
canonical, freely licensed article for most encyclopedia *terms*, which
is exactly what a term-level coverage claim needs.

Endpoint: MediaWiki Action API (generator=search), no key required.
Set TRADING_ENCYCLOPEDIA_CONTACT_EMAIL for a descriptive User-Agent,
per Wikimedia etiquette.
"""
import time
from urllib.parse import quote

import requests
from utils import clean_title, is_english, is_valid_url, log
from config import CONTACT_EMAIL, RESULTS_PER_QUERY, REQUEST_DELAY

BASE = "https://en.wikipedia.org/w/api.php"


def search(query, limit=RESULTS_PER_QUERY):
    headers = {
        "User-Agent": (
            "TradingEncyclopedia/3.0 (Wikipedia term links; mailto:"
            + (CONTACT_EMAIL or "unset")
            + ")"
        ),
        "Api-User-Agent": "TradingEncyclopedia/3.0",
    }
    session = requests.Session()
    session.headers.update(headers)
    results = []
    offset = 0
    batch = min(limit, 50)
    while len(results) < limit:
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": 0,
            "gsrlimit": batch,
            "gsroffset": offset,
            "prop": "extracts|info",
            "explaintext": 1,
            "exintro": 1,
            "exchars": 400,
            "inprop": "url",
            "format": "json",
            "formatversion": 2,
            "redirects": 1,
        }
        try:
            r = session.get(BASE, params=params, timeout=35)
            if r.status_code == 429:
                time.sleep(10)
                continue
            if r.status_code != 200:
                log.debug("Wikipedia HTTP %s on %r", r.status_code, query[:40])
                break
            data = r.json()
        except Exception as exc:  # network, JSON, ...
            log.debug("Wikipedia error on %r: %s", query[:40], type(exc).__name__)
            break
        pages = ((data.get("query") or {}).get("pages")) or []
        if not pages:
            break
        # generator=search preserves relevance order via the "index" field.
        pages.sort(key=lambda p: p.get("index", 999))
        for page in pages:
            title = clean_title(page.get("title", ""))
            if not title or not is_english(title):
                continue
            url = (
                (page.get("fullurl") or "")
                or "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
            )
            if not is_valid_url(url):
                continue
            results.append({
                "source": "Wikipedia",
                "title": title,
                "authors": "-",
                "year": "",
                "pages": "-",
                "venue": "Wikipedia (Wikimedia)",
                "doc_type": "encyclopedia_article",
                "abstract": clean_title(page.get("extract", ""))[:250],
                "doi": "",
                "url": url,
                "cited_by": 0,
                "language": "en",
                "open_access": True,
                "keywords": "",
                "access_level": "OPEN",
            })
        offset += batch
        if len(pages) < batch:
            break
        time.sleep(REQUEST_DELAY)
    return results[:limit]
