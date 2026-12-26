#!/usr/bin/env python3
"""Build the static encyclopedia browser UI -> docs/index.html.

Self-contained single file (inline CSS/JS, no external assets, works from
file:// and GitHub Pages). Data source: build_phase2.collect() (the same
provenance-carrying records behind output/phase2/categories/*.md).

Features: live text search (title/query/source/category), source filter,
minimum-cited filter, category jump navigation with counts, dark-mode
toggle (persisted), keyboard shortcuts (``/`` focus search, ``t`` theme),
per-row copy-link button, random-entry button, live visible-result count
with empty-section collapsing, distinctive source badges, fully keyboard
and screen-reader accessible semantics.
"""
import html
import json
from collections import Counter, OrderedDict
from pathlib import Path

from build_phase2 import collect
from config import CATEGORIES

OUT = Path("docs/index.html")
REPO_URL = "https://github.com/sinamoosazadeh/trading-encyclopedia"


def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)


CSS = """
:root{--bg:#f7f8fb;--panel:#fff;--ink:#14202e;--muted:#5b6b7d;--line:#dde4ee;
--accent:#0f6fde;--accent2:#0b4fa3;--chip:#eef3fb;--good:#137a4a;--warn:#9a6a00}
[data-theme="dark"]{--bg:#0d131c;--panel:#131c29;--ink:#e8eef6;--muted:#9db0c4;
--line:#24344a;--accent:#5ea8ff;--accent2:#9cc9ff;--chip:#1b2940;--good:#4cc38a;--warn:#e3b341}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,
Helvetica,Arial,sans-serif;background:var(--bg);color:var(--ink)}
a{color:var(--accent)}a:focus-visible,button:focus-visible,input:focus-visible,
select:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.skip{position:absolute;left:-9999px;top:0;background:var(--accent);color:#fff;
padding:.5rem 1rem;z-index:99}.skip:focus{left:0}
header.hero{background:linear-gradient(135deg,#0b2a52,#0f6fde 55%,#12a3b4);
color:#fff;padding:2.2rem 1rem 1.6rem}
.hero .wrap,.wrap{max-width:1180px;margin:0 auto;padding:0 1rem}
.hero h1{margin:.2rem 0 .4rem;font-size:clamp(1.5rem,4vw,2.4rem);letter-spacing:-.02em}
.hero p.sub{opacity:.92;max-width:46rem;margin:.2rem 0 1.1rem}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.7rem}
.stat{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);
border-radius:14px;padding:.8rem 1rem;backdrop-filter:blur(3px)}
.stat b{display:block;font-size:1.55rem;line-height:1.1}
.stat span{font-size:.82rem;opacity:.9;text-transform:uppercase;letter-spacing:.06em}
.toolbar{position:sticky;top:0;z-index:50;background:var(--panel);
border-bottom:1px solid var(--line);box-shadow:0 2px 10px rgba(16,42,82,.06)}
.toolbar .wrap{display:flex;flex-wrap:wrap;gap:.55rem;align-items:center;padding:.65rem 1rem}
.toolbar input[type=search]{flex:1 1 260px;padding:.55rem .8rem;border-radius:10px;
border:1px solid var(--line);background:var(--bg);color:var(--ink);font-size:1rem}
.toolbar select,.toolbar input[type=number]{padding:.5rem;border-radius:10px;
border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.btn{border:1px solid var(--line);background:var(--chip);color:var(--ink);
border-radius:10px;padding:.5rem .8rem;cursor:pointer;font-size:.92rem}
.btn:hover{border-color:var(--accent)}
.count{color:var(--muted);font-size:.9rem;margin-left:auto}
nav.cats{display:flex;flex-wrap:wrap;gap:.4rem;padding:.8rem 0 .2rem}
nav.cats a{text-decoration:none;background:var(--chip);color:var(--ink);
border:1px solid var(--line);border-radius:999px;padding:.22rem .7rem;font-size:.85rem}
nav.cats a:hover{border-color:var(--accent);color:var(--accent)}
section.cat{background:var(--panel);border:1px solid var(--line);border-radius:16px;
margin:1.1rem 0;padding:1rem 1.1rem 1.2rem}
section.cat h2{margin:.1rem 0 .2rem;font-size:1.25rem}
section.cat .meta{color:var(--muted);font-size:.88rem;margin-bottom:.6rem}
.bar{height:8px;background:var(--line);border-radius:99px;overflow:hidden;margin:.4rem 0 .8rem}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--accent),#12a3b4)}
table{width:100%;border-collapse:collapse;font-size:.94rem}
th{text-align:left;color:var(--muted);font-size:.78rem;text-transform:uppercase;
letter-spacing:.05em;padding:.4rem .5rem;border-bottom:2px solid var(--line)}
td{padding:.45rem .5rem;border-bottom:1px solid var(--line);vertical-align:top}
tr:hover td{background:var(--chip)}
.badge{display:inline-block;border-radius:6px;padding:.05rem .45rem;font-size:.78rem;
font-weight:600;background:var(--chip);border:1px solid var(--line);white-space:nowrap}
.qchip{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.8rem;
background:var(--chip);border-radius:6px;padding:.1rem .4rem;color:var(--muted)}
.cited{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.open{font-weight:700;text-decoration:none}
.copy{border:none;background:none;cursor:pointer;font-size:.95rem;color:var(--muted);
padding:.1rem .25rem}.copy:hover{color:var(--accent)}
.hidden{display:none!important}
footer{color:var(--muted);font-size:.9rem;padding:2rem 1rem 3rem;text-align:center}
kbd{background:var(--chip);border:1px solid var(--line);border-bottom-width:2px;
border-radius:5px;padding:0 .35rem;font-family:inherit}
@media(max-width:640px){.qcell{display:none}td,th{padding:.4rem .3rem}}
"""


def main():
    records = collect()
    stats_path = Path("output/phase2/STATS.json")
    stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    by_cat = OrderedDict()
    for cat in CATEGORIES:  # taxonomy order A..H
        items = [r for r in records if r["cat"] == cat]
        if items:
            by_cat[cat] = sorted(items, key=lambda r: (-r["cited"], r["title"].lower()))
    sources = sorted({r["src"] for r in records})
    max_cited = max([r["cited"] for r in records], default=0)
    total_rows = len(records)
    covered = stats.get("queries_covered", "?")
    unique_urls = len({r["url"] for r in records})

    nav = "".join(
        '<a href="#%s">%s <b>%d</b></a>' % (esc(cat), esc(cat), len(items))
        for cat, items in by_cat.items())

    sections = []
    for cat, items in by_cat.items():
        rows = []
        for r in items:
            url = r["url"] if str(r["url"]).startswith("http") else "#"
            rows.append(
                '<tr data-src="%s" data-cited="%d" data-search="%s">'
                '<td><a class="open" href="%s" target="_blank" rel="noopener noreferrer">%s</a> '
                '<button class="copy" type="button" data-copy="%s" aria-label="Copy link: %s" title="Copy link">⧉</button></td>'
                '<td><span class="badge">%s</span></td>'
                '<td class="cited">%s</td>'
                '<td class="qcell"><span class="qchip">%s</span></td></tr>'
                % (esc(r["src"]), int(r["cited"] or 0),
                   esc((r["title"] + " " + r["query"] + " " + r["src"] + " " + cat).lower()),
                   esc(url), esc(r["title"]) or "—", esc(url), esc(r["title"])[:60],
                   esc(r["src"]), esc(r["cited"] if r["cited"] else "—"),
                   esc(r["query"])))
        pct = round(100 * len(items) / max(1, total_rows), 1)
        sections.append(
            '<section class="cat" id="%s" aria-labelledby="h-%s">'
            '<h2 id="h-%s">%s</h2><div class="meta">%d entries · %.1f%% of corpus</div>'
            '<div class="bar" role="img" aria-label="Share of corpus %.1f%%"><i style="width:%s%%"></i></div>'
            '<table><caption class="hidden">Links in %s</caption>'
            '<thead><tr><th scope="col">Title</th><th scope="col">Source</th>'
            '<th scope="col" style="text-align:right">Cited/★</th>'
            '<th scope="col" class="qcell">Taxonomy query (provenance)</th></tr></thead>'
            '<tbody>%s</tbody></table></section>'
            % (esc(cat), esc(cat), esc(cat), esc(cat), len(items), pct, pct,
               pct, esc(cat), "".join(rows)))

    src_options = "".join('<option value="%s">%s</option>' % (esc(s), esc(s))
                          for s in sources)

    page = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trading &amp; Financial Markets Encyclopedia</title>
<meta name="description" content="Browsable link encyclopedia of quantitative finance and trading: papers, specifications, standards, regulator publications and code repositories with per-query provenance.">
<style>%s</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="hero"><div class="wrap">
<p style="margin:0;opacity:.85;font-size:.9rem">Quantitative Finance · Market Microstructure · Trading Systems</p>
<h1>Trading &amp; Financial Markets Encyclopedia</h1>
<p class="sub">A provenance-carrying link corpus: scholarly papers, exchange specifications,
FIX standards, regulator &amp; central-bank publications, clearing methodology and
vendor documentation — every row shows the exact taxonomy query that produced it.</p>
<div class="stats" role="list">
<div class="stat" role="listitem"><b>%s</b><span>Link rows</span></div>
<div class="stat" role="listitem"><b>%s</b><span>Unique URLs</span></div>
<div class="stat" role="listitem"><b>%s / 50</b><span>Categories populated</span></div>
<div class="stat" role="listitem"><b>%s / 1661</b><span>Queries covered (exact)</span></div>
<div class="stat" role="listitem"><b>%s</b><span>Sources</span></div>
<div class="stat" role="listitem"><b>%s</b><span>Max cited / ★</span></div>
</div>
<nav class="cats" aria-label="Jump to category">%s</nav>
</div></header>
<div class="toolbar"><div class="wrap">
<label class="hidden" for="q">Search entries</label>
<input type="search" id="q" placeholder="Search title, query, source, category…  ( / )" autocomplete="off">
<label class="hidden" for="src">Filter by source</label>
<select id="src"><option value="">All sources</option>%s</select>
<label class="hidden" for="minc">Minimum citations or stars</label>
<input type="number" id="minc" min="0" value="0" style="width:6.5rem" title="Minimum cited/stars">
<button class="btn" id="rand" type="button">🎲 Random entry</button>
<button class="btn" id="theme" type="button" aria-label="Toggle dark mode">🌙 Theme</button>
<span class="count" id="count" role="status" aria-live="polite"></span>
</div></div>
<main id="main"><div class="wrap">
%s
</div></main>
<footer>
Generated by <code>build_site.py</code> from the Phase-2 unified corpus ·
<a href="%s">Repository</a> · <a href="%s">Phase reports (FA)</a> ·
Keyboard: <kbd>/</kbd> search · <kbd>t</kbd> theme · <kbd>r</kbd> random entry
</footer>
<script>
(function(){
"use strict";
var root=document.documentElement;
function setTheme(t){root.setAttribute("data-theme",t);
try{localStorage.setItem("te-theme",t);}catch(e){}}
try{var saved=localStorage.getItem("te-theme");
if(saved){setTheme(saved);}else if(window.matchMedia&&
window.matchMedia("(prefers-color-scheme: dark)").matches){setTheme("dark");}}catch(e){}
document.getElementById("theme").addEventListener("click",function(){
setTheme(root.getAttribute("data-theme")==="dark"?"light":"dark");});
var q=document.getElementById("q"),src=document.getElementById("src"),
minc=document.getElementById("minc"),count=document.getElementById("count");
var rows=Array.prototype.slice.call(document.querySelectorAll("tbody tr"));
function apply(){
var needle=q.value.trim().toLowerCase(),s=src.value,min=parseFloat(minc.value||"0")||0,vis=0;
rows.forEach(function(tr){
var ok=(!needle||tr.getAttribute("data-search").indexOf(needle)>-1)
&&(!s||tr.getAttribute("data-src")===s)
&&(parseInt(tr.getAttribute("data-cited"),10)>=min);
tr.classList.toggle("hidden",!ok);if(ok){vis++;}});
document.querySelectorAll("section.cat").forEach(function(sec){
var any=sec.querySelector("tbody tr:not(.hidden)");
sec.classList.toggle("hidden",!any);});
count.textContent=vis+" / "+rows.length+" entries shown";}
[q,src,minc].forEach(function(el){el.addEventListener("input",apply);
el.addEventListener("change",apply);});
function visibleRows(){return rows.filter(function(tr){return !tr.classList.contains("hidden");});}
function openRandom(){
var pool=visibleRows();if(!pool.length){return;}
var tr=pool[Math.floor(Math.random()*pool.length)];
var a=tr.querySelector("a.open");if(a){a.click();}}
document.getElementById("rand").addEventListener("click",openRandom);
document.addEventListener("keydown",function(e){
var tag=(e.target&&e.target.tagName)||"";
if(e.key==="/"&&tag!=="INPUT"&&tag!=="SELECT"&&tag!=="TEXTAREA"){e.preventDefault();q.focus();}
else if(e.key==="t"&&tag!=="INPUT"&&tag!=="TEXTAREA"){setTheme(root.getAttribute("data-theme")==="dark"?"light":"dark");}
else if(e.key==="r"&&tag!=="INPUT"&&tag!=="TEXTAREA"){openRandom();}});
document.addEventListener("click",function(e){
var b=e.target.closest?e.target.closest("[data-copy]"):null;if(!b){return;}
var url=b.getAttribute("data-copy");
function done(){var old=b.textContent;b.textContent="✓ copied";setTimeout(function(){b.textContent=old;},1200);}
if(navigator.clipboard&&navigator.clipboard.writeText){
navigator.clipboard.writeText(url).then(done,function(){});}
else{var ta=document.createElement("textarea");ta.value=url;document.body.appendChild(ta);
ta.select();try{document.execCommand("copy");}catch(err){}ta.remove();done();}});
apply();
})();
</script>
</body>
</html>
""" % (CSS, total_rows, unique_urls, len(by_cat), covered, len(sources),
       max_cited, nav, src_options, "\n".join(sections),
       REPO_URL, REPO_URL + "/blob/arena/efdcf490-trading-encyclopedia/PHASE2_FA.md")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print("Wrote %s (%d bytes, %d rows, %d categories)"
          % (OUT, OUT.stat().st_size, total_rows, len(by_cat)))


if __name__ == "__main__":
    main()
