# Trading & Financial Markets Encyclopedia — output guide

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
