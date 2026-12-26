#!/usr/bin/env python3
"""Phase-5 rescue evidence harvester (bulk, resumable).

For each URL queued by rescue_screen.py, re-fetch REAL evidence
(abstract/metadata) from the six original source APIs only:
Crossref, arXiv, EuropePMC, CORE, OpenAlex, Semantic Scholar.
Keys are read from the local gitignored .env (CORE_API_KEY,
OPENALEX_API_KEY, SEMANTIC_SCHOLAR_API_KEY, SPRINGER_* are not used
here because Springer is not one of the six corpus sources;
CONTACT_EMAIL is used for Crossref polite pool if set).

Resumable: URLs already present in the output JSONL are skipped
unless they are recorded fetch_failed and --retry-failed is given.
Each record carries evidence_level in {abstract, metadata_only,
fetch_failed} plus the source actually used and a short error class
on failure. No verdict is made here: relevance adjudication happens
in the audit step on top of this evidence.

Usage:
  python3 rescue_evidence.py --queue ACCEPT_CANDIDATE --limit 100
  python3 rescue_evidence.py --urls-file output/phase5/calibration.jsonl --limit 6
Network: requires open egress to the six APIs (not available in some
sandboxes); failures are recorded honestly per URL.
"""
import argparse
import gzip
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DOI_RE = re.compile(r"(10\.\d{4,9}/[^\s?#\"']+)")
ARXIV_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})")
CORE_RE = re.compile(r"core\.ac\.uk/(?:works|download)/(\d+)")
OPENALEX_RE = re.compile(r"openalex\.org/(W\d+)")
EPMC_RE = re.compile(r"europepmc\.org/article/([A-Z]+)/([^/\s]+)")
S2_RE = re.compile(r"semanticscholar\.org/paper/([^/\s]+)")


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


def fetch_json(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": "trading-encyclopedia-rescue/0.1", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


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


def ev_crossref(doi, timeout):
    q = {"mailto": os.getenv("TRADING_ENCYCLOPEDIA_CONTACT_EMAIL", "")}
    url = ("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
           + ("?" + urllib.parse.urlencode(q) if q["mailto"] else ""))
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


def ev_arxiv(aid, timeout):
    url = ("https://export.arxiv.org/api/query?id_list=" + aid)
    req = urllib.request.Request(
        url, headers={"User-Agent": "trading-encyclopedia-rescue/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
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
    return {"title": w.get("title"), "abstract": inv_index_to_text(
        w.get("abstract_inverted_index")), "venue": None,
        "year": w.get("publication_year"),
        "cited": w.get("cited_by_count")}


def ev_europepmc(doi, timeout):
    q = urllib.parse.urlencode({"query": f"DOI:{doi}",
                                  "format": "json", "resultType": "core"})
    d = fetch_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                   + q, timeout=timeout)
    res = (d.get("resultList") or {}).get("result") or []
    if not res:
        raise ValueError("europepmc no result")
    r = res[0]
    return {"title": r.get("title"), "abstract": r.get("abstractText"),
            "venue": r.get("journalInfo", {}).get("journal", {}).get("title")
            if isinstance(r.get("journalInfo"), dict) else None,
            "year": r.get("pubYear"), "cited": r.get("citedByCount")}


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


def fetch_evidence(url, preferred_src, timeout):
    doi = extract_doi(url)
    aid = extract_arxiv(url)
    core_id = m.group(1) if (m := CORE_RE.search(url)) else None
    oa_id = m.group(1) if (m := OPENALEX_RE.search(url)) else None
    attempts = []
    if aid:
        attempts.append(("arXiv", lambda: ev_arxiv(aid, timeout)))
    if preferred_src == "Crossref" and doi:
        attempts.append(("Crossref", lambda: ev_crossref(doi, timeout)))
    if preferred_src == "EuropePMC" and doi:
        attempts.append(("EuropePMC", lambda: ev_europepmc(doi, timeout)))
    if preferred_src == "CORE" and (core_id or doi):
        attempts.append(("CORE", lambda: ev_core(core_id, doi, timeout)))
    if preferred_src == "OpenAlex" and (doi or oa_id):
        attempts.append(("OpenAlex", lambda: ev_openalex(doi, oa_id, timeout)))
    if preferred_src == "SemanticScholar" and doi:
        attempts.append(("SemanticScholar", lambda: ev_s2(doi, timeout)))
    if core_id and all(n != "CORE" for n, _ in attempts):
        attempts.append(("CORE", lambda: ev_core(core_id, doi, timeout)))
    # fallbacks in a fixed order
    for name, fn in [("Crossref", lambda: ev_crossref(doi, timeout)),
                     ("OpenAlex", lambda: ev_openalex(doi, oa_id, timeout)),
                     ("EuropePMC", lambda: ev_europepmc(doi, timeout)),
                     ("SemanticScholar", lambda: ev_s2(doi, timeout))]:
        if doi and all(n != name for n, _ in attempts):
            attempts.append((name, fn))
    errors = []
    for name, fn in attempts:
        try:
            ev = fn()
            ev["source_used"] = name
            ev["evidence_level"] = "abstract" if ev.get("abstract") \
                else "metadata_only"
            ev["doi"] = doi
            ev["arxiv_id"] = aid
            return ev
        except Exception as e:  # noqa: BLE001 - record class, keep going
            errors.append(f"{name}:{type(e).__name__}")
    return {"source_used": None, "evidence_level": "fetch_failed",
            "doi": doi, "arxiv_id": aid, "errors": errors}


def load_targets(args):
    if args.urls_file:
        out = []
        for line in pathlib.Path(args.urls_file).read_text(
                encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out.append((r["url"], r.get("src") or r.get("source") or ""))
        return out
    out = []
    with gzip.open("output/phase5/screening.tsv.gz", "rt",
                   encoding="utf-8") as f:
        for line in f:
            url, q, _why, src = line.rstrip("\n").split("\t")
            if q == args.queue:
                out.append((url, src))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default="ACCEPT_CANDIDATE")
    ap.add_argument("--urls-file", default="")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--offset", type=int, default=0,
                    help="skip this many queue entries before slicing")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--delay", type=float, default=0.2)
    ap.add_argument("--out", default="output/phase5/evidence_bulk.jsonl")
    ap.add_argument("--retry-failed", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    targets = load_targets(args)
    done = {}
    outp = pathlib.Path(args.out)
    if outp.exists():
        for line in outp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[r["url"]] = r.get("evidence_level")
    targets = targets[args.offset:]
    todo = [(u, s) for u, s in targets
            if u not in done or (args.retry_failed
                                 and done[u] == "fetch_failed")][:args.limit]
    outp.parent.mkdir(parents=True, exist_ok=True)
    counts = {"abstract": 0, "metadata_only": 0, "fetch_failed": 0}
    with outp.open("a", encoding="utf-8") as fh:
        for i, (url, src) in enumerate(todo, 1):
            ev = fetch_evidence(url, src, args.timeout)
            ev["url"] = url
            ev["preferred_src"] = src
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
            fh.flush()
            counts[ev["evidence_level"]] = \
                counts.get(ev["evidence_level"], 0) + 1
            if args.delay:
                time.sleep(args.delay)
            if i % 25 == 0:
                print(f"...{i}/{len(todo)} {dict(counts)}", flush=True)
    print(f"processed={len(todo)} counts={counts} out={outp}")


if __name__ == "__main__":
    main()
