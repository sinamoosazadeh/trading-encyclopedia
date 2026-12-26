#!/usr/bin/env python3
"""Phase-5 rescue step 3: retention-biased first screening.

For every unique URL in the frozen pre-gate corpus (eb8612e), assign a
PROVISIONAL queue from stored fields only (title/venue/source):
  ACCEPT_CANDIDATE - strong finance signal; still needs real evidence
                     (abstract/full text) before canonical inclusion.
  HOLD_BORDERLINE  - weak/conflicting/no signal; RETAINED for deep
                     review per the retention-first rule. Default.
  REJECT_CANDIDATE - strong off-topic signal and no finance signal;
                     still provisional: final rejection requires
                     fetched evidence in the evidence step.
Nothing here is a final rescue decision and output/categories is
never touched. Rules are first evaluated on the calibration set
(output/phase5/calibration.jsonl); the run reports how many gold
RELEVANT items land in REJECT_CANDIDATE (must be 0 to proceed).

Outputs (deterministic):
  output/phase5/screening.tsv.gz  url, queue, reasons, source_mapped
  output/phase5/screening_summary.json
"""
import collections
import gzip
import json
import pathlib
import re
import subprocess
import tempfile

BASE_COMMIT = "eb8612e"
URL_RE = re.compile(r"\((https?://[^)]+)\)")
SRC_MAP = {"Cros": "Crossref", "arXi": "arXiv", "Euro": "EuropePMC",
           "CORE": "CORE", "Open": "OpenAlex", "Sema": "SemanticScholar"}

FIN_TITLE = re.compile(
    r"(financ\w*|trad\w*|stock|market|portfol\w*|equit\w*|bond|option|"
    r"derivativ\w*|arbitrag\w*|liquidit\w*|volatil\w*|credit|futures|"
    r"broker|insider|auction|bid-ask|order book|market making|hedg\w*|"
    r"bankrupt\w*|dividend|treasury|central bank|fiscal|monetary|"
    r"asset pric\w*|black-scholes|heston|cox-ingersoll|vasicek|garch|"
    r"sharpe|interest rate|exchange rate|forex|cryptocurrency|bitcoin|"
    r"quantitative tightening|quantitative easing|leverage|margin call|"
    r"contingent claims|yield curve|sovereign debt)", re.I)
FIN_VENUE = re.compile(
    r"(journal of finance|review of financial|quantitative finance|"
    r"finance research|banking & finance|econometrica|"
    r"mathematical finance|q-fin|financial markets|"
    r"journal of derivatives|journal of fixed income)", re.I)
OFF_TITLE = re.compile(
    r"(protein|alphafold|colabfold|openfold|genom\w*|transcriptom\w*|"
    r"proteom\w*|cancer|carcinoma|tumou?r|clinical|patient|nursing|"
    r"tuberculosis|mycobacterium|vaccin\w*|antibiotic|bacteri\w*|"
    r"virus|viral|neuron\w*|schizophren\w*|psychiatr\w*|polar codes?|"
    r"quantum chem\w*|electron orbit|orthogonalization|data protection|"
    r"gdpr|drug delivery|pharmacolog\w*|species|ecolog\w*|zebrafish|"
    r"crispr|rna |dna sequenc\w*)", re.I)
OFF_VENUE = re.compile(
    r"(applied energy|nursing|clinical|q-bio|cond-mat|physics)", re.I)


def classify(title: str, venue: str):
    fin = bool(FIN_TITLE.search(title) or FIN_VENUE.search(venue))
    off = bool(OFF_TITLE.search(title) or OFF_VENUE.search(venue))
    if fin and off:
        return "HOLD_BORDERLINE", "fin+off_conflict"
    if fin:
        return "ACCEPT_CANDIDATE", "finance_signal"
    if off:
        return "REJECT_CANDIDATE", "offtopic_signal"
    return "HOLD_BORDERLINE", "no_strong_signal"


def extract(dest: pathlib.Path) -> pathlib.Path:
    proc = subprocess.run(["git", "archive", BASE_COMMIT,
                           "output/categories"],
                          capture_output=True, check=True)
    with subprocess.Popen(["tar", "-x", "-C", str(dest)],
                          stdin=subprocess.PIPE) as tar:
        tar.communicate(proc.stdout)
    return dest / "output" / "categories"


def load_unique(catdir: pathlib.Path):
    by_url = {}
    for f in sorted(catdir.glob("*.md")):
        for line in f.read_text(encoding="utf-8",
                                errors="replace").splitlines():
            if not line.startswith("|") or "LINK" not in line:
                continue
            p = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(p) != 9:
                continue
            m = URL_RE.search(p[-1])
            if not m:
                continue
            url = m.group(1)
            rec = by_url.setdefault(url, {
                "url": url, "title": p[0], "venue": p[4],
                "src_raw": p[6], "old_categories": []})
            rec["old_categories"].append(f.stem)
    return by_url


def main() -> int:
    # --- calibration gate check first ---
    calib = [json.loads(l) for l in pathlib.Path(
        "output/phase5/calibration.jsonl").read_text(
        encoding="utf-8").splitlines() if l.strip()]
    bad = []
    cal_counts = collections.Counter()
    for r in calib:
        q, why = classify(r["stored"]["title"], r["stored"]["venue"])
        cal_counts[(r["label"], q)] += 1
        if r["label"] == "RELEVANT" and q == "REJECT_CANDIDATE":
            bad.append(r["url"])
        if r["label"] != "RELEVANT" and q == "ACCEPT_CANDIDATE":
            bad.append("FP:" + r["url"])
    print("calibration (label,queue):", dict(cal_counts))
    if bad:
        print("CALIBRATION GATE FAILED:", bad)
        return 2
    print("calibration gate OK: 0 gold RELEVANT in REJECT, "
          "0 non-relevant in ACCEPT")

    # --- bulk provisional screening ---
    with tempfile.TemporaryDirectory() as td:
        rows = load_unique(extract(pathlib.Path(td)))
    queues = collections.Counter()
    by_source = collections.defaultdict(collections.Counter)
    by_cat = collections.defaultdict(collections.Counter)
    lines = []
    for url in sorted(rows):
        r = rows[url]
        q, why = classify(r["title"], r["venue"])
        src = SRC_MAP.get(r["src_raw"], r["src_raw"])
        queues[q] += 1
        by_source[src][q] += 1
        for c in set(r["old_categories"]):
            by_cat[c][q] += 1
        clean = lambda s: s.replace("\t", " ").replace("\n", " ").replace("\r", " ")
        lines.append(f"{url}\t{q}\t{why}\t{src}\t{clean(r['title'])}\t{clean(r['venue'])}\n")
    out = pathlib.Path("output/phase5/screening.tsv.gz")
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(filename="", mode="wb", fileobj=out.open("wb"),
                       compresslevel=9, mtime=0) as gz:
        gz.write("".join(lines).encode("utf-8"))
    summary = {
        "base_commit": BASE_COMMIT,
        "unique_urls": len(rows),
        "queues": dict(queues),
        "calibration": {f"{k[0]}|{k[1]}": v
                        for k, v in sorted(cal_counts.items())},
        "by_source": {s: dict(c) for s, c in sorted(by_source.items())},
        "by_category_occurrences": {c: dict(v)
                                    for c, v in sorted(by_cat.items())},
        "note": ("Provisional queues from stored title/venue only. "
                 "ACCEPT_CANDIDATE still needs fetched evidence; "
                 "REJECT_CANDIDATE still needs fetched evidence to "
                 "reject; HOLD_BORDERLINE is retained by design."),
    }
    sp = pathlib.Path("output/phase5/screening_summary.json")
    sp.write_text(json.dumps(summary, ensure_ascii=False, indent=2,
                             sort_keys=True) + "\n", encoding="utf-8")
    print("queues:", dict(queues))
    print("by source:", {s: dict(c) for s, c in by_source.items()})
    print(f"wrote {out} and {sp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
