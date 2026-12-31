#!/usr/bin/env python3
"""Batch 69: owner-directed full-corpus import of all non-rejected URLs.

Imports every URL of the frozen pre-gate corpus (eb8612e, 176,813 unique
URLs) whose final Phase-5 disposition is NOT REJECT_FINAL and which is
not already in the canonical corpus:

  * HOLD_BORDERLINE_DOMAIN / HOLD_NO_EVIDENCE / HOLD_RELEVANT_NO_CATEGORY
    (149,296) — text-matched into the 50 taxonomy categories, or OTHER.
  * ACCEPT_RESCUED rows excluded at the liveness gate (1,462) — imported
    with their already-assigned candidate category/query.

Column filling is strictly from real records, in this priority order
(no value is ever invented):
  Title   best-evidence title, else old-corpus title.
  Authors old-corpus occurrence with a non-placeholder Authors cell
          (evidence records carry no authors); '-' only if every stored
          occurrence lacks one.
  Year    evidence year, else old-corpus year, else '-'.
  Cited   evidence cited-by count, else old-corpus Cited, else 0.
  Src     old-corpus Src (truncation-expanded via build_phase5.SRC_MAP),
          else evidence source, else '-'.
  Query   taxonomy query witness (matcher score >= 0.5), else candidate
          query (liveness-excluded rescues), else '-' (OTHER rows).
  Link    [LINK](url) verbatim.

Category: rescue_adjudicate.assign_category with the same witness
threshold (0.5) used for ACCEPT_RESCUED; no witness -> OTHER_Unclassified.

Per-row provenance (disposition, evidence level, column sources, matcher
score, liveness verdict where applicable) is written to
output/phase5/HELD_IMPORT_PROVENANCE.tsv.gz so the confirmed/held status
of every imported row remains permanently distinguishable.

Usage:
  python3 import_held_corpus.py            # dry-run report (default)
  python3 import_held_corpus.py --apply    # merge into output/categories/
"""
import argparse
import collections
import gzip
import json
import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_phase5 as b5          # noqa: E402
import promote_phase5 as pp        # noqa: E402
import rescue_adjudicate as ra     # noqa: E402
from config import CATEGORIES      # noqa: E402

BASE = pathlib.Path(__file__).resolve().parent
PHASE5 = BASE / "output" / "phase5"
OTHER = "OTHER_Unclassified"
PROVENANCE = PHASE5 / "HELD_IMPORT_PROVENANCE.tsv.gz"
REPORT = PHASE5 / "HELD_IMPORT_REPORT.json"
PH = b5.PLACEHOLDERS


# ------------------------------------------------------------------ inputs
def pick_old_row(occ, url):
    """Old 9-col occurrence for url; prefer one with real Authors."""
    rec = occ.get(url)
    if not rec:
        return None
    for cat in rec["old_categories"]:
        cells = rec["rows"][cat]
        if cells[1] not in PH:
            return cells
    return rec["rows"][rec["old_categories"][0]]


def norm_year(v):
    if v is None or str(v).strip() in PH:
        return None
    try:
        return str(int(float(str(v).strip())))
    except (TypeError, ValueError):
        return str(v).strip()


def norm_cited(v):
    if v is None or str(v).strip() in PH:
        return None
    try:
        return str(int(float(str(v).replace(",", "").strip())))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ filling
def fill_record(url, old_cells, ev, taxonomy):
    """Build canonical 7 cells for one held URL from real records only.

    Returns (cells7, sources, category, query, score_or_None).
    """
    ev = ev or {}
    level = ev.get("evidence_level") or ""
    old_title, old_authors, old_year = old_cells[0], old_cells[1], old_cells[2]
    old_cited, old_src = old_cells[5], old_cells[6]

    # Title: fetched evidence title wins over (possibly truncated) old title.
    ev_title = (ev.get("title") or "") if level in (
        "abstract", "fulltext", "metadata_only") else ""
    if ev_title.strip() and ev_title.strip() not in PH:
        title, title_src = ev_title, "evidence"
    else:
        title, title_src = old_title, "old"

    authors = old_authors if old_authors.strip() not in PH else "-"
    authors_src = "old" if authors != "-" else "-"

    year = norm_year(ev.get("year"))
    year_src = "evidence" if year else None
    if not year:
        year = norm_year(old_year)
        year_src = "old" if year else "-"
    if not year:
        year = "-"

    cited = norm_cited(ev.get("cited"))
    cited_src = "evidence" if cited else None
    if not cited:
        cited = norm_cited(old_cited)
        cited_src = "old" if cited else "default0"
    if not cited:
        cited = "0"

    if old_src.strip() not in PH:
        src = b5.SRC_MAP.get(old_src.strip(), old_src.strip())
        src_src = "old"
    elif (ev.get("source_used") or "").strip():
        src = ev["source_used"].strip()
        src_src = "evidence"
    else:
        src, src_src = "-", "-"

    # Category via the same taxonomy matcher/threshold as adjudication.
    text_title = ev_title or old_title
    text_abstract = ev.get("abstract") or ""
    got = ra.assign_category(text_title, text_abstract, taxonomy)
    if got and got[3] >= ra.WITNESS_SCORE_MIN:
        category, query, _matched, score = got
    else:
        category, query, score = OTHER, "-", (got[3] if got else None)

    cells = [b5.md_cell(title), b5.md_cell(authors), b5.md_cell(year),
             b5.md_cell(cited), b5.md_cell(src), b5.md_cell(query),
             f"[LINK]({url})"]
    sources = {"title": title_src, "authors": authors_src, "year": year_src,
               "cited": cited_src, "src": src_src}
    return cells, sources, category, query, score


def plan_import():
    """Compute the full import plan + statistics (no writes)."""
    adj = {r["url"]: r for r in b5.load_adjudication(
        PHASE5 / "adjudication.tsv.gz")}
    canon_urls = pp.canonical_url_set()
    verdicts = pp.load_verdicts()
    candidates = pp.load_candidate_rows()

    import_urls = sorted(
        u for u, r in adj.items()
        if r["disposition"] != "REJECT_FINAL" and u not in canon_urls)
    skipped = sum(1 for u, r in adj.items()
                  if r["disposition"] != "REJECT_FINAL" and u in canon_urls)

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="oldcorp69-"))
    occ = b5.load_old_occurrences(b5.extract_old(tmp))
    best = ra.load_best_evidence(PHASE5)
    taxonomy = ra.build_taxonomy_index(CATEGORIES)

    plan = {}          # url -> dict(category, cells, sources, score, disp, liveness)
    fill_stats = collections.Counter()
    for url in import_urls:
        disp = adj[url]["disposition"]
        if disp == "ACCEPT_RESCUED":
            # liveness-excluded rescue: reuse candidate category + conversion
            cat, cells10 = candidates[url]
            cells = pp.convert_row(cells10)
            cells = [b5.md_cell(c) if i < 6 else c
                     for i, c in enumerate(cells)]
            plan[url] = {"category": cat, "cells": cells, "score": None,
                         "evidence_level": "candidate",
                         "disp": disp, "liveness": verdicts.get(url, "-"),
                         "sources": {"title": "candidate", "authors": "candidate",
                                     "year": "candidate", "cited": "candidate",
                                     "src": "candidate", "query": "candidate"}}
            for i, name in enumerate(
                    ("title", "authors", "year", "cited", "src", "query")):
                if cells[i].strip() not in PH:
                    fill_stats[name] += 1
            continue
        old_cells = pick_old_row(occ, url)
        ev = best.get(url)
        cells, sources, category, _query, score = fill_record(
            url, old_cells, ev, taxonomy)
        plan[url] = {"category": category, "cells": cells, "score": score,
                     "evidence_level": (ev or {}).get("evidence_level") or "-",
                     "disp": disp, "liveness": "-", "sources": sources}
        for i, name in enumerate(
                ("title", "authors", "year", "cited", "src", "query")):
            if cells[i].strip() not in PH:
                fill_stats[name] += 1

    by_cat = collections.Counter(p["category"] for p in plan.values())
    by_disp = collections.Counter(p["disp"] for p in plan.values())
    report = {
        "batch": 69,
        "rule": "owner-directed full-corpus import: all non-REJECT_FINAL "
                "URLs not already canonical; matcher witness >=0.5 else OTHER",
        "import_n": len(plan),
        "skipped_already_canonical": skipped,
        "by_disposition": dict(by_disp),
        "other_n": by_cat.get(OTHER, 0),
        "by_category": dict(by_cat.most_common()),
        "column_fill": {k: {"filled": fill_stats[k],
                            "pct": round(fill_stats[k] / max(len(plan), 1), 4)}
                        for k in ("title", "authors", "year", "cited", "src",
                                  "query")},
    }
    return plan, report


# ------------------------------------------------------------------ merging
def merge_import(cat, new_lines, cats_dir=pp.CATS):
    """Merge canonical lines into <CAT>.md with a batch-69 annotation."""
    path = pathlib.Path(cats_dir) / f"{cat}.md"
    if path.exists():
        head, data = pp.split_existing_file(path)
    elif cat == OTHER:
        head = [f"# {cat}", "",
                "> Owner-directed full-corpus import area (batch 69): rows from "
                "the 176,813-URL pre-gate corpus with no taxonomy witness "
                "(matcher score < 0.5) and not proven irrelevant. "
                "Dispositions/provenance: "
                "output/phase5/HELD_IMPORT_PROVENANCE.tsv.gz | "
                "Items: **0** |",
                "", pp.CANON_HEADER, pp.CANON_SEP]
        data = []
    else:
        head = [f"# {cat}", "",
                "> Canonical category (batch 69 import) | Items: **0** |",
                "", pp.CANON_HEADER, pp.CANON_SEP]
        data = []
    merged = sorted(data + new_lines,
                    key=lambda l: (-pp.cited_of_line(l), l.lower()))
    total = len(merged)
    new_head = []
    for line in head:
        if line.startswith(">"):
            line = re.sub(r"Items: \*\*\d+\*\*", f"Items: **{total}**", line)
            if "Batch 69" not in line and "batch 69" not in line:
                line = (line.rstrip(".") +
                        " Batch 69 full-corpus import (owner-directed): "
                        f"+{len(new_lines)} rows; provenance: "
                        "output/phase5/HELD_IMPORT_PROVENANCE.tsv.gz.")
        new_head.append(line)
    path.write_text("\n".join(new_head + merged) + "\n", encoding="utf-8")
    return total


def apply_import(plan):
    by_cat_lines = collections.defaultdict(list)
    for url, p in plan.items():
        by_cat_lines[p["category"]].append(pp.md_line(p["cells"]))
    totals = {}
    for cat in sorted(by_cat_lines):
        totals[cat] = merge_import(cat, by_cat_lines[cat])
    with gzip.open(PROVENANCE, "wt", encoding="utf-8") as fh:
        fh.write("\t".join(["url", "disposition", "evidence_level",
                            "category", "query", "matcher_score", "liveness",
                            "title_src", "authors_src", "year_src",
                            "cited_src", "src_src"]) + "\n")
        for url in sorted(plan):
            p = plan[url]
            s = p["sources"]
            fh.write("\t".join([
                url, p["disp"], p.get("evidence_level", "-"), p["category"],
                p["cells"][5],
                f"{p['score']:.4f}" if p["score"] is not None else "-",
                p["liveness"], s["title"], s["authors"], s["year"],
                s["cited"], s["src"]]) + "\n")
    return totals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true",
                    help="merge the plan into output/categories/ (default: dry-run)")
    args = ap.parse_args()

    plan, report = plan_import()
    # attach evidence levels for provenance completeness
    print(json.dumps(report, ensure_ascii=False, indent=1)[:3000])
    if not args.apply:
        print("\nDRY-RUN: nothing written. Re-run with --apply to merge.")
        return
    totals = apply_import(plan)
    report["category_totals_after"] = totals
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print(f"\nAPPLIED: {report['import_n']} rows imported into "
          f"{len(totals)} category files (incl. OTHER={report['other_n']}).")
    print(f"Provenance: {PROVENANCE}\nReport: {REPORT}")


if __name__ == "__main__":
    main()
