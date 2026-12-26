#!/usr/bin/env python3
"""Phase-5 rescue step 2: calibration set + baseline gate test.

Builds a 20-item calibration set from the frozen pre-gate corpus
(eb8612e) whose labels come from PRIOR evidence, not from titles:
- RELEVANT: the 3 blind-audit full-text-verified papers + 7 classics
  whose identity/relevance is established in the final corpus or by
  their stored venue/authors.
- IRRELEVANT: 5 blind-audit full-text-verified off-topic papers +
  3 protein-structure papers (known works).
- OFFDOMAIN: 2 blind-audit papers whose method/legal field is real
  but whose application domain is not financial trading
  (electricity market; GDPR data-protection law).

Then it scores a BASELINE title-only finance-word gate (the same
broad regex family used in the first audit) on the stored titles
alone and prints the confusion counts. This is calibration of a
baseline, NOT a rescue decision: no bulk disposition is produced.
Output: output/phase5/calibration.jsonl (+ summary to stdout).
"""
import collections
import json
import pathlib
import re
import subprocess
import tempfile

BASE_COMMIT = "eb8612e"
URL_RE = re.compile(r"\((https?://[^)]+)\)")
FIN = re.compile(
    r"\b(trad\w*|financ\w*|stock|market|portfol\w*|equit\w*|bond|"
    r"option|derivativ\w*|arbitrag\w*|hedg\w*|liquidit\w*|volatil\w*|"
    r"yield|credit|futures|broker|exchange|interest rate|monetary|"
    r"econometr\w*)", re.I)

TARGETS = [
    # (url fragment, label, basis, note)
    ("doi.org/10.2139/ssrn.2964248", "RELEVANT", "blind_fulltext_2026-12-26",
     "Fed UMP spillovers; abstract read in blind audit"),
    ("arxiv.org/pdf/1312.0876", "RELEVANT", "blind_fulltext_2026-12-26",
     "CIR process; text states Heston/financial-math use"),
    ("doi.org/10.12700/aph.10.03.2013.3.10.", "RELEVANT",
     "blind_fulltext_2026-12-26", "Eurozone sovereign bond contagion"),
    ("doi.org/10.2307/1913210", "RELEVANT", "final_corpus_classic",
     "Kyle 1985 Continuous Auctions and Insider Trading"),
    ("tb03747.x", "RELEVANT", "final_corpus_classic",
     "Harvey 1991 World Price of Covariance Risk, J Finance"),
    ("core.ac.uk/download/6586847.pdf", "RELEVANT", "known_work",
     "Brunnermeier-Pedersen market/funding liquidity"),
    ("doi.org/10.1257/aer.104.5.418", "RELEVANT", "known_work",
     "Budish-Cramton-Shim frequent batch auctions, AER"),
    ("core.ac.uk/works/2989296", "RELEVANT", "final_corpus_classic",
     "Lee-Ready inferring trade direction"),
    ("doi.org/10.14453/aabfj.v10i4.6", "RELEVANT", "known_work",
     "Altman Z-score bankruptcy prediction case study"),
    ("arxiv.org/pdf/1111.4298", "RELEVANT", "known_work",
     "bid-ask pricing for contingent claims, q-fin.PR"),
    ("core.ac.uk/works/320257927", "IRRELEVANT", "blind_fulltext_2026-12-26",
     "active-network service deployment, FAIN project"),
    ("core.ac.uk/download/659383311.pdf", "IRRELEVANT",
     "blind_fulltext_2026-12-26", "international nursing congress proceedings"),
    ("doi.org/10.21552/edpl/2017/1/13", "OFFDOMAIN",
     "blind_fulltext_2026-12-26", "GDPR German data-protection law, not market regulation"),
    ("arxiv.org/pdf/1805.09306", "IRRELEVANT", "blind_fulltext_2026-12-26",
     "convolutional polar codes, information theory"),
    ("arxiv.org/pdf/1105.3571", "IRRELEVANT", "blind_fulltext_2026-12-26",
     "Lowdin orthogonalization, quantum chemistry"),
    ("doi.org/10.1016/j.apenergy.2023.120705", "OFFDOMAIN",
     "blind_fulltext_2026-12-26", "MARL for peer-to-peer electricity markets"),
    ("arxiv.org/pdf/1312.2390", "IRRELEVANT", "blind_fulltext_2026-12-26",
     "event-triggered anytime control, cyber-physical systems"),
    ("doi.org/10.1038/s41586-021-03819-2", "IRRELEVANT", "known_work",
     "AlphaFold protein structure, Nature 2021"),
    ("doi.org/10.1038/s41592-022-01488-1", "IRRELEVANT", "known_work",
     "ColabFold protein folding"),
    ("doi.org/10.1038/s41592-024-02272-z", "IRRELEVANT", "known_work",
     "OpenFold retraining AlphaFold2"),
]


def extract(dest: pathlib.Path) -> pathlib.Path:
    proc = subprocess.run(["git", "archive", BASE_COMMIT,
                           "output/categories"],
                          capture_output=True, check=True)
    with subprocess.Popen(["tar", "-x", "-C", str(dest)],
                          stdin=subprocess.PIPE) as tar:
        tar.communicate(proc.stdout)
    return dest / "output" / "categories"


def load_rows(catdir: pathlib.Path):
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
                "url": url, "old_categories": [],
                "stored": {"title": p[0], "authors": p[1], "year": p[2],
                           "pages": p[3], "venue": p[4], "cited": p[5],
                           "src_raw": p[6], "access": p[7]}})
            rec["old_categories"].append(f.stem)
    return by_url


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        rows = load_rows(extract(pathlib.Path(td)))
    out, missing = [], []
    for frag, label, basis, note in TARGETS:
        hit = next((u for u in rows if frag in u), None)
        if not hit:
            missing.append(frag)
            continue
        rec = rows[hit]
        title = rec["stored"]["title"]
        out.append({
            "url": hit, "label": label, "basis": basis, "note": note,
            "old_categories": sorted(set(rec["old_categories"])),
            "stored": rec["stored"],
            "baseline_title_gate": "RELEVANT" if FIN.search(title)
            else "NOT_RELEVANT",
            "baseline_matches_label":
                (label == "RELEVANT") == bool(FIN.search(title)),
        })
    if missing:
        print("MISSING fragments:", missing)
        return 1
    dest = pathlib.Path("output/phase5/calibration.jsonl")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                            for r in out), encoding="utf-8")
    conf = collections.Counter()
    for r in out:
        gold = r["label"] == "RELEVANT"
        pred = r["baseline_title_gate"] == "RELEVANT"
        conf[("TP" if gold and pred else "FN" if gold else
               "FP" if pred else "TN")] += 1
    print(f"calibration items: {len(out)}")
    print("counts by label:", dict(collections.Counter(
        r["label"] for r in out)))
    print("baseline title-only gate confusion:", dict(conf))
    print("baseline misses (gold RELEVANT, gate NOT_RELEVANT):")
    for r in out:
        if r["label"] == "RELEVANT" and not r["baseline_matches_label"]:
            print("  -", r["stored"]["title"][:80])
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
