#!/usr/bin/env python3
"""Build docs/index.html — the interactive browser for the encyclopedia.

Data source: the CANONICAL corpus in output/categories/*.md (Phase-2
unified harvest + Phase-5 rescued rows). The previous build read
build_phase2.collect() and therefore showed only the Phase-2 subset
(1,611 rows). Now parses the canonical tables via audit_coverage.parse_rows
(header-driven; Link is the last column in both output formats).

Output is deterministic (rows emitted exactly as stored: Cited-desc,
i.e. keep citation-rank order for equal cited counts? — see below).
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
import audit_coverage as ac  # noqa: E402

CATS_DIR = HERE / "output" / "categories"
DOCS = HERE / "docs"

# Human-friendly category titles for the filter dropdown.
CAT_LABELS = {
    "A01_Optimization": "Optimization",
    "A02_Simulation": "Simulation",
    "A03_Prediction_Forecasting": "Prediction & Forecasting",
    "A04_Econometrics": "Econometrics",
    "A05_MachineLearning": "Machine Learning",
    "A06_Accounting": "Accounting",
    "B01_Derivatives": "Derivatives",
    "B02_FixedIncome": "Fixed Income",
    "B03_CorporateFinance": "Corporate Finance",
    "B04_InvestmentManagement": "Investment Management",
    "B05_PensionActuarial": "Pension & Actuarial",
    "B06_PrivateMarkets": "Private Markets",
    "B07_RealEstate": "Real Estate",
    "B08_Commodities": "Commodities",
    "B09_CryptoWeb3": "Crypto & Web3",
    "B10_ESG": "ESG / Sustainable Finance",
    "C01_Market_Microstructure_LOB": "Market Microstructure & LOB",
    "C02_TradingPlatforms": "Trading Platforms",
    "C03_HighFrequency": "High-Frequency Trading",
    "C04_ExecutionAlgorithms": "Execution Algorithms",
    "C05_ChartsPatterns": "Charts & Patterns",
    "C06_TechnicalIndicators": "Technical Indicators",
    "C07_QuantStrategies": "Quant Strategies",
    "C08_AlgorithmicTrading": "Algorithmic Trading",
    "C09_SystematicTrading": "Systematic Trading",
    "C10_Backtesting": "Backtesting",
    "C11_RiskManagement": "Risk Management",
    "C12_Portfolio": "Portfolio",
    "D01_Macroeconomics": "Macroeconomics",
    "D02_MonetaryPolicy": "Monetary Policy",
    "D03_FiscalPolicy": "Fiscal Policy",
    "D04_Trade": "Trade",
    "D05_Development": "Development",
    "D06_Labor": "Labor",
    "D07_Environment": "Environment",
    "D08_Inequality": "Inequality",
    "E01_Regulation": "Regulation",
    "E02_MarketIntegrity": "Market Integrity",
    "E03_FinancialLaw": "Financial Law",
    "E04_Governance": "Governance",
    "E05_Compliance": "Compliance",
    "F01_PureMath": "Pure Mathematics",
    "F02_Statistics": "Statistics",
    "F03_Econometrics_Stats": "Econometrics & Statistics",
    "F04_Computing": "Computing",
    "F05_NLP": "NLP",
    "F06_NetworkScience": "Network Science",
    "F07_ControlTheory": "Control Theory",
    "F08_Optimization_Stats": "Optimization (Stats)",
    "F09_Innovation": "Innovation",
}

HTML_SHELL = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trading &amp; Financial Markets Encyclopedia — Resource Index</title>
<style>
  :root {
    --bg:#ffffff; --fg:#1a1a2e; --muted:#666; --accent:#0b5fa5; --card:#f6f8fa;
    --border:#d0d7de; --input:#fff;
  }
  [data-theme="dark"] {
    --bg:#0d1117; --fg:#e6edf3; --muted:#8b949e; --accent:#58a6ff; --card:#161b22;
    --border:#30363d; --input:#0d1117;
  }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    background:var(--bg); color:var(--fg); line-height:1.55; }
  header.hero { padding:2.2rem 1rem 1.2rem; text-align:center; }
  header.hero h1 { margin:0 0 .4rem; font-size:1.9rem; }
  header.hero p { margin:.2rem 0; color:var(--muted); }
  header.hero .stats { font-weight:600; color:var(--accent); }
  .controls { position:sticky; top:0; z-index:10; background:var(--bg);
    border-bottom:1px solid var(--border); padding:.8rem 1rem;
    display:flex; flex-wrap:wrap; gap:.6rem; align-items:center; justify-content:center; }
  .controls input[type="search"], .controls select { padding:.45rem .6rem; border:1px solid var(--border);
    border-radius:6px; background:var(--input); color:var(--fg); font-size:.95rem; }
  .controls input[type="search"] { min-width:min(320px,80vw); }
  .controls label { display:flex; gap:.3rem; align-items:center; font-size:.9rem; color:var(--muted); }
  .controls input[type="number"] { width:6em; padding:.45rem .5rem; border:1px solid var(--border);
    border-radius:6px; background:var(--input); color:var(--fg); }
  button { cursor:pointer; padding:.45rem .7rem; border:1px solid var(--border); border-radius:6px;
    background:var(--card); color:var(--fg); font-size:.9rem; }
  button:hover { border-color:var(--accent); color:var(--accent); }
  button:focus-visible, input:focus-visible, select:focus-visible, a:focus-visible {
    outline:2px solid var(--accent); outline-offset:2px; }
  main { max-width:1100px; margin:0 auto; padding:1rem; }
  #count { color:var(--muted); margin:.4rem 0 1rem; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:8px;
    padding:.9rem 1.05rem; margin:.7rem 0; }
  .card h3 { margin:0 0 .3rem; font-size:1.02rem; }
  .card h3 a { color:var(--accent); text-decoration:none; }
  .card h3 a:hover { text-decoration:underline; }
  .meta { font-size:.85rem; color:var(--muted); display:flex; flex-wrap:wrap; gap:.45rem; }
  .meta .pill { border:1px solid var(--border); border-radius:999px; padding:.05rem .55rem; background:var(--bg); }
  .query { font-style:italic; }
  kbd { border:1px solid var(--border); border-bottom-width:2px; border-radius:4px; padding:0 .3rem;
    font-size:.8em; background:var(--card); }
  footer { border-top:1px solid var(--border); margin-top:2rem; padding:1.2rem 1rem 2.2rem;
    color:var(--muted); font-size:.88rem; }
  footer a { color:var(--accent); }
  .sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); white-space:nowrap; }
  @media (max-width:640px) { header.hero h1 { font-size:1.45rem; } }
</style>
</head>
<body>
<header class="hero">
  <h1>Trading &amp; Financial Markets Encyclopedia</h1>
  <p>Resource Index — provenance-carrying links to papers, code and institutional sources
     across 50 categories / 1,661 taxonomy queries.</p>
  <p class="stats" id="hero-stats">Loading…</p>
</header>

<div class="controls" role="search" aria-label="Resource filters">
  <label class="sr-only" for="q">Search title, authors or source</label>
  <input id="q" type="search" placeholder="Search title, authors, source…  ( / )" autocomplete="off">
  <label class="sr-only" for="cat">Category</label>
  <select id="cat" aria-label="Category filter"></select>
  <label for="mincited">Min. citations
    <input id="mincited" type="number" min="0" step="1" value="0">
  </label>
  <button id="random" type="button" title="Open a random visible resource">🎲 Random</button>
  <button id="theme" type="button" aria-label="Toggle dark mode">🌙</button>
</div>

<main>
  <p id="count" aria-live="polite"></p>
  <div id="results"></div>
  <noscript><p>This index needs JavaScript for filtering; the same data lives in
  <a href="../output/INDEX.md">output/INDEX.md</a> and <a href="../output/categories/">output/categories/</a>.</p></noscript>
</main>

<footer>
  <p><strong>Sources &amp; method.</strong> Every row carries Title, Authors, Year, Cited, Src and Query provenance.
  Corpus: Phase-2 unified harvest plus Phase-5 rescued rows (blind adjudication + liveness
  gate, promoted batch 65). Exact per-query coverage:
  <a href="../output/COVERAGE_AUDIT.md">output/COVERAGE_AUDIT.md</a> ·
  Index: <a href="../output/INDEX.md">output/INDEX.md</a> ·
  Statistics: <a href="../output/STATISTICS.md">output/STATISTICS.md</a> ·
  Promotion report: <a href="../output/PHASE5_PROMOTION_REPORT.json">output/PHASE5_PROMOTION_REPORT.json</a></p>
  <p>Keyboard: <kbd>/</kbd> focus search · <kbd>Esc</kbd> clear · <kbd>r</kbd> random resource.
  Dark mode and the last search are remembered locally. Random opens a link from the
  currently filtered set.</p>
</footer>

<script>
const DATA = __DATA_JSON__;
const CAT_LABELS = __CAT_LABELS_JSON__;
const byCat = document.getElementById('cat');
const q = document.getElementById('q');
const mincited = document.getElementById('mincited');
const countEl = document.getElementById('count');
const results = document.getElementById('results');
const hero = document.getElementById('hero-stats');

const cats = [...new Set(DATA.map(r => r[0]))].sort();
byCat.innerHTML = '<option value="">All categories</option>' +
  cats.map(c => `<option value="${c}">${CAT_LABELS[c] || c} (${DATA.filter(r=>r[0]===c).length})</option>`).join('');

const totalCited = DATA.reduce((s,r)=>s+(r[4]||0),0);
hero.textContent = `${DATA.length.toLocaleString()} resources · ${cats.length} categories · ` +
  `${new Set(DATA.map(r=>r[5]).filter(Boolean)).size} distinct queries · ${totalCited.toLocaleString()} total citations`;

// restore persisted state
try {
  const saved = JSON.parse(localStorage.getItem('te-state') || '{}');
  if (saved.q) q.value = saved.q;
  if (saved.cat) byCat.value = saved.cat;
  if (saved.mincited) mincited.value = saved.mincited;
  if (saved.theme) document.documentElement.dataset.theme = saved.theme;
} catch(e) {}

function save() {
  try { localStorage.setItem('te-state', JSON.stringify(
    {q:q.value, cat:byCat.value, mincited:mincited.value,
     theme:document.documentElement.dataset.theme || ''})); } catch(e) {}
}

function esc(s){ return String(s??'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

function filtered(){
  const needle = q.value.trim().toLowerCase();
  const cat = byCat.value;
  const min = parseInt(mincited.value||'0',10) || 0;
  return DATA.filter(r =>
    (!cat || r[0]===cat) &&
    (r[4]||0) >= min &&
    (!needle || (r[1]+' '+r[2]+' '+r[3]).toLowerCase().includes(needle)));
}

let visible = [];
function render(){
  visible = filtered();
  countEl.textContent = `Showing ${Math.min(visible.length,400).toLocaleString()} of ${DATA.length.toLocaleString()} resources` +
    (visible.length > 400 ? ' (first 400 rendered — refine search or filters)' : '');
  if (!visible.length) { results.innerHTML = '<p>No resources match the current filters.</p>'; return; }
  results.innerHTML = visible.slice(0,400).map((r,i) =>
    `<article class="card">
       <h3><a href="${esc(r[6])}" target="_blank" rel="noopener noreferrer">${esc(r[1])}</a></h3>
       <div class="meta">
         <span class="pill">${esc(CAT_LABELS[r[0]] || r[0])}</span>
         ${r[2] ? `<span>by ${esc(r[2])}</span>` : ''}
         ${r[7] ? `<span>${esc(r[7])}</span>` : ''}
         ${r[4] ? `<span>★ ${r[4].toLocaleString()} citations</span>` : ''}
         ${r[3] ? `<span class="pill">${esc(r[3])}</span>` : ''}
         ${r[5] ? `<span class="query">Query: ${esc(r[5])}</span>` : ''}
         <button type="button" data-copy="${esc(r[6])}" aria-label="Copy link">Copy link</button>
       </div>
     </article>`).join('');
  results.querySelectorAll('[data-copy]').forEach(b =>
    b.addEventListener('click', () => {
      const url = b.dataset.copy;
      if (navigator.clipboard) navigator.clipboard.writeText(url);
      const old = b.textContent; b.textContent = 'Copied ✓';
      setTimeout(()=>b.textContent=old, 1200);
    }));
}

function openRandom(){
  const list = filtered();
  if (!list.length) return;
  const r = list[Math.floor(Math.random()*list.length)];
  window.open(r[6], '_blank', 'noopener');
}

let debounce;
[q, byCat, mincited].forEach(el => el.addEventListener('input', () => {
  clearTimeout(debounce); debounce = setTimeout(()=>{ save(); render(); }, 120);
}));
document.getElementById('random').addEventListener('click', openRandom);
document.getElementById('theme').addEventListener('click', () => {
  const el = document.documentElement;
  el.dataset.theme = el.dataset.theme === 'dark' ? '' : 'dark';
  save();
});
document.addEventListener('keydown', e => {
  const tag = (e.target.tagName||'').toLowerCase();
  const typing = tag === 'input' || tag === 'select' || tag === 'textarea';
  if (e.key === '/' && !typing) { e.preventDefault(); q.focus(); }
  else if (e.key === 'Escape' && typing) { q.value=''; save(); render(); q.blur(); }
  else if ((e.key === 'r' || e.key === 'R') && !typing) { openRandom(); }
});
render();
</script>
</body>
</html>
"""


def load_rows():
    """Canonical rows as compact tuples:
    [cat, title, authors, src, cited_int, query, url, year]."""
    out = []
    for path in sorted(CATS_DIR.glob("*.md")):
        for row in ac.parse_rows(path):
            try:
                cited = int(str(row.get("Cited", "")).replace(",", "") or 0)
            except ValueError:
                cited = 0
            idx = row.get("_cat", path.stem)
            out.append([
                idx,
                row.get("Title", "").strip(),
                row.get("Authors", "").strip(),
                row.get("Src", "").strip(),
                cited,
                row.get("Query", "").strip(),
                row.get("_url", ""),
                row.get("Year", "").strip(),
            ])
    # Deterministic order: category, then citation rank (cited desc),
    # then title — matches the stored table order and is stable across runs.
    out.sort(key=lambda r: (r[0], -r[4], r[1].lower(), r[6]))
    return out


def main():
    rows = load_rows()
    data_json = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    # JSON inside <script>: neutralise "</" so a title can't close the tag.
    data_json = data_json.replace("</", "<\\/")
    html = (HTML_SHELL
            .replace("__DATA_JSON__", data_json)
            .replace("__CAT_LABELS_JSON__",
                     json.dumps(CAT_LABELS, ensure_ascii=False)))
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    cats = {r[0] for r in rows}
    print(f"Wrote docs/index.html: {len(rows)} resources, "
          f"{len(cats)} categories, {len(html)} bytes")


if __name__ == "__main__":
    main()
