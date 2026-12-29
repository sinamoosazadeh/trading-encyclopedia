#!/usr/bin/env python3
"""Phase-5 evidence ingestion audit (offline, deterministic).

Scans every evidence slice file for a queue in output/phase5/
(evidence_<QUEUE>_off*.jsonl plus retry files
 evidence_<QUEUE>_retry*_off*.jsonl; _partial/_run1 included), dedupes records by URL keeping the best evidence
level (abstract > metadata_only > fetch_failed), and computes
coverage against the screening queue order: how many of the
queue's URLs have any evidence, and the longest covered PREFIX
of the queue (the safe next offset to dispatch from).

Writes output/phase5/evidence_summary_<QUEUE>.json and prints
a compact report. No network, no verdicts on relevance.
"""
import argparse
import collections
import glob
import gzip
import json
import pathlib

RANK = {"abstract": 3, "metadata_only": 2, "fetch_failed": 1}


def load_queue(queue):
    urls = []
    with gzip.open("output/phase5/screening.tsv.gz", "rt",
                   encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] == queue:
                urls.append(parts[0])
    return urls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default="ACCEPT_CANDIDATE")
    args = ap.parse_args()

    queue_urls = load_queue(args.queue)
    files = sorted(glob.glob(
        f"output/phase5/evidence_{args.queue}_*.jsonl"))
    per_file = {}
    best = {}  # url -> (rank, level, source_used, file)
    total_rows = 0
    for fp in files:
        rows = [json.loads(l) for l in pathlib.Path(fp).read_text(
            encoding="utf-8").splitlines() if l.strip()]
        total_rows += len(rows)
        levels = collections.Counter(r.get("evidence_level")
                                     for r in rows)
        per_file[pathlib.Path(fp).name] = {
            "rows": len(rows), "levels": dict(levels)}
        for r in rows:
            u = r.get("url")
            rank = RANK.get(r.get("evidence_level"), 0)
            cur = best.get(u)
            if cur is None or rank > cur[0]:
                best[u] = (rank, r.get("evidence_level"),
                           r.get("source_used"), pathlib.Path(fp).name)

    queue_set = set(queue_urls)
    covered = {u: v for u, v in best.items() if u in queue_set}
    prefix = 0
    for u in queue_urls:
        if u in covered:
            prefix += 1
        else:
            break
    levels_union = collections.Counter(v[1] for v in covered.values())
    levels_prefix = collections.Counter(
        covered[u][1] for u in queue_urls[:prefix])
    summary = {
        "queue": args.queue,
        "queue_size": len(queue_urls),
        "files": per_file,
        "total_rows_all_files": total_rows,
        "unique_urls_with_evidence": len(covered),
        "covered_prefix": prefix,
        "next_offset": prefix,
        "levels_union": dict(levels_union),
        "levels_prefix": dict(levels_prefix),
        "sources_union": dict(collections.Counter(
            v[2] for v in covered.values())),
    }
    out = pathlib.Path(
        f"output/phase5/evidence_summary_{args.queue}.json")
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
