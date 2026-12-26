#!/usr/bin/env python3
"""Phase-2 harvest: institutional & industry sources, per taxonomy query.

Offline-deterministic by default: walks all 1,661 queries in config.py,
matches each against institutional_registry (category-scoped scoring),
and writes output/phase2/institutional_cache.jsonl with full provenance
{cat, query, source, title, url, authors, year, doc_type, access_level,
note, match}. Re-running regenerates the same cache (idempotent).

With --live-sec it additionally tries the live SEC EDGAR full-text search
(via api_institutional) for queries with no registry hit; failures are
logged loudly and simply contribute no rows (expected inside sandboxes
whose egress blocks sec.gov).

Then run:  python3 build_phase2.py
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from config import CATEGORIES
import institutional_registry as registry

OUT = Path("output/phase2")
CACHE = OUT / "institutional_cache.jsonl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-sec", action="store_true",
                        help="also try live SEC EDGAR FTS for registry-miss queries")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    covered = set()
    for cat in sorted(CATEGORIES):
        for query in CATEGORIES[cat]:
            entries = registry.entries_for(query, category=cat)
            for e in entries:
                rows.append({
                    "cat": cat,
                    "query": query,
                    "source": e.get("source", "Institutional"),
                    "title": e.get("title", ""),
                    "url": e.get("url", ""),
                    "authors": e.get("authors", "-"),
                    "year": str(e.get("year") or ""),
                    "cited": 0,
                    "doc_type": e.get("doc_type", ""),
                    "access_level": e.get("access_level", "OPEN"),
                    "note": e.get("note", ""),
                    "match": "registry",
                })
                covered.add((cat, query))

    if args.live_sec:
        import api_institutional  # live layer (EDGAR/FRED), loud on failure
        misses = [(c, q) for c in sorted(CATEGORIES) for q in CATEGORIES[c]
                  if (c, q) not in covered]
        print(f"--live-sec: {len(misses)} registry-miss queries to try live")
        for cat, query in misses:
            for item in api_institutional._sec_edgar_items(query, 3):
                rows.append({
                    "cat": cat, "query": query, "source": "SEC EDGAR (live)",
                    "title": item["title"], "url": item["url"],
                    "authors": item.get("authors", "-"),
                    "year": item.get("year", ""), "cited": 0,
                    "doc_type": "regulatory_filing", "access_level": "OPEN",
                    "note": item.get("abstract", ""), "match": "live-sec-edgar",
                })
                covered.add((cat, query))

    # dedup (cat,url,query) defensively
    seen, unique = set(), []
    for r in rows:
        key = (r["cat"], r["url"], r["query"])
        if key in seen or not r["url"]:
            continue
        seen.add(key)
        unique.append(r)

    CACHE.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in unique),
        encoding="utf-8")
    by_src = Counter(r["source"] for r in unique)
    by_cat = Counter(r["cat"] for r in unique)
    print(f"Wrote {len(unique)} rows -> {CACHE}")
    print(f"Queries covered: {len(covered)}/1661 | categories touched: {len(by_cat)}")
    print("By source:", dict(by_src.most_common()))
    print("By category:", dict(sorted(by_cat.items())))


if __name__ == "__main__":
    main()
