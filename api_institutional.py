"""Institutional & industry connector (Phase-2).

Two layers, both loud-on-failure:

1. Registry layer (offline, deterministic): matches the query against
   `institutional_registry.ENTRIES` -- exchange specifications, FIX
   standards, regulator/central-bank publications, clearing methodology
   and vendor/platform documentation that were verified live at curation
   time. This layer needs no network and no API key, so it works in CI,
   air-gapped mirrors and this sandbox alike.

2. Live layer (best-effort, network permitting):
   * SEC EDGAR full-text search (efts.sec.gov) -- company filings matching
     the query. Requires a descriptive User-Agent; set
     TRADING_ENCYCLOPEDIA_CONTACT_EMAIL. Returns [] with a WARNING when
     unreachable instead of failing the whole `master.py` run.
   * FRED series search (api.stlouisfed.org) -- only when FRED_API_KEY
     is set in the environment; skipped loudly otherwise.

Return shape matches the other api_*.py connectors so `master.py` /
`merge.py` treat it uniformly (provenance `_query` is stamped by master).
"""
import time
from urllib.parse import quote

import requests
from utils import clean_title, is_valid_url, log
from config import API_KEYS, CONTACT_EMAIL, RESULTS_PER_QUERY, REQUEST_DELAY

try:
    import institutional_registry as registry
except Exception:  # pragma: no cover - registry is part of the repo
    registry = None

EDGAR_FTS = "https://efts.sec.gov/LATEST/search-index"
FRED_SEARCH = "https://api.stlouisfed.org/fred/series/search"


def _user_agent():
    email = CONTACT_EMAIL or "research@example.com"
    return "TradingEncyclopedia/3.0 (institutional research; %s)" % email


def _registry_items(query, limit):
    if registry is None:
        log.warning("Institutional: registry module unavailable")
        return []
    items = []
    for e in registry.search_registry(query, limit=limit):
        url = e.get("url", "")
        title = clean_title(e.get("title", ""))
        if not title or not is_valid_url(url):
            continue
        items.append({
            "source": "Institutional",
            "title": title,
            "authors": clean_title(e.get("authors", "-")) or "-",
            "year": str(e.get("year") or ""),
            "pages": "-",
            "venue": e.get("source", "Institutional"),
            "doc_type": e.get("doc_type", "institutional_reference"),
            "abstract": clean_title(e.get("note", ""))[:250],
            "doi": "",
            "url": url,
            "cited_by": 0,
            "language": "en",
            "open_access": e.get("access_level") == "OPEN",
            "keywords": "; ".join((e.get("keywords") or [])[:8]),
            "access_level": e.get("access_level", "OPEN"),
        })
    return items


def _sec_edgar_items(query, limit):
    """Live SEC EDGAR full-text search; [] + warning when unreachable."""
    session = requests.Session()
    session.headers.update({"User-Agent": _user_agent(),
                            "Accept-Encoding": "gzip, deflate",
                            "Host": "efts.sec.gov"})
    results = []
    try:
        r = session.get(EDGAR_FTS, params={
            "q": '"%s"' % query,
            "dateRange": "custom",
            "startdt": "2010-01-01",
            "enddt": "2026-12-26",
        }, timeout=35)
        if r.status_code != 200:
            log.warning("Institutional/SEC-EDGAR: HTTP %s for %r",
                        r.status_code, query[:60])
            return results
        data = r.json()
    except Exception as exc:
        log.warning("Institutional/SEC-EDGAR: request failed for %r: %s",
                    query[:60], type(exc).__name__)
        return results
    hits = (((data or {}).get("hits") or {}).get("hits")) or []
    for hit in hits[:limit]:
        src = hit.get("_source") or {}
        names = src.get("display_names") or []
        forms = src.get("forms") or []
        title = clean_title(names[0] if names else "") or "SEC filing"
        if forms:
            title = "%s (%s)" % (title, forms[0])
        ciks = src.get("ciks") or []
        adsh = str(src.get("adsh") or "")
        primary_doc = src.get("primary_doc") or ""
        if ciks and adsh and primary_doc:
            url = ("https://www.sec.gov/Archives/edgar/data/%s/%s/%s"
                   % (str(ciks[0]).lstrip("0") or "0",
                      adsh.replace("-", ""), primary_doc))
        else:
            url = "https://www.sec.gov/edgar/search/#/q=%s" % quote(query)
        if not is_valid_url(url):
            continue
        results.append({
            "source": "Institutional",
            "title": title,
            "authors": clean_title("SEC EDGAR filing"),
            "year": str(src.get("file_date") or "")[:4],
            "pages": "-",
            "venue": "SEC EDGAR",
            "doc_type": "regulatory_filing",
            "abstract": clean_title(" ".join(forms))[:250],
            "doi": "",
            "url": url,
            "cited_by": 0,
            "language": "en",
            "open_access": True,
            "keywords": "",
            "access_level": "OPEN",
        })
    return results


def _fred_items(query, limit):
    """Live FRED series search when FRED_API_KEY is configured."""
    key = (API_KEYS.get("fred") or "").strip()
    if not key:
        log.debug("Institutional/FRED: skipped (no FRED_API_KEY set)")
        return []
    session = requests.Session()
    session.headers.update({"User-Agent": _user_agent()})
    results = []
    try:
        r = session.get(FRED_SEARCH, params={
            "search_text": query,
            "api_key": key,
            "file_type": "json",
            "limit": min(limit, 50),
        }, timeout=35)
        if r.status_code != 200:
            log.warning("Institutional/FRED: HTTP %s for %r",
                        r.status_code, query[:60])
            return results
        series = (r.json() or {}).get("seriess") or []
    except Exception as exc:
        log.warning("Institutional/FRED: request failed for %r: %s",
                    query[:60], type(exc).__name__)
        return results
    for s in series[:limit]:
        sid = str(s.get("id") or "")
        title = clean_title(s.get("title") or "")
        url = ("https://fred.stlouisfed.org/series/" + sid) if sid else ""
        if not title or not is_valid_url(url):
            continue
        results.append({
            "source": "Institutional",
            "title": title,
            "authors": "Federal Reserve Bank of St. Louis (FRED)",
            "year": "",
            "pages": "-",
            "venue": "FRED",
            "doc_type": "economic_data_series",
            "abstract": clean_title(s.get("units") or "")[:250],
            "doi": "",
            "url": url,
            "cited_by": 0,
            "language": "en",
            "open_access": True,
            "keywords": "; ".join(s.get("tags") or [])[:200],
            "access_level": "OPEN",
        })
    return results


def search(query, limit=RESULTS_PER_QUERY):
    """Registry matches first, then live SEC-EDGAR / FRED supplements."""
    results = _registry_items(query, limit)
    time.sleep(REQUEST_DELAY if results else 0)
    if len(results) < limit:
        live = _sec_edgar_items(query, limit - len(results))
        seen = {r["url"] for r in results}
        results.extend(r for r in live if r["url"] not in seen)
    if len(results) < limit:
        fred = _fred_items(query, limit - len(results))
        seen = {r["url"] for r in results}
        results.extend(r for r in fred if r["url"] not in seen)
    return results[:limit]
