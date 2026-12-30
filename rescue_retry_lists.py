#!/usr/bin/env python3
"""Build retry URL lists from first-pass evidence (offline).

For each screening queue, take the best record per URL across all
evidence files (abstract > metadata_only > fetch_failed) and emit
chunked urls-file lists for the retry harvest waves:

  output/phase5/retry_<QUEUE>_failed_off<N>.jsonl
      URLs whose best evidence is still fetch_failed
  output/phase5/retry_<QUEUE>_meta_off<N>.jsonl
      URLs whose best evidence is metadata_only (retry with
      --prefer-abstract to hunt for an abstract in other sources)

Each line: {"url": ..., "src": ..., "stored": {"title": ...}}
matching rescue_evidence.load_targets --urls-file format.
Chunks are 2000 URLs in screening-queue order. A manifest
(retry_manifest.json) records counts and file names.

Dispatch example (failed, ACCEPT first chunk):
  gh workflow run rescue-evidence.yml --ref master \
    -f queue=ACCEPT_CANDIDATE -f offset=0 -f limit=2000 \
    -f urls_file=output/phase5/retry_ACCEPT_CANDIDATE_failed_off0.jsonl \
    -f tag=_failed -f prefer_abstract=true
Output lands in evidence_<QUEUE>_retry<tag>_off<offset>.jsonl
on rescue-data; rescue_ingest.py merges by URL (best level).
"""
import argparse
import collections
import glob
import gzip
import json
import pathlib

QUEUES = ["ACCEPT_CANDIDATE", "HOLD_BORDERLINE", "REJECT_CANDIDATE"]
RANK = {"fulltext": 4, "abstract": 3, "metadata_only": 2, "fetch_failed": 1}


def chunked(items, n):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def load_screening(queue):
    rows = []
    with gzip.open("output/phase5/screening.tsv.gz", "rt",
                   encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] == queue:
                title = parts[4] if len(parts) > 4 else ""
                rows.append((parts[0], parts[3], title))
    return rows


def best_levels(queue):
    best = {}
    for fp in glob.glob(f"output/phase5/evidence_{queue}_*.jsonl"):
        for line in pathlib.Path(fp).read_text(
                encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            u = r.get("url")
            rank = RANK.get(r.get("evidence_level"), 0)
            if u not in best or rank > best[u][0]:
                best[u] = (rank, r.get("evidence_level"))
    return {u: lvl for u, (_, lvl) in best.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk", type=int, default=2000)
    ap.add_argument("--suffix", default="",
                    help="appended to the kind name (e.g. '2' yields "
                         "retry_<QUEUE>_meta2_off<N>.jsonl / tag _meta2) so a "
                         "later retry wave never overwrites the evidence "
                         "files of an earlier wave (same tag = same OUT path)")
    args = ap.parse_args()
    manifest = {"queues": {}}
    for q in QUEUES:
        screening = load_screening(q)
        best = best_levels(q)
        kinds = {}
        for kind0, level in [("failed", "fetch_failed"),
                             ("meta", "metadata_only")]:
            kind = kind0 + args.suffix
            items = [(u, s, t) for (u, s, t) in screening
                     if best.get(u) == level]
            files = []
            for i, chunk in enumerate(chunked(items, args.chunk)):
                off = i * args.chunk
                fp = pathlib.Path(
                    f"output/phase5/retry_{q}_{kind}_off{off}.jsonl")
                with fp.open("w", encoding="utf-8") as fh:
                    for u, s, t in chunk:
                        fh.write(json.dumps(
                            {"url": u, "src": s,
                             "stored": {"title": t}},
                            ensure_ascii=False) + "\n")
                files.append(fp.name)
            kinds[kind] = {"count": len(items), "files": files}
            print(f"{q} {kind}: {len(items)} urls -> {len(files)} files")
        manifest["queues"][q] = kinds
    out = pathlib.Path(f"output/phase5/retry_manifest{args.suffix}.json")
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
