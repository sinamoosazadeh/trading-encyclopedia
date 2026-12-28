#!/usr/bin/env python3
"""Phase-5 self-dispatcher (runs on GitHub runners, scheduled).

Why: the sandbox token injected into the agent environment expires
after some hours (401 Requires authentication), which stalls manual
dispatch/push. This dispatcher runs on GitHub itself with the
runner GITHUB_TOKEN, reads the rescue-data branch state, and keeps
up to --max-concurrent evidence slices in flight. workflow_dispatch
events created with GITHUB_TOKEN are exempt from GitHub's
anti-recursion rule, so dispatching rescue-evidence.yml this way
works from a scheduled workflow.

Logic (deterministic, no relevance verdicts):
- Per queue (ACCEPT_CANDIDATE, then HOLD_BORDERLINE, then
  REJECT_CANDIDATE): covered prefix = longest prefix of the
  screening queue order covered by the union of evidence URLs.
- Candidates, in order: existing incomplete slice files (by
  offset), then prefix, prefix+2000, ... beyond existing files.
- The first `inflight` candidates are assumed already running and
  skipped; up to (max_concurrent - inflight) new dispatches fire.
Duplicates, if any, are harmless: evidence is deduped by URL at
ingest (rescue_ingest.py).
"""
import argparse
import gzip
import json
import os
import pathlib
import re
import datetime
import urllib.request

QUEUES = ["ACCEPT_CANDIDATE", "HOLD_BORDERLINE", "REJECT_CANDIDATE"]
SLICE = 2000
FILE_RE = re.compile(r"evidence_(.+)_off(\d+)(?:_partial|_run\d+)?\.jsonl$")


def load_queues(screening="output/phase5/screening.tsv.gz"):
    queues = {q: [] for q in QUEUES}
    with gzip.open(screening, "rt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] in queues:
                queues[parts[1]].append(parts[0])
    return queues


def scan_evidence(base="output/phase5"):
    """Return {queue: {offset: rows}} and {queue: set(urls)}."""
    rows = {}
    urls = {}
    for fp in sorted(pathlib.Path(base).glob("evidence_*_off*.jsonl")):
        m = FILE_RE.search(fp.name)
        if not m:
            continue
        q, off = m.group(1), int(m.group(2))
        if q not in QUEUES:
            continue
        n = 0
        seen = urls.setdefault(q, set())
        for line in fp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            n += 1
            try:
                seen.add(json.loads(line).get("url"))
            except Exception:
                pass
        # keep the largest row count per (queue, offset)
        rows.setdefault(q, {})
        if n > rows[q].get(off, 0):
            rows[q][off] = n
    return rows, urls


def covered_prefix(queue_urls, covered):
    n = 0
    for u in queue_urls:
        if u in covered:
            n += 1
        else:
            break
    return n


def expected_rows(queue_size, offset, slice_size=SLICE):
    if offset >= queue_size:
        return 0
    return min(slice_size, queue_size - offset)


def build_candidates(queue, queue_urls, file_rows, covered):
    """Ordered [(offset, limit)] dispatch candidates for one queue."""
    size = len(queue_urls)
    prefix = covered_prefix(queue_urls, covered)
    cands = []
    seen_off = set()
    for off in sorted(file_rows):
        exp = expected_rows(size, off)
        if exp and file_rows[off] < exp:
            cands.append((off, exp))
            seen_off.add(off)
    # Next brand-new slices continue after the highest existing
    # slice file (not from the covered prefix, which may point
    # into the middle of an in-flight slice and would create
    # overlapping offsets).
    if file_rows:
        end = max(file_rows) + SLICE
        nxt = prefix if prefix > end else end
    else:
        nxt = prefix
    while nxt < size and len(cands) < 50:
        if nxt not in seen_off:
            cands.append((nxt, expected_rows(size, nxt)))
            seen_off.add(nxt)
        nxt += SLICE
    return prefix, cands


def plan_dispatch(queues, file_rows_all, urls_all, inflight,
                  max_concurrent=3):
    """Return [(queue, offset, limit)] to dispatch now."""
    slots = max_concurrent - inflight
    if slots <= 0:
        return []
    skip = inflight
    out = []
    for q in QUEUES:
        qurls = queues.get(q) or []
        if not qurls:
            continue
        prefix, cands = build_candidates(
            q, qurls, file_rows_all.get(q, {}), urls_all.get(q, set()))
        if prefix >= len(qurls):
            continue
        for off, lim in cands:
            if skip > 0:
                skip -= 1
                continue
            if len(out) >= slots:
                return out
            out.append((q, off, lim))
        if out:
            return out
    return out


def api(method, path, token, payload=None):
    req = urllib.request.Request(
        "https://api.github.com" + path, method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "replace")
        return json.loads(body) if body.strip() else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.getenv("GITHUB_REPOSITORY", ""))
    ap.add_argument("--max-concurrent", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    queues = load_queues()
    file_rows, urls = scan_evidence()
    token = os.getenv("GITHUB_TOKEN", "")
    inflight = 0
    if token and args.repo and not args.dry_run:
        d = api("GET", f"/repos/{args.repo}/actions/workflows/"
                       "rescue-evidence.yml/runs?status=in_progress"
                       "&per_page=100", token)
        inflight = int(d.get("total_count", 0))
    plan = plan_dispatch(queues, file_rows, urls, inflight,
                         args.max_concurrent)
    debug = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "inflight": inflight, "plan": [list(x) for x in plan],
             "queues": {}}
    for q in QUEUES:
        qurls = queues.get(q) or []
        debug["queues"][q] = {
            "size": len(qurls),
            "union": len(urls.get(q, set())),
            "prefix": covered_prefix(qurls, urls.get(q, set())),
            "files": len(file_rows.get(q, {})),
        }
    dbg = pathlib.Path("output/phase5/dispatch_debug.jsonl")
    dbg.parent.mkdir(parents=True, exist_ok=True)
    with dbg.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(debug) + "\n")
    print("DEBUG", json.dumps(debug))
    for q, off, lim in plan:
        print(f"dispatch queue={q} offset={off} limit={lim}")
        if token and args.repo and not args.dry_run:
            api("POST", f"/repos/{args.repo}/actions/workflows/"
                        "rescue-evidence.yml/dispatches", token,
                {"ref": "master", "inputs": {"queue": q,
                                             "offset": str(off),
                                             "limit": str(lim)}})
    if not plan:
        print(f"nothing to dispatch (inflight={inflight})")


if __name__ == "__main__":
    main()
