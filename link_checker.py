#!/usr/bin/env python3
"""Phase-3 link liveness checker.

Checks every unique URL in the Phase-2 unified corpus
(`build_phase2.collect()`) and records, per URL: HTTP status class,
final URL after redirects, latency, and a replacement suggestion for
dead links. Results are appended to a resumable JSONL cache
(output/phase3/link_cache.jsonl); re-running skips already-checked URLs
unless --recheck is given.

Status taxonomy (see classify_status):
  LIVE            2xx/3xx final response
  DEAD            404 / 410 (proven gone at that URL)
  GATED           401 / 403 (paywall, login wall or bot protection --
                  the resource may exist; do NOT treat as dead)
  RATE_LIMITED    429
  SERVER_ERROR    5xx
  CLIENT_ERROR    other 4xx
  REDIRECT_LOOP   too many redirects
  TIMEOUT         request exceeded --timeout
  UNREACHABLE     connection/DNS failure (in restricted-egress sandboxes
                  this is expected for most non-allowlisted hosts and
                  proves nothing about the URL itself)
  UNREACHABLE_SSL TLS verification failure
  INVALID         malformed URL

Usage:
  python3 link_checker.py [--workers 16] [--timeout 10] [--limit N]
                          [--source substr] [--recheck]
  python3 link_checker.py --report-only    # rebuild report from cache
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter, defaultdict
from pathlib import Path

try:
    import requests
except ImportError:  # stdlib-only environments: every check -> UNREACHABLE
    requests = None

OUT = Path("output/phase3")
CACHE = OUT / "link_cache.jsonl"
UA = ("Mozilla/5.0 (compatible; TradingEncyclopedia-LinkChecker/1.0; "
      "research link audit)")


def classify_status(code):
    """Map an HTTP status code to a liveness class (pure, unit-tested)."""
    if code is None:
        return "UNREACHABLE"
    if 200 <= code < 400:
        return "LIVE"
    if code in (404, 410):
        return "DEAD"
    if code in (401, 403):
        return "GATED"
    if code == 429:
        return "RATE_LIMITED"
    if 500 <= code < 600:
        return "SERVER_ERROR"
    if 400 <= code < 500:
        return "CLIENT_ERROR"
    return "UNREACHABLE"


def classify_exception(exc):
    name = type(exc).__name__
    msg = str(exc).lower()
    if name in ("Timeout", "TimeoutError", "ConnectTimeout", "ReadTimeout") \
            or "timeout" in msg or "timed out" in msg:
        return "TIMEOUT"
    if name == "SSLError":
        return "UNREACHABLE_SSL"
    if name == "TooManyRedirects":
        return "REDIRECT_LOOP"
    if name in ("InvalidURL", "InvalidSchema", "MissingSchema"):
        return "INVALID"
    if name == "ConnectionError":
        return "UNREACHABLE"
    return "UNREACHABLE"


def suggest(url, status):
    """Human-actionable replacement hint for dead links."""
    if status != "DEAD":
        return ""
    u = str(url)
    if u.startswith("https://github.com/") or u.startswith("http://github.com/"):
        from urllib.parse import urlparse
        parts = [p for p in urlparse(u).path.split("/") if p]
        if len(parts) >= 2:  # /owner/repo[/...]
            return ("verify existence via https://api.github.com/repos/"
                    "%s/%s" % (parts[0], parts[1].split("#")[0].split("?")[0]))
    if "doi.org/" in u:
        doi = u.split("doi.org/", 1)[1]
        return "check metadata at https://api.crossref.org/works/" + doi
    if "arxiv.org/abs/" in u:
        arxiv_id = u.rsplit("/", 1)[-1]
        return "check https://export.arxiv.org/api/query?id_list=" + arxiv_id
    return "search the exact title; prefer DOI/arXiv/canonical-root replacement"


def check_url(url, timeout=10):
    started = time.monotonic()
    headers = {"User-Agent": UA, "Accept": "*/*"}
    try:
        r = requests.head(url, headers=headers, timeout=timeout,
                          allow_redirects=True)
        if r.status_code in (405, 501):  # HEAD unsupported -> partial GET
            r = requests.get(url, headers=headers, timeout=timeout,
                             allow_redirects=True, stream=True)
            try:
                r.close()
            except Exception:
                pass
        code = r.status_code
        return {
            "url": url, "status": classify_status(code), "http": code,
            "final_url": r.url, "ms": int((time.monotonic() - started) * 1000),
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001 - classified, never propagated
        return {
            "url": url, "status": classify_exception(exc), "http": 0,
            "final_url": url, "ms": int((time.monotonic() - started) * 1000),
            "error": ("%s: %s" % (type(exc).__name__, str(exc)[:160])),
        }


def collect_targets(source_substr=None):
    """Unique URLs of the unified corpus with first-seen provenance."""
    from build_phase2 import collect  # local import: needs phase caches
    targets = {}
    for r in collect():
        if source_substr and source_substr.lower() not in r["src"].lower():
            continue
        t = targets.setdefault(r["url"], {
            "url": r["url"], "src": r["src"], "title": r["title"],
            "cats": set(), "queries": set(),
        })
        t["cats"].add(r["cat"])
        t["queries"].add(r["query"])
    for t in targets.values():
        t["cats"] = sorted(t["cats"])
        t["queries"] = sorted(t["queries"])
    return targets


def read_urls_file(path):
    """Plain-text URL list (one per line; '#' comments/blank lines skipped).

    Duplicates are dropped, first-seen order preserved.
    """
    seen = set()
    urls = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        u = line.strip()
        if not u or u.startswith("#") or u in seen:
            continue
        seen.add(u)
        urls.append(u)
    return urls


def collect_file_targets(urls):
    """Targets dict in collect_targets() shape from an explicit URL list."""
    return {u: {"url": u, "src": "urls-file", "title": "",
                "cats": [], "queries": []} for u in urls}


def load_cache(cache_path=None):
    cache_path = Path(cache_path) if cache_path else CACHE
    done = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                done[row["url"]] = row
    return done


def write_report(cache, targets):
    OUT.mkdir(parents=True, exist_ok=True)
    by_status = Counter(r["status"] for r in cache.values())
    by_source = defaultdict(Counter)
    for url, r in cache.items():
        src = (targets.get(url) or {}).get("src", "?")
        by_source[src][r["status"]] += 1
    stats = {
        "unique_urls": len(cache),
        "by_status": dict(by_status.most_common()),
        "by_source": {s: dict(c.most_common()) for s, c in by_source.items()},
    }
    (OUT / "LINK_STATS.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Link Liveness Report (Phase 3)",
        "",
        "Generated by `link_checker.py` over the Phase-2 unified corpus "
        "(`build_phase2.collect()`). Cache: `output/phase3/link_cache.jsonl` "
        "(resumable).",
        "",
        "## Methodology & honest caveats",
        "",
        "- HEAD first (GET fallback on 405/501), redirects followed, "
        "timeout per request (see run log).",
        "- **DEAD** = HTTP 404/410 only. **GATED** (401/403) means "
        "paywall/login/bot-wall: existence unproven either way.",
        "- **UNREACHABLE/TIMEOUT** proves nothing about the URL when the "
        "checker runs behind restricted egress (this sandbox allows only "
        "github.com from bash; institutional/publisher hosts time out). "
        "Re-run `python3 link_checker.py --recheck` on open internet for "
        "the authoritative verdict on those rows.",
        "",
        "## Summary by status",
        "",
        "| Status | URLs |", "|---|---:|",
    ]
    for st, cnt in by_status.most_common():
        lines.append("| %s | %d |" % (st, cnt))
    lines += ["", "## By source", "",
              "| Source | LIVE | DEAD | GATED | RATE_LIMITED | SERVER_ERROR | "
              "CLIENT_ERROR | UNREACHABLE* | TIMEOUT |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for src in sorted(by_source):
        c = by_source[src]
        lines.append("| %s | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            src, c.get("LIVE", 0), c.get("DEAD", 0), c.get("GATED", 0),
            c.get("RATE_LIMITED", 0), c.get("SERVER_ERROR", 0),
            c.get("CLIENT_ERROR", 0),
            c.get("UNREACHABLE", 0) + c.get("UNREACHABLE_SSL", 0),
            c.get("TIMEOUT", 0)))
    lines.append("")
    lines.append("\\* UNREACHABLE includes TLS/DNS/connect failures; see caveat.")
    lines.append("")

    dead = [r for r in cache.values() if r["status"] == "DEAD"]
    lines += ["## DEAD links (%d) -- replacement suggestions" % len(dead), ""]
    if not dead:
        lines.append("None found in this run.")
    for r in sorted(dead, key=lambda x: x["url"]):
        t = targets.get(r["url"]) or {}
        lines.append("- `%s` | HTTP %s | %s | cat=%s query=%r | fix: %s" % (
            r["url"], r["http"], t.get("title", "")[:80],
            ",".join(t.get("cats", [])), (t.get("queries") or [""])[0],
            suggest(r["url"], r["status"])))
    gated = [r for r in cache.values() if r["status"] == "GATED"]
    lines += ["", "## GATED links (%d) -- may exist behind login/paywall/bot-wall"
              % len(gated), ""]
    if not gated:
        lines.append("None found in this run.")
    for r in sorted(gated, key=lambda x: x["url"])[:200]:
        t = targets.get(r["url"]) or {}
        lines.append("- `%s` | HTTP %s | %s" % (
            r["url"], r["http"], t.get("title", "")[:80]))
    if len(gated) > 200:
        lines.append("- … and %d more (see link_cache.jsonl)" % (len(gated) - 200))
    lines.append("")
    (OUT / "LINK_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print("Report: %d URLs, statuses=%s" % (len(cache), dict(by_status.most_common())))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--limit", type=int, default=0,
                        help="check at most N unchecked URLs (0=all)")
    parser.add_argument("--source", default="",
                        help="only URLs whose corpus source contains this text")
    parser.add_argument("--recheck", action="store_true",
                        help="ignore cache and re-check everything")
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--urls-file", default="",
                        help="plain-text URL list instead of the Phase-2 corpus")
    parser.add_argument("--cache", default="",
                        help="JSONL results cache path (default: output/phase3/link_cache.jsonl)")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    cache_path = Path(args.cache) if args.cache else CACHE
    if args.urls_file:
        targets = collect_file_targets(read_urls_file(args.urls_file))
    else:
        targets = collect_targets(args.source or None)
    cache = {} if args.recheck else load_cache(cache_path)
    todo = [u for u in targets if u not in cache]
    if args.limit:
        todo = todo[:args.limit]
    print("Targets=%d cached=%d todo=%d workers=%d timeout=%.0fs"
          % (len(targets), len(cache), len(todo), args.workers, args.timeout))

    if not args.report_only and todo:
        done_n = 0
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with cache_path.open("a", encoding="utf-8") as fh:
            with ThreadPoolExecutor(max_workers=args.workers) as exe:
                futs = {exe.submit(check_url, u, args.timeout): u for u in todo}
                for fut in as_completed(futs):
                    row = fut.result()
                    row["status"] = row["status"]  # already classified
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fh.flush()
                    cache[row["url"]] = row
                    done_n += 1
                    if done_n % 100 == 0:
                        print("  checked %d/%d" % (done_n, len(todo)))
    if not args.urls_file or args.report_only:
        write_report(cache, targets)


if __name__ == "__main__":
    main()
