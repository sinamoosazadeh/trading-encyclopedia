"""DOAJ connector (API v3).

Phase-1 fix: the previous implementation used the retired v1/v2 calling
convention (``/api/search/articles`` with ``search_query``/``search_field``
params) and silently returned [] on every query -- one reason DOAJ
contributed 0 items to the 2026-10-15 corpus. The current API is
``GET https://doaj.org/api/v3/search/articles/{query}?page=N&pageSize=M``
(no key required for search; verified live 2026-12-26, response carries
the same ``bibjson`` shape this parser expects).
"""
import time
from urllib.parse import quote

import requests
from utils import retry_get, clean_title, clean_authors, is_english, is_valid_url, log, offtopic_leak, hard_finance
from config import RESULTS_PER_QUERY, REQUEST_DELAY

BASE = "https://doaj.org/api/v3/search/articles"


def _search_url(query, page=1, page_size=100):
    return BASE + "/" + quote(str(query))


def search(query, limit=RESULTS_PER_QUERY):
    session = requests.Session()
    results = []
    page = 1
    batch = min(limit, 100)
    while len(results) < limit:
        params = {"page": page, "pageSize": batch}
        r = retry_get(session, _search_url(query), params=params)
        if not r:
            log.warning("DOAJ: no response (page %s) for %r", page, query[:40])
            break
        try:
            data = r.json()
        except Exception:
            log.warning("DOAJ: non-JSON response for %r", query[:40])
            break
        items = data.get("results", []) or []
        total = data.get("total", 0) or 0
        if not items:
            break
        for item in items:
            bib = item.get("bibjson", {})
            title = clean_title(bib.get("title", ""))
            if not title or not is_english(title):
                continue
            if offtopic_leak(title) and not hard_finance(title):
                continue
            raw = bib.get("author", [])
            authors = clean_authors([{"name": a.get("name", "")} for a in raw])
            idents = bib.get("identifier", [])
            doi = next((i.get("id", "") for i in idents if i.get("type") == "doi"), "")
            links = bib.get("link", [])
            url = ""
            for lnk in links:
                if lnk.get("type") in ("fulltext", "pdf"):
                    url = lnk.get("url", "")
                    break
            if not url and doi:
                url = "https://doi.org/" + doi
            if not is_valid_url(url):
                continue
            sp, ep = bib.get("start_page", ""), bib.get("end_page", "")
            pages = "-"
            if sp and ep:
                try:
                    pages = str(int(ep) - int(sp) + 1)
                except Exception:
                    pages = str(sp) + "-" + str(ep)
            elif sp:
                pages = str(sp)
            jrnl = bib.get("journal") or {}
            yr = str(bib.get("year") or "")
            ab = str(bib.get("abstract") or "")[:250]
            kws = [k.get("term", "") for k in (bib.get("keywords") or []) if k.get("term")]
            rec = {
                "source": "DOAJ",
                "title": title,
                "authors": authors,
                "year": yr,
                "pages": pages,
                "venue": jrnl.get("title", ""),
                "doc_type": "journal_article",
                "abstract": ab,
                "doi": doi,
                "url": url,
                "cited_by": 0,
                "language": "en",
                "open_access": True,
                "keywords": "; ".join(kws[:8]),
            }
            rec["access_level"] = "OPEN"
            results.append(rec)
        if page * batch >= total:
            break
        page += 1
        time.sleep(REQUEST_DELAY)
    return results[:limit]
