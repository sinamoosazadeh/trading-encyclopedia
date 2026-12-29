#!/usr/bin/env python3
"""Phase-5 rescue evidence harvester v5 (bulk, resumable).

For each URL queued by rescue_screen.py, re-fetch REAL evidence
(abstract/metadata) from the six original source APIs only:
Crossref, arXiv, EuropePMC, CORE, OpenAlex, Semantic Scholar.
Keys are read from the local gitignored .env (CORE_API_KEY,
OPENALEX_API_KEY, SEMANTIC_SCHOLAR_API_KEY; CONTACT_EMAIL for the
Crossref polite pool). Springer is not a corpus source and is not
called.

v5 changes (batch 38): --prefer-abstract retries keep the first
metadata-only result as fallback and keep trying other sources
for an abstract before returning.

v4 changes (batch 10): optional --workers N thread pool. Per-host
spacing is enforced by slot reservation under a lock, so arXiv
calls stay >=3s apart while other hosts proceed in parallel.

v3 changes (see PHASE5_RESCUE_STATUS_FA.md batch 10): shorter
Retry-After cap (10s), no generic SemanticScholar attempt (only
32 old rows; unauthenticated 429s wasted minutes), no EuropePMC
title-search fallback (biomedical index, near-zero yield here;
EuropePMC identifier lookup kept). Workflow runs use --timeout 12.

v2 fixes learned from run off0 (see PHASE5_RESCUE_STATUS_FA.md):
- Landing-page URLs without DOI/OpenAlex/arXiv ids now fall back to
  TITLE search (OpenAlex -> Crossref -> EuropePMC) using the stored
  title, accepted only under a strict title-containment check, so a
  wrong-paper match cannot silently become evidence.
- arXiv-API calls are spaced >=3s apart per host (arXiv etiquette);
  arXiv items try OpenAlex via the arXiv DOI (10.48550/arXiv.*)
  first, which is far less rate-limited.
- HTTP 429/503 are retried once honouring Retry-After (capped 30s);
  per-host minimum intervals apply to every API host.
- Errors record the HTTP status code; an empty attempt list is
  recorded explicitly as no_identifier_or_title.

Resumable: URLs already in the output JSONL are skipped unless
fetch_failed and --retry-failed is given. Records carry
evidence_level in {abstract, metadata_only, fetch_failed},
source_used, match_method (identifier|title_search), and errors.
No relevance verdict is made here.
"""
import argparse
import gzip
import json
import os
import pathlib
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DOI_RE = re.compile(r"(10\.\d{4,9}/[^\s?#\"']+)")
ARXIV_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})")
CORE_RE = re.compile(r"core\.ac\.uk/(?:works|download)/(\d+)")
OPENALEX_RE = re.compile(r"openalex\.org/(W\d+)")
HOST_INTERVAL = {
    "export.arxiv.org": 3.0,
    "api.openalex.org": 0.15,
    "api.crossref.org": 0.15,
    "www.ebi.ac.uk": 0.2,
    "api.core.ac.uk": 0.25,
    "api.semanticscholar.org": 1.0,
}
_last = {}
_last_lock = threading.Lock()


def load_dotenv(path=".env"):
    p = pathlib.Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def extract_doi(url: str):
    m = DOI_RE.search(urllib.parse.unquote(url))
    if not m:
        return None
    doi = m.group(1).rstrip(").,;")
    doi = re.sub(r"\.pdfdirect$", "", doi)
    doi = re.sub(r"\.pdf$", "", doi)
    return doi or None


def extract_arxiv(url: str):
    m = ARXIV_RE.search(url)
    return m.group(1) if m else None


def arxiv_doi(aid: str):
    return f"10.48550/arXiv.{aid}"


def _throttle(host):
    """Reserve the next slot for this host (thread-safe)."""
    interval = HOST_INTERVAL.get(host, 0.15)
    with _last_lock:
        now = time.time()
        start = max(now, _last.get(host, 0.0))
        _last[host] = start + interval
    if start > now:
        time.sleep(start - now)


def http_get(url, headers=None, timeout=20):
    """GET bytes with one 429/503 retry honouring Retry-After."""
    host = urllib.parse.urlparse(url).hostname or ""
    last_exc = None
    for attempt in range(2):
        _throttle(host)
        req = urllib.request.Request(url, headers={
            "User-Agent": "trading-encyclopedia-rescue/0.5", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last_exc = e
            if e.code in (429, 503) and attempt == 0:
                ra = e.headers.get("Retry-After", "5") if e.headers else "5"
                try:
                    wait = min(float(ra), 10.0)
                except ValueError:
                    wait = 5.0
                time.sleep(wait)
                continue
            raise
    raise last_exc


def fetch_json(url, headers=None, timeout=20):
    return json.loads(http_get(url, headers, timeout).decode("utf-8", "replace"))


def strip_jats(text):
    if not text:
        return None
    return " ".join(re.sub(r"<[^>]+>", " ", text).split()) or None


def inv_index_to_text(inv):
    if not inv:
        return None
    words = []
    for w, poss in inv.items():
        for p in poss:
            words.append((p, w))
    return " ".join(w for _, w in sorted(words)) or None


def _norm_tokens(s):
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))


def title_contained(stored: str, fetched: str) -> bool:
    """True when (nearly) all stored-title tokens appear in fetched.

    Stored titles may be truncated, hence containment in the stored
    direction rather than symmetric Jaccard.
    """
    a, b = _norm_tokens(stored), _norm_tokens(fetched)
    if len(a) < 3 or not b:
        return False
    return len(a & b) / len(a) >= 0.9


def ev_crossref(doi, timeout):
    mail = os.getenv("TRADING_ENCYCLOPEDIA_CONTACT_EMAIL", "")
    url = ("https://api.crossref.org/works/"
           + urllib.parse.quote(doi, safe="")
           + (f"?mailto={urllib.parse.quote(mail)}" if mail else ""))
    m = fetch_json(url, timeout=timeout)["message"]
    year = None
    try:
        year = m["issued"]["date-parts"][0][0]
    except Exception:
        pass
    return {"title": (m.get("title") or [None])[0],
            "abstract": strip_jats(m.get("abstract")),
            "venue": (m.get("container-title") or [None])[0],
            "year": year, "cited": m.get("is-referenced-by-count")}


def ev_crossref_title(title, timeout):
    mail = os.getenv("TRADING_ENCYCLOPEDIA_CONTACT_EMAIL", "")
    q = {"query.title": title, "rows": "3"}
    if mail:
        q["mailto"] = mail
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(q)
    items = fetch_json(url, timeout=timeout)["message"].get("items") or []
    for it in items:
        t = (it.get("title") or [None])[0]
        if t and title_contained(title, t):
            ev = ev_crossref(it["DOI"], timeout)
            ev["match_method"] = "title_search"
            return ev
    raise ValueError("title_search_no_match")


def ev_arxiv(aid, timeout):
    url = "https://export.arxiv.org/api/query?id_list=" + aid
    raw = http_get(url, timeout=timeout)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    e = ET.fromstring(raw).find("a:entry", ns)
    if e is None:
        raise ValueError("arxiv entry not found")
    title = e.findtext("a:title", default="", namespaces=ns).strip()
    summ = e.findtext("a:summary", default="", namespaces=ns).strip()
    return {"title": title, "abstract": summ or None, "venue": "arXiv",
            "year": None, "cited": None}


def ev_openalex(doi, wid, timeout):
    key = os.getenv("OPENALEX_API_KEY", "")
    if wid:
        url = f"https://api.openalex.org/works/{wid}"
    else:
        url = ("https://api.openalex.org/works/doi:"
               + urllib.parse.quote(doi, safe=""))
    if key:
        url += ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(key)
    w = fetch_json(url, timeout=timeout)
    return {"title": w.get("title"),
            "abstract": inv_index_to_text(w.get("abstract_inverted_index")),
            "venue": None, "year": w.get("publication_year"),
            "cited": w.get("cited_by_count")}


def ev_openalex_title(title, timeout):
    key = os.getenv("OPENALEX_API_KEY", "")
    q = {"search": title, "per-page": "3"}
    if key:
        q["api_key"] = key
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(q)
    for w in fetch_json(url, timeout=timeout).get("results") or []:
        if w.get("title") and title_contained(title, w["title"]):
            ev = {"title": w.get("title"),
                  "abstract": inv_index_to_text(
                      w.get("abstract_inverted_index")),
                  "venue": None, "year": w.get("publication_year"),
                  "cited": w.get("cited_by_count"),
                  "match_method": "title_search"}
            return ev
    raise ValueError("title_search_no_match")


def ev_europepmc(doi, timeout):
    q = urllib.parse.urlencode({"query": f"DOI:{doi}", "format": "json",
                                  "resultType": "core"})
    d = fetch_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                   + q, timeout=timeout)
    res = (d.get("resultList") or {}).get("result") or []
    if not res:
        raise ValueError("europepmc no result")
    r = res[0]
    ji = r.get("journalInfo") if isinstance(r.get("journalInfo"), dict) else {}
    return {"title": r.get("title"), "abstract": r.get("abstractText"),
            "venue": (ji.get("journal") or {}).get("title"),
            "year": r.get("pubYear"), "cited": r.get("citedByCount")}


def ev_europepmc_title(title, timeout):
    q = urllib.parse.urlencode(
        {"query": f'TITLE:"{title}"', "format": "json",
         "resultType": "core", "pageSize": "3"})
    d = fetch_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                   + q, timeout=timeout)
    for r in (d.get("resultList") or {}).get("result") or []:
        if r.get("title") and title_contained(title, r["title"]):
            ev = ev_europepmc(r["doi"], timeout) if r.get("doi") else {
                "title": r.get("title"), "abstract": r.get("abstractText"),
                "venue": None, "year": r.get("pubYear"),
                "cited": r.get("citedByCount")}
            ev["match_method"] = "title_search"
            return ev
    raise ValueError("title_search_no_match")


def ev_core(core_id, doi, timeout):
    key = os.getenv("CORE_API_KEY", "")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    if core_id:
        url = f"https://api.core.ac.uk/v3/works/{core_id}"
    else:
        q = urllib.parse.quote(f'doi:"{doi}"')
        url = f"https://api.core.ac.uk/v3/search/works?q={q}&limit=1"
    d = fetch_json(url, headers=headers, timeout=timeout)
    w = d if core_id else ((d.get("results") or [{}])[0])
    return {"title": w.get("title"), "abstract": w.get("abstract"),
            "venue": w.get("publisher"), "year": w.get("yearPublished"),
            "cited": w.get("citationCount")}


def ev_s2(doi, timeout):
    key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "")
    headers = {"x-api-key": key} if key else {}
    url = ("https://api.semanticscholar.org/graph/v1/paper/DOI:"
           + urllib.parse.quote(doi, safe="")
           + "?fields=title,abstract,year,venue,citationCount,externalIds")
    w = fetch_json(url, headers=headers, timeout=timeout)
    return {"title": w.get("title"), "abstract": w.get("abstract"),
            "venue": w.get("venue"), "year": w.get("year"),
            "cited": w.get("citationCount")}


def _err_name(name, e):
    if isinstance(e, urllib.error.HTTPError):
        return f"{name}:HTTP{e.code}"
    return f"{name}:{type(e).__name__}"


def fetch_evidence(url, preferred_src, title, timeout,
                   prefer_abstract=False):
    doi = extract_doi(url)
    aid = extract_arxiv(url)
    core_id = m.group(1) if (m := CORE_RE.search(url)) else None
    oa_id = m.group(1) if (m := OPENALEX_RE.search(url)) else None
    adoi = arxiv_doi(aid) if aid else None
    attempts = []

    def add(name, fn):
        if all(n != name for n, _ in attempts):
            attempts.append((name, fn))

    if aid:
        add("OpenAlex", lambda: ev_openalex(adoi, None, timeout))
        add("arXiv", lambda: ev_arxiv(aid, timeout))
        add("Crossref", lambda: ev_crossref(adoi, timeout))
    if preferred_src == "Crossref" and doi:
        add("Crossref", lambda: ev_crossref(doi, timeout))
    if preferred_src == "EuropePMC" and doi:
        add("EuropePMC", lambda: ev_europepmc(doi, timeout))
    if preferred_src == "CORE" and (core_id or doi):
        add("CORE", lambda: ev_core(core_id, doi, timeout))
    if preferred_src == "OpenAlex" and (doi or oa_id):
        add("OpenAlex", lambda: ev_openalex(doi, oa_id, timeout))
    if preferred_src == "SemanticScholar" and doi:
        add("SemanticScholar", lambda: ev_s2(doi, timeout))
    if doi:
        for name, fn in [("Crossref", lambda: ev_crossref(doi, timeout)),
                         ("OpenAlex", lambda: ev_openalex(doi, oa_id, timeout)),
                         ("EuropePMC", lambda: ev_europepmc(doi, timeout))]:
            add(name, fn)
    if core_id:
        add("CORE", lambda: ev_core(core_id, doi, timeout))
    if title:
        add("OpenAlex", lambda: ev_openalex_title(title, timeout))
        add("Crossref", lambda: ev_crossref_title(title, timeout))

    def finish(ev, name):
        ev.setdefault("match_method", "identifier")
        ev["source_used"] = name
        ev["evidence_level"] = "abstract" if ev.get("abstract") \
            else "metadata_only"
        ev["doi"] = doi or adoi
        ev["arxiv_id"] = aid
        return ev

    errors = []
    fallback = None
    for name, fn in attempts:
        try:
            ev = fn()
        except Exception as e:  # noqa: BLE001 - record and keep going
            errors.append(_err_name(name, e))
            continue
        if ev.get("abstract") or not prefer_abstract:
            return finish(ev, name)
        if fallback is None:
            fallback = (ev, name)
    if fallback is not None:
        return finish(fallback[0], fallback[1])
    if not attempts:
        errors.append("no_identifier_or_title")
    return {"source_used": None, "evidence_level": "fetch_failed",
            "match_method": None, "doi": doi or adoi, "arxiv_id": aid,
            "errors": errors}


def load_targets(args):
    if args.urls_file:
        out = []
        for line in pathlib.Path(args.urls_file).read_text(
                encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out.append((r["url"], r.get("src") or r.get("source") or "",
                            (r.get("stored") or {}).get("title", "")))
        return out
    out = []
    with gzip.open("output/phase5/screening.tsv.gz", "rt",
                   encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            url, q, _why, src = parts[:4]
            title = parts[4] if len(parts) > 4 else ""
            if q == args.queue:
                out.append((url, src, title))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default="ACCEPT_CANDIDATE")
    ap.add_argument("--urls-file", default="")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--offset", type=int, default=0,
                    help="skip this many queue entries before slicing")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--delay", type=float, default=0.0,
                    help="extra seconds between URLs (host limits apply anyway)")
    ap.add_argument("--out", default="output/phase5/evidence_bulk.jsonl")
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--workers", type=int, default=1,
                    help="parallel fetch threads (host spacing still enforced)")
    ap.add_argument("--prefer-abstract", action="store_true",
                    help="keep trying sources for an abstract even after a metadata-only hit")
    args = ap.parse_args()
    load_dotenv()
    targets = load_targets(args)[args.offset:]
    done = {}
    outp = pathlib.Path(args.out)
    if outp.exists():
        for line in outp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[r["url"]] = r.get("evidence_level")
    todo = [(u, s, t) for u, s, t in targets
            if u not in done or (args.retry_failed
                                 and done[u] == "fetch_failed")][:args.limit]
    outp.parent.mkdir(parents=True, exist_ok=True)
    counts = {"abstract": 0, "metadata_only": 0, "fetch_failed": 0}

    def process(item):
        url, src, title = item
        ev = fetch_evidence(url, src, title, args.timeout,
                                  args.prefer_abstract)
        ev["url"] = url
        ev["preferred_src"] = src
        if args.delay:
            time.sleep(args.delay)
        return ev

    with outp.open("a", encoding="utf-8") as fh:
        def record(ev):
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
            fh.flush()
            counts[ev["evidence_level"]] = \
                counts.get(ev["evidence_level"], 0) + 1

        if args.workers and args.workers > 1:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            with ThreadPoolExecutor(max_workers=args.workers) as ex:
                futs = [ex.submit(process, it) for it in todo]
                for i, fut in enumerate(as_completed(futs), 1):
                    record(fut.result())
                    if i % 25 == 0:
                        print(f"...{i}/{len(todo)} {dict(counts)}", flush=True)
        else:
            for i, item in enumerate(todo, 1):
                record(process(item))
                if i % 25 == 0:
                    print(f"...{i}/{len(todo)} {dict(counts)}", flush=True)
    print(f"processed={len(todo)} counts={counts} out={outp}")


if __name__ == "__main__":
    main()
