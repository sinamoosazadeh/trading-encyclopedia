#!/usr/bin/env python3
"""Promote liveness-checked Phase-5 candidate rows into the canonical corpus.

Inputs (all produced by earlier Phase-5 batches):
  output/phase5/candidate/<CAT>.md     10-column candidate rows
  output/phase5/candidate/provenance.tsv.gz
  output/phase5/liveness_final_verdicts.jsonl

Rule (batch 65, per user decision "liveness first, then promote only
live ones", with the Phase-3 doctrine that GATED 401/403 = reachable
behind a paywall/bot-wall, not dead):
  promote  := final liveness status in {LIVE, GATED}
              AND url not already present anywhere in output/categories/
  exclude  := DEAD (proven 404/410) and persistent transient classes
              (RATE_LIMITED/SERVER_ERROR/TIMEOUT/CLIENT_ERROR/
              UNREACHABLE*/REDIRECT_LOOP after one recheck wave).
Excluded rows stay in output/phase5/candidate/ with their verdicts;
nothing is deleted.

Canonical files use the established 7-column schema
(Title | Authors | Year | Cited | Src | Query | Link), so candidate
rows are converted (Pages/Venue/Access dropped here; they remain in
the candidate tables and provenance.tsv.gz). Files are re-sorted by
Cited desc (canonical convention), Items counts in the header note are
updated, and output/INDEX.md + output/STATISTICS.md are regenerated
in promote_release.py's format with Phase-5 totals.

Usage:
  python3 promote_phase5.py --dry-run   # print plan, write nothing
  python3 promote_phase5.py             # apply + write report JSON

Idempotent: a second run finds the promoted URLs already canonical
and adds nothing.
"""
import argparse
import collections
import gzip
import json
import re
from pathlib import Path

CAND = Path("output/phase5/candidate")
VERDICTS = Path("output/phase5/liveness_final_verdicts.jsonl")
CATS = Path("output/categories")
OUT = Path("output")
REPORT = OUT / "PHASE5_PROMOTION_REPORT.json"
PROMOTE_STATUSES = {"LIVE", "GATED"}
CANON_HEADER = "| Title | Authors | Year | Cited | Src | Query | Link |"
CANON_SEP = "|-------|---------|------|------:|-----|-------|------|"
URL_RE = re.compile(r"\((https?://[^)]+)\)")


def cited_value(cell):
    try:
        return int(str(cell).replace(",", "") or 0)
    except ValueError:
        return 0


def convert_row(cells10):
    """Candidate 10-col cells -> canonical 7-col cells."""
    assert len(cells10) == 10, cells10
    title, authors, year, _pages, _venue, cited, src, _access, query, link = cells10
    return [title, authors, year, cited, src, query, link]


def md_line(cells):
    return "| " + " | ".join(cells) + " |"


def parse_table_rows(path):
    """Data rows (cell lists) of a markdown table file, header excluded."""
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or "LINK" not in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append(cells)
    return rows


def row_url(cells):
    m = URL_RE.search(cells[-1])
    return m.group(1) if m else ""


def load_candidate_rows(cand_dir=CAND):
    """url -> (category, cells10) from candidate tables."""
    out = {}
    for path in sorted(Path(cand_dir).glob("*.md")):
        for cells in parse_table_rows(path):
            if len(cells) != 10:
                continue
            url = row_url(cells)
            if url:
                out[url] = (path.stem, cells)
    return out


def load_verdicts(path=VERDICTS):
    verdicts = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            verdicts[r["url"]] = r["status"]
    return verdicts


def canonical_url_set(cats_dir=CATS):
    urls = set()
    for path in sorted(Path(cats_dir).glob("*.md")):
        for cells in parse_table_rows(path):
            u = row_url(cells)
            if u:
                urls.add(u)
    return urls


def plan_promotion(candidates, verdicts, canonical_urls):
    """Return (promote, skip_already, excluded_counter).

    promote: url -> (category, cells10); skip_already: urls already
    canonical (and liveness-passing); excluded: Counter by status
    (plus 'NO_VERDICT' / 'NOT_IN_CANDIDATE' guards, expected empty).
    """
    promote, skip_already = {}, []
    excluded = collections.Counter()
    for url, (cat, cells) in candidates.items():
        status = verdicts.get(url, "NO_VERDICT")
        if status not in PROMOTE_STATUSES:
            excluded[status] += 1
        elif url in canonical_urls:
            skip_already.append(url)
        else:
            promote[url] = (cat, cells)
    return promote, skip_already, excluded


def split_existing_file(path):
    """(head_lines, data_lines) of a canonical category file."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    head, data = [], []
    in_table = False
    for line in lines:
        if line.startswith("|"):
            if not in_table:
                in_table = True
                head.append(line)  # header row
            elif re.fullmatch(r"[|:\-\s]+", line) and "-" in line:
                head.append(line)  # separator row
            else:
                data.append(line)
        elif not in_table:
            head.append(line)
    return head, data


def cited_of_line(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cited_value(cells[3]) if len(cells) > 3 else 0


def merge_category(cat, new_lines, cats_dir=CATS):
    """Merge new canonical-format lines into <CAT>.md; return new total."""
    path = Path(cats_dir) / f"{cat}.md"
    if path.exists():
        head, data = split_existing_file(path)
    else:
        head = [f"# {cat}", "",
                "> Phase-5 rescued candidates (batch 65, liveness-checked "
                "LIVE/GATED) | Items: **0** | Generated by "
                "`promote_phase5.py` (see PHASE5_RESCUE_STATUS_FA.md).",
                "", CANON_HEADER, CANON_SEP]
        data = []
    merged = data + new_lines
    merged.sort(key=lambda l: (-cited_of_line(l), l.lower()))
    total = len(merged)
    new_head = []
    for line in head:
        if line.startswith(">"):
            line = re.sub(r"Items: \*\*\d+\*\*", f"Items: **{total}**", line)
            if "batch 65" not in line:
                line = line.rstrip(".") + " Phase-5 promotion (batch 65): " \
                       f"+{len(new_lines)} rescued rows (liveness LIVE/GATED)."
        new_head.append(line)
    path.write_text("\n".join(new_head + merged) + "\n", encoding="utf-8")
    return total


def canonical_stats(cats_dir=CATS):
    """(total_rows, unique_urls, by_category, by_source, distinct_queries,
    covered_query_pairs). Covered pairs use audit_coverage.py's EXACT
    definition: taxonomy (category, query) pairs with >=1 canonical row."""
    by_cat, by_src, queries, pairs = {}, collections.Counter(), set(), set()
    urls = set()
    total = 0
    for path in sorted(Path(cats_dir).glob("*.md")):
        rows = parse_table_rows(path)
        by_cat[path.stem] = len(rows)
        total += len(rows)
        for cells in rows:
            if len(cells) >= 7:
                by_src[cells[4]] += 1
                queries.add(cells[5])
                if cells[5] not in ("", "-"):
                    pairs.add((path.stem, cells[5]))
            u = row_url(cells)
            if u:
                urls.add(u)
    from config import CATEGORIES
    taxonomy_pairs = {(c, q) for c, qs in CATEGORIES.items() for q in qs}
    covered = len(pairs & taxonomy_pairs)
    return total, urls, by_cat, by_src, queries, covered


def write_index_stats(total, by_cat, by_src, queries_covered):
    from config import CATEGORIES
    cats_with = sum(1 for c in CATEGORIES if by_cat.get(c))
    lines = [
        "# Trading & Financial Markets Encyclopedia", "",
        "> Canonical corpus: Phase-2 unified harvest (provenance-carrying, "
        "exact per-query coverage) + Phase-5 rescued candidates "
        "(blind-adjudicated, liveness-checked LIVE/GATED, promoted in "
        "batch 65; see PHASE5_RESCUE_STATUS_FA.md and "
        "output/PHASE5_PROMOTION_REPORT.json). "
        "The pre-gate 2026-10-15 corpus (236,619 rows) remains in git "
        "history at base commit `eb8612e` — see `AUDIT_FA.md`. "
        "Batch 69 added all remaining non-rejected pre-gate URLs "
        "(owner-directed full-corpus import, per-row provenance in "
        "output/phase5/HELD_IMPORT_PROVENANCE.tsv.gz); the "
        "blind-confirmed relevant subset remains the 22,834 "
        "batch-65 promotions.", "",
        f"- Total assigned rows: **{total}**",
        f"- Categories with items: **{cats_with} / 50**" + (
            f" (+ OTHER_Unclassified: **{by_cat['OTHER_Unclassified']}** "
            f"no-witness imports)"
            if by_cat.get("OTHER_Unclassified") else ""),
        f"- Queries covered (exact): **{queries_covered} / 1661**", "",
        "## Categories", "", "| Category | Rows | Table |", "|---|---:|---|",
    ]
    for cat in CATEGORIES:
        n = by_cat.get(cat, 0)
        if n:
            lines.append(f"| {cat} | {n} | [open](categories/{cat}.md) |")
        else:
            lines.append(f"| {cat} | 0 | — (see COVERAGE_AUDIT.md) |")
    if by_cat.get("OTHER_Unclassified"):
        lines.append(
            f"| OTHER_Unclassified (no taxonomy witness) | "
            f"{by_cat['OTHER_Unclassified']} | "
            f"[open](categories/OTHER_Unclassified.md) |")
    lines.append("")
    (OUT / "INDEX.md").write_text("\n".join(lines), encoding="utf-8")

    src_lines = ["| Source | Rows |", "|---|---:|"]
    for src, cnt in by_src.most_common():
        src_lines.append(f"| {src} | {cnt} |")
    stat_lines = [
        "# Statistics (canonical corpus: Phase-2 + Phase-5 promotion "
        "+ batch-69 full-corpus import)", "",
        f"- Generated by `promote_release.py` from output/categories/ "
        f"(canonical tables maintained by `promote_phase5.py`)",
        f"- Total rows (cat,url,query): **{total}**",
        f"- Unique URLs: see COVERAGE_AUDIT.md",
        f"- Queries covered: **{queries_covered} / 1661 "
        f"({queries_covered / 1661:.1%})**", "",
        "## By source", "", *src_lines, "",
        "## By category", "", "| Category | Rows |", "|---|---:|",
    ]
    for cat in CATEGORIES:
        stat_lines.append(f"| {cat} | {by_cat.get(cat, 0)} |")
    if by_cat.get("OTHER_Unclassified"):
        stat_lines.append(
            f"| OTHER_Unclassified (no taxonomy witness) | "
            f"{by_cat['OTHER_Unclassified']} |")
    stat_lines += [
        "",
        "## History",
        "",
        "The 2026-10-15 run (236,619 assignments / 176,813 unique URLs, "
        "generated by the legacy `merge_light.py`) is preserved in git "
        "history (base `eb8612e`) and analysed in `AUDIT_FA.md`. It is no "
        "longer the canonical table set because its relevance gate was "
        "pre-fix and its per-query coverage was unmeasurable.",
        "",
        "Phase 5 (batches 52-65) rescued blind-adjudicated, "
        "liveness-checked rows from that pre-gate corpus into "
        "output/categories/; see output/PHASE5_PROMOTION_REPORT.json.",
        "",
        "Batch 69 (2026-12-30, owner-directed) imported every remaining "
        "non-rejected pre-gate URL (150,756 rows: matcher-assigned into "
        "the 50 categories where a taxonomy witness >= 0.5 exists, else "
        "OTHER_Unclassified), with columns filled only from stored "
        "records. These rows carry their original HOLD dispositions in "
        "output/phase5/HELD_IMPORT_PROVENANCE.tsv.gz; the "
        "blind-confirmed relevant subset is unchanged (22,834 promoted "
        "rows). Coverage pairs below therefore count imported rows too; "
        "confirmed-only exact coverage remains 1,306 / 1,661.",
        "",
    ]
    (OUT / "STATISTICS.md").write_text("\n".join(stat_lines), encoding="utf-8")


def write_output_readme():
    readme = """# Trading & Financial Markets Encyclopedia — output guide

- **INDEX.md** — master index of all 50 categories with row counts.
- **STATISTICS.md** — counts by category and source for the canonical corpus.
- **categories/** — one provenance-carrying link table per populated category
  (columns: Title | Authors | Year | Cited | Src | Query | Link). The canonical
  corpus is the Phase-2 unified harvest plus Phase-5 rescued rows promoted in
  batch 65 (blind adjudication + liveness gate; see
  PHASE5_PROMOTION_REPORT.json).
- **COVERAGE_AUDIT.md** — exact per-query coverage (zero-hit list).
- **PHASE5_PROMOTION_REPORT.json** — Phase-5 promotion counts, exclusions
  by liveness verdict, and already-canonical skips.
- **phase1/** — Phase-1 harvest caches and tables (GitHub/Crossref/Wikipedia).
- **phase2/** — Phase-2 unified corpus (historical reproducibility source via
  `phase2_harvest.py` + `build_phase2.py`; canonical tables are maintained by
  `promote_phase5.py`, and INDEX/STATISTICS/this README are regenerated from
  `output/categories/` by `promote_release.py`).
- **phase3/** — Phase-3 link-liveness reports (LINK_REPORT.md / LINK_STATS.json).
- **phase5/** — Phase-5 rescue evidence, adjudication, blind-audit and
  liveness records.
- **CURATED_LINKS.md / expansion/** — hand-verified seed links and the
  early GitHub expansion set.

Start with INDEX.md. For the visual browser, open `../docs/index.html`.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="print plan only; write nothing")
    args = ap.parse_args()

    candidates = load_candidate_rows()
    verdicts = load_verdicts()
    canonical_urls = canonical_url_set()
    promote, skip_already, excluded = plan_promotion(candidates, verdicts,
                                                     canonical_urls)
    by_cat_new = collections.Counter(cat for cat, _ in promote.values())
    print(f"candidates={len(candidates)} verdicts={len(verdicts)} "
          f"canonical_urls_before={len(canonical_urls)}")
    print(f"promote={len(promote)} skip_already_canonical={len(skip_already)} "
          f"excluded={dict(excluded)}")
    print(f"categories receiving rows: {len(by_cat_new)}")

    if args.dry_run:
        print("DRY RUN - nothing written.")
        return

    new_files = []
    totals = {}
    for cat in sorted(by_cat_new):
        path = CATS / f"{cat}.md"
        if not path.exists():
            new_files.append(cat)
        lines = [md_line(convert_row(cells))
                 for url, (c, cells) in sorted(promote.items())
                 if c == cat]
        totals[cat] = merge_category(cat, lines)

    total, _urls, by_cat, by_src, queries, covered = canonical_stats()
    write_index_stats(total, by_cat, by_src, covered)
    write_output_readme()
    report = {
        "batch": 65,
        "rule": "promote final liveness LIVE/GATED, minus already-canonical",
        "candidates_n": len(candidates),
        "canonical_urls_before": len(canonical_urls),
        "promoted_n": len(promote),
        "promoted_by_category": dict(sorted(by_cat_new.items())),
        "skipped_already_canonical": sorted(skip_already),
        "excluded_by_status": dict(excluded),
        "new_category_files": new_files,
        "canonical_total_rows_after": total,
        "canonical_categories_with_items": sum(1 for v in by_cat.values() if v),
        "queries_covered_distinct_after": len(queries),
        "queries_covered_exact_after": covered,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    print(f"canonical rows after: {total}; queries covered "
          f"(distinct={len(queries)}, exact pairs={covered}); report: {REPORT}")


if __name__ == "__main__":
    main()
