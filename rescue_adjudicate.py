#!/usr/bin/env python3
"""Phase-5 rescue step 5: blind adjudication of harvested evidence.

For every unique URL of the frozen pre-gate corpus (eb8612e), produce a
FINAL disposition from fetched evidence only. Two layers, per the Phase-5
standard (PHASE5_RESCUE_STATUS_FA.md):

  Layer 1 (blind domain relevance): the fetched title/abstract/venue are
  judged for financial/trading domain relevance WITHOUT the old category
  and WITHOUT the provisional screening queue. Borderline => HOLD.
  Rejection requires positive off-topic evidence in the fetched text.

  Layer 2 (category/query assignment): for domain-relevant items, the
  category is assigned from the taxonomy (config.CATEGORIES) by matching
  query content tokens against the fetched text, with a textual witness
  (the matched query and the matched tokens).

Dispositions:
  ACCEPT_RESCUED   evidence_level abstract/fulltext + domain relevant
                   + category witness.
  REJECT_FINAL     evidence_level abstract/fulltext + positive off-topic
                   evidence (never on title-only or missing evidence).
  HOLD_*           everything else (no/borderline evidence, relevant but
                   no category witness). Retention priority: unknown
                   is HOLD, never reject.

Calibration gate (`--calibrate`): the domain layer is run over the gold
calibration items (output/phase5/calibration.jsonl). The gate fails if
any gold NOT_RELEVANT is judged domain-relevant (false positive) or any
gold RELEVANT is judged domain-irrelevant (false rejection). Mass
adjudication must not run until the gate passes.

Deterministic, no network. Outputs:
  output/phase5/adjudication.tsv.gz
  output/phase5/adjudication_summary.json
"""
import argparse
import collections
import gzip
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from config import CATEGORIES  # noqa: E402

BASE = pathlib.Path(__file__).resolve().parent
PHASE5 = BASE / "output" / "phase5"

RANK = {"fulltext": 3, "abstract": 2, "metadata_only": 1, "fetch_failed": 0}

# ---------------------------------------------------------------- lexicons
# Layer-1 domain vocabulary, applied to fetched title+abstract+venue text.
# Stems matched as substrings; hits counted per distinct stem.
FIN_STEMS = [
    "financ", "trad", "stock", "equit", "shareholder", "dividend", "bond",
    "treasury", "yield curve", "interest rate", "exchange rate", "forex",
    "currency", "arbitrag", "derivative", "option pric", "futures",
    "forward contract", "swap", "credit risk", "credit default", "default risk",
    "bankrupt", "leverage", "margin call", "portfolio", "asset pric",
    "capital asset", "risk premium", "market efficiency", "efficient market",
    "bid-ask", "bid ask", "order book", "market making", "liquidity",
    "volatil", "hedg", "broker", "insider trad", "auction", "ipo ",
    "initial public offering", "market microstructure", "heston",
    "black-scholes", "garch", "var ", "value at risk", "sharpe",
    "sortino", "alpha ", "beta ", "factor model", "capm", "fama",
    "carhart", "momentum", "mean reversion", "technical analysis",
    "candlestick", "backtest", "paper trad", "algorithmic trad",
    "high-frequency trad", "high frequency trad", "quantitative trad",
    "central bank", "monetary policy", "fiscal policy", "sovereign debt",
    "quantitative easing", "quantitative tightening", "securit",
    "investor", "investment", "mutual fund", "hedge fund", "etf ",
    "exchange-traded", "cryptocurrency", "bitcoin", "blockchain",
    "options market", "stock market", "capital market", "money market",
    "fixed income", "corporate finance", "venture capital",
    "private equity", "buyback", "earnings announcement", "price discovery",
    "market index", "s&p 500", "nasdaq", "dow jones", "ftse", "nikkei",
    "limit order", "market order", "slippage", "transaction cost",
    "wash trad", "front-running", "front running", "pump and dump",
]
OFF_STEMS = [
    "protein", "alphafold", "colabfold", "openfold", "genom", "transcriptom",
    "proteom", "cancer", "carcinoma", "tumour", "tumor", "clinical trial",
    "patient", "nursing", "tuberculosis", "mycobacter", "vaccin",
    "antibiotic", "bacteri", "virus", "viral infect", "neuron",
    "schizophren", "psychiatr", "crispr", "rna sequenc", "dna sequenc",
    "zebrafish", "ecolog", "species distribut", "polar code", "quantum chem",
    "electron orbit", "orthogonalization", "drug delivery", "pharmacolog",
    "gdpr", "data protection law", "epidemiolog", "molecular docking",
    "enzyme", "antibody", "peptide", "genetic code", "phylogen",
    "astrophys", "particle collision", "superconduct", "semiconductor fab",
    "battery degradation", "fuel cell", "wind turbine", "solar panel effic",
    "climate model", "oceanograph", "seism", "volcan",
]
FIN_VENUE = re.compile(
    r"(journal of finance|review of financial|quantitative finance|"
    r"finance research|banking & finance|financial markets|"
    r"journal of derivatives|journal of fixed income|"
    r"mathematical finance|international journal of finance)", re.I)

STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "for", "and", "or", "to", "with",
    "using", "use", "used", "via", "from", "by", "at", "as", "is", "are",
    "system", "systems", "model", "models", "method", "methods", "approach",
    "based", "based on", "introduction", "analysis", "study", "research",
    "paper", "new", "towards", "toward", "under", "over",
}
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-]{1,30}")


def tokenize(text):
    return TOKEN_RE.findall((text or "").lower())


def content_tokens(text):
    toks = [t for t in tokenize(text) if len(t) >= 3 and t not in STOPWORDS]
    return toks


# ------------------------------------------------------------- layer 1
def domain_judge(title, abstract, venue):
    """Blind domain judgment from fetched text only.

    Returns (verdict, fin_hits, off_hits) where verdict is one of
    RELEVANT / IRRELEVANT / BORDERLINE.
    """
    text = " ".join([title or "", abstract or "", venue or ""]).lower()
    fin = {s for s in FIN_STEMS if s in text}
    off = {s for s in OFF_STEMS if s in text}
    if FIN_VENUE.search(venue or ""):
        fin.add("__fin_venue__")
    fin_hits, off_hits = len(fin), len(off)
    if fin_hits >= 3 and off_hits == 0:
        return "RELEVANT", fin_hits, off_hits
    if off_hits >= 3 and fin_hits == 0:
        return "IRRELEVANT", fin_hits, off_hits
    return "BORDERLINE", fin_hits, off_hits


# ------------------------------------------------------------- layer 2
def build_taxonomy_index(categories):
    """(entries, token -> entry ids) for fast candidate lookup.

    entries: list of (category, query, frozenset(content tokens)).
    The inverted index restricts scoring to queries sharing a token
    with the text; results are identical to scanning every query.
    """
    entries = []
    token_to_ids = collections.defaultdict(list)
    for cat in sorted(categories):
        for q in categories[cat]:
            toks = frozenset(content_tokens(q))
            if len(toks) < 2:
                continue
            eid = len(entries)
            entries.append((cat, q, toks))
            for t in toks:
                token_to_ids[t].append(eid)
    return entries, token_to_ids


def assign_category(title, abstract, taxonomy):
    """Best (category, query, matched tokens, score) or None.

    Score = fraction of the query's content tokens present in the text.
    Deterministic tie-breaking: score desc, matched-count desc, then
    category and query ascending.
    """
    entries, token_to_ids = taxonomy
    text_tokens = set(content_tokens(" ".join([title or "", abstract or ""])))
    cand = set()
    for t in text_tokens:
        cand.update(token_to_ids.get(t, ()))
    best = None  # (sort_key, cat, query, matched, score)
    for eid in cand:
        cat, query, qtoks = entries[eid]
        matched = qtoks & text_tokens
        if len(matched) < 2:
            continue
        score = len(matched) / len(qtoks)
        key = (-score, -len(matched), cat, query)
        if best is None or key < best[0]:
            best = (key, cat, query, sorted(matched), score)
    if best is None:
        return None
    return best[1], best[2], best[3], best[4]


WITNESS_SCORE_MIN = 0.5


def adjudicate_record(rec):
    """Judge one best-evidence record. Blind: uses only fetched fields."""
    level = rec.get("evidence_level") or "fetch_failed"
    title = rec.get("title") or ""
    abstract = rec.get("abstract") or ""
    venue = rec.get("venue") or ""
    verdict, fin_hits, off_hits = domain_judge(title, abstract, venue)
    out = {
        "evidence_level": level,
        "evidence_source": rec.get("source_used") or "-",
        "domain": verdict,
        "fin_hits": fin_hits,
        "off_hits": off_hits,
        "category": "-",
        "query": "-",
        "witness": "-",
        "witness_score": 0.0,
    }
    if level not in ("abstract", "fulltext"):
        out["disposition"] = "HOLD_NO_EVIDENCE"
        out["reasons"] = f"level={level};domain={verdict}"
        return out
    if verdict == "IRRELEVANT":
        out["disposition"] = "REJECT_FINAL"
        out["reasons"] = f"positive_offtopic_evidence;off_hits={off_hits}"
        return out
    if verdict == "BORDERLINE":
        out["disposition"] = "HOLD_BORDERLINE_DOMAIN"
        out["reasons"] = f"fin_hits={fin_hits};off_hits={off_hits}"
        return out
    # RELEVANT: layer 2 (taxonomy) decides ACCEPT vs HOLD; provisional here.
    out["disposition"] = "HOLD_RELEVANT_NO_CATEGORY"
    out["reasons"] = "domain_relevant;awaiting_category_witness"
    return out


def adjudicate_with_taxonomy(rec, taxonomy):
    out = adjudicate_record(rec)
    if out["domain"] == "RELEVANT" and out["evidence_level"] in ("abstract", "fulltext"):
        got = assign_category(rec.get("title") or "", rec.get("abstract") or "", taxonomy)
        if got and got[3] >= WITNESS_SCORE_MIN:
            cat, query, matched, score = got
            out.update(category=cat, query=query,
                       witness=" ".join(matched),
                       witness_score=round(score, 4),
                       disposition="ACCEPT_RESCUED",
                       reasons=f"domain_relevant;witness_score={score:.2f}")
        else:
            out["disposition"] = "HOLD_RELEVANT_NO_CATEGORY"
            out["reasons"] = "domain_relevant;no_category_witness"
    return out


# ------------------------------------------------------------------ inputs
def load_best_evidence(phase5_dir):
    """url -> best evidence record across all evidence_*.jsonl files."""
    best = {}
    for path in sorted(phase5_dir.glob("evidence_*.jsonl")):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                url = rec.get("url")
                if not url:
                    continue
                rank = RANK.get(rec.get("evidence_level") or "", 0)
                key = (rank, len(rec.get("abstract") or ""))
                cur = best.get(url)
                if cur is None or key > cur[0]:
                    best[url] = (key, rec)
    return {u: r for u, (_k, r) in best.items()}


def load_screening(phase5_dir):
    """url -> dict(queue, reasons, source_mapped, title, venue)."""
    rows = {}
    with gzip.open(phase5_dir / "screening.tsv.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 6:
                parts += [""] * (6 - len(parts))
            url, queue, reasons, src, title, venue = parts[:6]
            rows[url] = {"queue": queue, "screen_reasons": reasons,
                         "source_mapped": src, "stored_title": title,
                         "stored_venue": venue}
    return rows


# -------------------------------------------------------------- calibration
def run_calibration(phase5_dir, taxonomy):
    gold_path = phase5_dir / "calibration.jsonl"
    gold = [json.loads(l) for l in gold_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    best = load_best_evidence(phase5_dir)
    fp = fn_reject = judged = 0
    cat_agree = cat_total = 0
    lines = []
    for g in gold:
        url = g["url"]
        rec = best.get(url)
        if rec and (rec.get("abstract") or rec.get("evidence_level") in ("abstract", "fulltext")):
            res = adjudicate_with_taxonomy(rec, taxonomy)
            via = "evidence"
        else:
            # fall back to stored title only (reported, never silent)
            res = adjudicate_record({
                "evidence_level": "abstract",
                "title": g.get("stored", {}).get("title", ""),
                "abstract": "",
                "venue": g.get("stored", {}).get("venue", ""),
                "source_used": "calibration_stored_title",
            })
            via = "stored_title"
        judged += 1
        bad = ""
        if g["label"] == "NOT_RELEVANT" and res["domain"] == "RELEVANT":
            fp += 1
            bad = "  <-- FALSE POSITIVE"
        if g["label"] == "RELEVANT" and res["domain"] == "IRRELEVANT":
            fn_reject += 1
            bad = "  <-- FALSE REJECTION"
        if g["label"] == "RELEVANT":
            cat_total += 1
            if res.get("category") in g.get("old_categories", []):
                cat_agree += 1
        lines.append(
            f"{g['label']:12s} domain={res['domain']:10s} disp={res['disposition']:28s} "
            f"fin={res['fin_hits']:2d} off={res['off_hits']:2d} via={via} "
            f"cat={res.get('category','-')} url={url}{bad}")
    print("\n".join(lines))
    print(f"\ncalibration: n={judged} false_positive={fp} false_rejection={fn_reject} "
          f"category_agreement={cat_agree}/{cat_total}")
    gate_ok = fp == 0 and fn_reject == 0
    print("GATE:", "PASS" if gate_ok else "FAIL")
    return gate_ok


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--calibrate", action="store_true",
                    help="run the calibration gate only")
    ap.add_argument("--phase5-dir", default=str(PHASE5))
    args = ap.parse_args()
    phase5_dir = pathlib.Path(args.phase5_dir)
    taxonomy = build_taxonomy_index(CATEGORIES)

    if args.calibrate:
        ok = run_calibration(phase5_dir, taxonomy)
        return 0 if ok else 1

    screening = load_screening(phase5_dir)
    best = load_best_evidence(phase5_dir)
    counts = collections.Counter()
    cross = collections.defaultdict(collections.Counter)
    by_cat = collections.Counter()
    rows = []
    for url in sorted(screening):
        rec = best.get(url)
        if rec is None:
            res = {"disposition": "HOLD_NO_EVIDENCE", "domain": "UNKNOWN",
                   "evidence_level": "none", "evidence_source": "-",
                   "fin_hits": 0, "off_hits": 0, "category": "-",
                   "query": "-", "witness": "-", "witness_score": 0.0,
                   "reasons": "no_evidence_record"}
        else:
            res = adjudicate_with_taxonomy(rec, taxonomy)
        counts[res["disposition"]] += 1
        cross[screening[url]["queue"]][res["disposition"]] += 1
        if res["disposition"] == "ACCEPT_RESCUED":
            by_cat[res["category"]] += 1
        rows.append([
            url, res["disposition"], res["domain"], res["category"],
            res["query"], res["witness"], str(res.get("witness_score", 0.0)),
            res["evidence_level"], res["evidence_source"],
            str(res["fin_hits"]), str(res["off_hits"]),
            screening[url]["queue"], res["reasons"],
        ])

    out_tsv = phase5_dir / "adjudication.tsv.gz"
    with gzip.open(out_tsv, "wt", encoding="utf-8", compresslevel=6) as fh:
        for r in rows:
            fh.write("\t".join(r) + "\n")

    summary = {
        "total_urls": len(screening),
        "with_evidence": len([u for u in screening if u in best]),
        "dispositions": dict(sorted(counts.items())),
        "cross_tab_queue_x_disposition": {q: dict(sorted(c.items()))
                                          for q, c in sorted(cross.items())},
        "accept_by_category": dict(sorted(by_cat.items())),
        "witness_score_min": WITNESS_SCORE_MIN,
    }
    (phase5_dir / "adjudication_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
