"""EconStor connector (RePEc replacement).

Phase-1 decision, based on RePEc's own documentation ("getting the
metadata", ideas.repec.org/getdata.html): the official RePEc API is
behind a written application ("An API is now available... specific slices
at regular intervals"), and the old ``api.repec.org/call.cgi`` endpoint
used by the previous ``api_repec.py`` returns nothing useful -- one
reason RePEc contributed 0 items to the 2026-10-15 corpus.

EconStor (ZBW Leibniz Information Centre for Economics) is one of the
largest RePEc archives and exposes:
* a DSpace 7 REST search API (used here), and
* an OAI-PMH endpoint at https://www.econstor.eu/oai/request
  (``verb=Identify`` verified live 2026-12-26).

Harvesting note: the www.econstor.eu frontend sits behind bot
protection; if REST search is blocked from your network the connector
logs a loud warning and returns [] rather than failing silently.
"""
import time

import requests
from utils import clean_title, clean_authors, is_english, is_valid_url, log, offtopic_leak, hard_finance
from config import RESULTS_PER_QUERY, REQUEST_DELAY

BASE = "https://www.econstor.eu/server/api/discover/search/objects"
PUBLIC_BASE = "https://www.econstor.eu"


def _meta(item, field):
    """DSpace metadata map -> first value of a dc.* field (defensive)."""
    md = item.get("metadata") or {}
    vals = md.get(field) or []
    if vals and isinstance(vals, list):
        return str(vals[0].get("value", "") or "")
    return ""


def _all_meta(item, field):
    md = item.get("metadata") or {}
    vals = md.get(field) or []
    return [str(v.get("value", "")) for v in vals if isinstance(v, dict)]


def search(query, limit=RESULTS_PER_QUERY):
    session = requests.Session()
    session.headers.update({"User-Agent": "TradingEncyclopedia/3.0 (EconStor search)"})
    results = []
    page = 0
    batch = min(limit, 20)
    while len(results) < limit:
        params = {"query": query, "page": page, "size": batch}
        try:
            r = session.get(BASE, params=params, timeout=35)
        except Exception as exc:
            log.warning("EconStor: request failed for %r: %s", query[:40], type(exc).__name__)
            break
        if r.status_code != 200:
            log.warning(
                "EconStor: HTTP %s for %r (frontend may be bot-protected; "
                "OAI-PMH at /oai/request remains available)",
                r.status_code, query[:60],
            )
            break
        try:
            data = r.json()
        except Exception:
            log.warning("EconStor: non-JSON response for %r", query[:40])
            break
        embedded = data.get("_embedded") or {}
        items = embedded.get("objects") or []
        if not items:
            break
        for item in items:
            title = clean_title(_meta(item, "dc.title"))
            if not title or not is_english(title):
                continue
            if offtopic_leak(title) and not hard_finance(title):
                continue
            authors = clean_authors(
                [{"name": a} for a in _all_meta(item, "dc.contributor.author")]
            )
            doi = _meta(item, "dc.identifier.doi")
            uuid = item.get("uuid", "")
            handle = item.get("handle", "")
            if handle:
                url = PUBLIC_BASE + "/handle/" + handle if not handle.startswith("http") else handle
            elif uuid:
                url = PUBLIC_BASE + "/entities/publication/" + uuid
            elif doi:
                url = "https://doi.org/" + doi
            else:
                url = ""
            if not is_valid_url(url):
                continue
            results.append({
                "source": "EconStor",
                "title": title,
                "authors": authors,
                "year": _meta(item, "dc.date.issued")[:4],
                "pages": "-",
                "venue": _meta(item, "dc.publisher") or _meta(item, "dc.relation.ispartof"),
                "doc_type": (_meta(item, "dc.type") or "working_paper")[:30],
                "abstract": clean_title(_meta(item, "dc.description.abstract"))[:250],
                "doi": doi,
                "url": url,
                "cited_by": 0,
                "language": "en",
                "open_access": True,
                "keywords": "; ".join(_all_meta(item, "dc.subject")[:8]),
                "access_level": "OPEN",
            })
        page += 1
        total = ((data.get("page") or {}).get("totalElements")) or 0
        if page * batch >= total:
            break
        time.sleep(REQUEST_DELAY)
    return results[:limit]
