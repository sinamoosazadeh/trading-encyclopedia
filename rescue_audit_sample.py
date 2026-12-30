#!/usr/bin/env python3
"""Phase-5 rescue step 6 (prep): blind audit sampling.

Draws a seeded, stratified random sample from the adjudication output
(output/phase5/adjudication.tsv.gz) and writes two files:

  output/phase5/audit_blind_<tag>.jsonl
      What the blind auditor sees: sample_id + fetched title/abstract/
      venue/source ONLY. No URL disposition, no category, no queue,
      no old category. Sample ids are neutral (S0001...) and shuffled
      across strata so stratum membership is not leaked by id or order.

  output/phase5/audit_key_<tag>.jsonl
      sample_id -> url, disposition, category, query, screening queue.
      Used only AFTER blind judgments are recorded, to score errors.

Pre-registered audit plan (fixed before the final sample is drawn;
see PHASE5_RESCUE_STATUS_FA.md):
  strata sizes: ACCEPT_RESCUED 250, REJECT_FINAL 250,
  HOLD_BORDERLINE_DOMAIN 250, HOLD_NO_EVIDENCE 100,
  HOLD_RELEVANT_NO_CATEGORY up to 100 (all if fewer).
  thresholds: ACCEPT false-positive rate <= 2% (judged clearly
  irrelevant by blind auditor), REJECT false-negative rate <= 2%
  (judged clearly relevant). Breach => adjudicator must be fixed and
  a fresh sample drawn; thresholds are never moved after seeing data.

Deterministic given the adjudication file and seed. No network.
"""
import argparse
import gzip
import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rescue_adjudicate as adj  # noqa: E402

BASE = pathlib.Path(__file__).resolve().parent
PHASE5 = BASE / "output" / "phase5"

DEFAULT_SIZES = {
    "ACCEPT_RESCUED": 250,
    "REJECT_FINAL": 250,
    "HOLD_BORDERLINE_DOMAIN": 250,
    "HOLD_NO_EVIDENCE": 100,
    "HOLD_RELEVANT_NO_CATEGORY": 100,
}
DEFAULT_SEED = 20261227


def load_adjudication(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) < 13:
                p += [""] * (13 - len(p))
            rows.append({
                "url": p[0], "disposition": p[1], "domain": p[2],
                "category": p[3], "query": p[4], "witness": p[5],
                "evidence_level": p[7], "queue": p[11],
            })
    return rows


def draw_sample(rows, sizes, seed):
    """stratified seeded sample; returns shuffled [(row,)] list."""
    rng = random.Random(seed)
    picked = []
    by_disp = {}
    for r in rows:
        by_disp.setdefault(r["disposition"], []).append(r)
    for disp in sorted(by_disp):
        pool = sorted(by_disp[disp], key=lambda r: r["url"])
        n = min(sizes.get(disp, 0), len(pool))
        if n:
            picked.extend(rng.sample(pool, n))
    rng.shuffle(picked)
    return picked


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tag", default="final")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--phase5-dir", default=str(PHASE5))
    ap.add_argument("--size", action="append", default=[],
                    help="DISPOSITION=N overrides (repeatable)")
    args = ap.parse_args()
    phase5_dir = pathlib.Path(args.phase5_dir)

    sizes = dict(DEFAULT_SIZES)
    for s in args.size:
        k, v = s.split("=", 1)
        sizes[k] = int(v)

    rows = load_adjudication(phase5_dir / "adjudication.tsv.gz")
    best = adj.load_best_evidence(phase5_dir)
    picked = draw_sample(rows, sizes, args.seed)

    blind_path = phase5_dir / f"audit_blind_{args.tag}.jsonl"
    key_path = phase5_dir / f"audit_key_{args.tag}.jsonl"
    with blind_path.open("w", encoding="utf-8") as fb, \
            key_path.open("w", encoding="utf-8") as fk:
        for i, r in enumerate(picked, 1):
            sid = f"S{i:04d}"
            rec = best.get(r["url"], {})
            fb.write(json.dumps({
                "sample_id": sid,
                "title": rec.get("title") or "",
                "abstract": rec.get("abstract") or "",
                "venue": rec.get("venue") or "",
                "evidence_level": rec.get("evidence_level") or "none",
            }, ensure_ascii=False) + "\n")
            fk.write(json.dumps({
                "sample_id": sid, "url": r["url"],
                "disposition": r["disposition"], "domain": r["domain"],
                "category": r["category"], "query": r["query"],
                "queue": r["queue"],
            }, ensure_ascii=False) + "\n")

    counts = {}
    for r in picked:
        counts[r["disposition"]] = counts.get(r["disposition"], 0) + 1
    print(f"seed={args.seed} total={len(picked)}")
    for k in sorted(counts):
        print(f"  {k}: {counts[k]}")
    print(f"wrote {blind_path} and {key_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
