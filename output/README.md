# Trading & Financial Markets Encyclopedia — output guide

- **INDEX.md** — master index of all 50 categories with row counts.
- **STATISTICS.md** — counts by category and source for the canonical corpus.
- **categories/** — one provenance-carrying link table per populated category
  (columns: Title | Authors | Year | Cited | Src | Query | Link).
- **COVERAGE_AUDIT.md** — exact per-query coverage (zero-hit list).
- **phase1/** — Phase-1 harvest caches and tables (GitHub/Crossref/Wikipedia).
- **phase2/** — Phase-2 unified corpus source (feeds `categories/` via
  `promote_release.py`) plus institutional cache and LINK/liveness reports
  under `phase3/` (sibling directory).
- **CURATED_LINKS.md / expansion/** — hand-verified seed links and the
  early GitHub expansion set.

Start with INDEX.md. For the visual browser, open `../docs/index.html`.
