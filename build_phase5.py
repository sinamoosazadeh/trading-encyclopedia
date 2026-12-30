#!/usr/bin/env python3
"""Phase-5 rescue step 7: build the candidate corpus (output/phase5/ only).

For every ACCEPT_RESCUED URL from blind adjudication
(output/phase5/adjudication.tsv.gz), emit a full-column record:

  Title | Authors | Year | Pages | Venue | Cited | Src | Access |
  Query | Link

Column policy (Phase-5 amendment 2):
  * Healthy stored values from the frozen pre-gate corpus (eb8612e) are
    trusted as-is and reused exactly; no re-fetching.
  * Only proven-corrupted cells are repaired from fetched evidence
    metadata, and every repair (old -> new) is recorded in
    provenance.tsv.gz:
      - Src values truncated to 4 chars (Cros/arXi/Euro/Open/Sema)
        expanded via SRC_MAP.
      - Title/Venue that are a strict prefix of the fetched value
        (truncation) replaced by the fetched value.
      - Placeholder Year/Cited ("-", "?", "") filled from fetched
        metadata when available.
  * Query and category come from adjudication (layer-2 witness).
  * Provenance: "rescued from pre-gate corpus eb8612e; evidence:
    <source> (<level>)" recorded per URL in provenance.tsv.gz.

Outputs (candidate area only; output/categories is never touched):
  output/phase5/candidate/<CATEGORY>.md
  output/phase5/candidate/provenance.tsv.gz
  output/phase5/candidate_diff_report.json

Deterministic. No network.
"""
import argparse
import collections
import gzip
import json
import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rescue_adjudicate as adj  # noqa: E402

BASE = pathlib.Path(__file__).resolve().parent
PHASE5 = BASE / "output" / "phase5"
BASE_COMMIT = "eb8612e"

URL_RE = re.compile(r"\((https?://[^)]+)\)")
SRC_MAP = {"Cros": "Crossref", "arXi": "arXiv", "Euro": "EuropePMC",
           "CORE": "CORE", "Open": "OpenAlex", "Sema": "SemanticScholar"}
PLACEHOLDERS = {"", "-", "?", "null", "None"}
COLUMNS = ["Title", "Authors", "Year", "Pages", "Venue", "Cited",
           "Src", "Access", "Query", "Link"]


# ------------------------------------------------------------------- inputs
def extract_old(catdir_dest):
    proc = subprocess.run(["git", "archive", BASE_COMMIT, "output/categories"],
                          capture_output=True, check=True)
    with subprocess.Popen(["tar", "-x", "-C", str(catdir_dest)],
                          stdin=subprocess.PIPE) as tar:
        tar.communicate(proc.stdout)
    return catdir_dest / "output" / "categories"


def load_old_occurrences(catdir):
    """url -> {old_categories: [...], rows: {cat: [9-col cells]}} (first per cat)."""
    by_url = {}
    for f in sorted(catdir.glob("*.md")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("|") or "LINK" not in line:
                continue
            p = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(p) != 9:
                continue
            m = URL_RE.search(p[-1])
            if not m:
                continue
            url = m.group(1)
            rec = by_url.setdefault(url, {"old_categories": [], "rows": {}})
            if f.stem not in rec["rows"]:
                rec["rows"][f.stem] = p
                rec["old_categories"].append(f.stem)
    return by_url


def load_adjudication(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            p = line.rstrip("\n").split("\t")
            if len(p) < 13:
                p += [""] * (13 - len(p))
            rows.append({"url": p[0], "disposition": p[1], "domain": p[2],
                         "category": p[3], "query": p[4], "witness": p[5],
                         "witness_score": p[6], "evidence_level": p[7],
                         "evidence_source": p[8]})
    return rows


def load_canonical_urls_and_queries(categories_dir):
    urls, queries = set(), set()
    for f in sorted(categories_dir.glob("*.md")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("|") or "LINK" not in line:
                continue
            m = URL_RE.search(line)
            if m:
                urls.add(m.group(1))
            p = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(p) >= 7:
                queries.add(p[5])
    return urls, queries


# ------------------------------------------------------------------ repairs
def _short(v, n=60):
    v = "" if v is None else str(v)
    return v if len(v) <= n else v[: n - 1] + "…"


def repair_record(cells, fetched):
    """cells: 9-col stored row. fetched: best evidence record (may be {}).

    Returns (repaired 8 cells without Link, repairs list of strings).
    Only proven-corruption repairs (see module docstring).
    """
    title, authors, year, pages, venue, cited, src, access = cells[:8]
    repairs = []

    if src in SRC_MAP and SRC_MAP[src] != src:
        repairs.append(f"src_expanded:{_short(src)}->{_short(SRC_MAP[src])}")
        src = SRC_MAP[src]

    ft = (fetched.get("title") or "").strip()
    if ft and title and title != ft and ft.startswith(title) and len(title) >= 10:
        repairs.append(f"title_untruncated:{_short(title)}->{_short(ft)}")
        title = ft

    fv = (fetched.get("venue") or "").strip()
    if fv and venue and venue != fv and fv.startswith(venue) and len(venue) >= 10:
        repairs.append(f"venue_untruncated:{_short(venue)}->{_short(fv)}")
        venue = fv

    if year in PLACEHOLDERS and fetched.get("year"):
        repairs.append(f"year_filled:{_short(year)}->{_short(fetched['year'])}")
        year = str(fetched["year"])

    fc = fetched.get("cited")
    if cited in PLACEHOLDERS and fc not in (None, ""):
        repairs.append(f"cited_filled:{_short(cited)}->{_short(fc)}")
        cited = str(fc)

    return [title, authors, year, pages, venue, cited, src, access], repairs


def pick_stored_row(occ, assigned_category):
    """Prefer the occurrence under the assigned category; else most-cited."""
    rows = occ["rows"]
    if assigned_category in rows:
        return rows[assigned_category]
    def cited_key(cells):
        try:
            return int(str(cells[5]).replace(",", ""))
        except (ValueError, IndexError):
            return -1
    return max(rows.values(), key=cited_key)


def md_cell(v):
    return str(v).replace("|", "-").replace("\r", " ").replace("\n", " ").strip()


def cited_sort_key(cells):
    try:
        return -int(str(cells[5]).replace(",", "") or 0)
    except ValueError:
        return 0


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase5-dir", default=str(PHASE5))
    ap.add_argument("--canonical-dir", default=str(BASE / "output" / "categories"))
    args = ap.parse_args()
    phase5_dir = pathlib.Path(args.phase5_dir)

    adjud = load_adjudication(phase5_dir / "adjudication.tsv.gz")
    accepted = [r for r in adjud if r["disposition"] == "ACCEPT_RESCUED"]
    best = adj.load_best_evidence(phase5_dir)

    with tempfile.TemporaryDirectory() as td:
        old = load_old_occurrences(extract_old(pathlib.Path(td)))

    canon_urls, canon_queries = load_canonical_urls_and_queries(
        pathlib.Path(args.canonical_dir))

    cand_dir = phase5_dir / "candidate"
    cand_dir.mkdir(parents=True, exist_ok=True)
    by_cat = collections.defaultdict(list)
    prov_rows = []
    repair_counter = collections.Counter()
    overlap = 0
    missing_old = 0
    for r in accepted:
        url = r["url"]
        occ = old.get(url)
        if occ is None:
            missing_old += 1
            continue
        cells = pick_stored_row(occ, r["category"])
        fetched = best.get(url, {})
        fixed, repairs = repair_record(cells, fetched)
        for rep in repairs:
            repair_counter[rep.split(":")[0]] += 1
        row = fixed + [r["query"], f"[LINK]({url})"]
        by_cat[r["category"]].append((row, url))
        if url in canon_urls:
            overlap += 1
        prov_rows.append([
            url, r["category"], r["query"], r["witness"],
            r["evidence_source"], r["evidence_level"],
            ";".join(sorted(occ["old_categories"])),
            ";".join(repairs) if repairs else "-",
            f"rescued from pre-gate corpus {BASE_COMMIT}; "
            f"evidence: {r['evidence_source']} ({r['evidence_level']})",
        ])

    for cat in sorted(by_cat):
        items = sorted(by_cat[cat], key=lambda t: (cited_sort_key(t[0]), t[0][0].lower()))
        path = cand_dir / f"{cat}.md"
        with path.open("w", encoding="utf-8") as fh:
            fh.write(f"# {cat} — Phase-5 rescued candidates\n\n")
            fh.write(f"> Rescued from pre-gate corpus `{BASE_COMMIT}` under blind "
                     f"adjudication (see PHASE5_RESCUE_STATUS_FA.md). "
                     f"Items: **{len(items)}**. Candidate area only — not yet "
                     f"promoted into the canonical corpus.\n\n")
            fh.write("| " + " | ".join(COLUMNS) + " |\n")
            fh.write("|" + "|".join(["-------"] + ["------"] * (len(COLUMNS) - 1)) + "|\n")
            for row, _url in items:
                fh.write("| " + " | ".join(md_cell(c) for c in row) + " |\n")

    prov_rows.sort(key=lambda r: r[0])
    with gzip.open(cand_dir / "provenance.tsv.gz", "wt",
                   encoding="utf-8", compresslevel=6) as fh:
        for r in prov_rows:
            fh.write("\t".join(str(x).replace("\t", " ").replace("\r", " ").replace("\n", " ") for x in r) + "\n")

    cand_queries = {r["query"] for r in accepted}
    report = {
        "base_commit": BASE_COMMIT,
        "accepted_total": len(accepted),
        "emitted_total": len(prov_rows),
        "missing_from_old_corpus": missing_old,
        "already_in_canonical_urls": overlap,
        "new_to_canonical_urls": len(prov_rows) - overlap,
        "categories": {c: len(by_cat[c]) for c in sorted(by_cat)},
        "repairs_by_type": dict(sorted(repair_counter.items())),
        "queries_in_candidate": len(cand_queries),
        "queries_new_vs_canonical": len(cand_queries - canon_queries),
        "newly_covered_queries": sorted(cand_queries - canon_queries),
    }
    (phase5_dir / "candidate_diff_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items()
                      if k != "newly_covered_queries"}, indent=2, ensure_ascii=False))
    print(f"newly covered queries: {len(report['newly_covered_queries'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
