# Curated Expansion Links (manual seed, additive)

> Purpose: the scholarly-API corpus structurally misses the practitioner
> half of the taxonomy (Wyckoff/VSA, Elliott Wave, Ichimoku, chart types,
> platforms, prop-firm rules, exchange specs). This file seeds those
> categories with authoritative, freely accessible references. It is
> **additive**: the generated category tables are not modified.
>
> Provenance tiers:
> - **A** — URL verified live on 2026-12-26 (web search result, page fetch,
>   or GitHub API `200`).
> - **B** — canonical vendor/project root or standard encyclopedia title;
>   high confidence, re-verified automatically on the first full run
>   (`python master.py --api wikipedia|github`, see `api_wikipedia.py`).
>
> Known gap, stated honestly: ICT / Smart Money Concepts has **no**
> encyclopedia article and no standards body; the nearest references are
> vendor education libraries (listed under F04) and the distinct
> "smart money index" indicator article. Do not fabricate a canonical
> ICT source.

## F01 — Market Profile & Auction Theory

- [Market profile — Wikipedia](https://en.wikipedia.org/wiki/Market_profile) — Steidlmayer/CBOT, TPO, value area, POC. (A)
- [Limit order book / Order book — Wikipedia](https://en.wikipedia.org/wiki/Limit_order_book) (A)

## F02 — Order Flow, Footprint & Tape Reading

- [Spoofing (finance) — Wikipedia](https://en.wikipedia.org/wiki/Spoofing_(Finance)) (A)
- [Bookmap](https://bookmap.com/) — order-book heatmap vendor. (B)
- [Sierra Chart](https://www.sierrachart.com/) — DOM/footprint platform docs. (B)
- [Jigsaw Trading](https://www.jigsawtrading.com/) — DOM/tape platform. (B)
- [ATAS](https://atas.net/) — footprint/tape platform. (B)
- [Quantower](https://www.quantower.com/) — order-flow platform. (B)

## F03 — Wyckoff Method & VSA

- [Richard Wyckoff — Wikipedia](https://en.wikipedia.org/wiki/Richard_Wyckoff) — Wyckoff Method origin, phases, laws. (A)
- [Volume Spread Analysis — LuxAlgo Library](https://www.luxalgo.com/library/concept/volume-spread-analysis/) — VSA bar grammar (effort vs result). (A)

## F04 — Smart Money Concepts & ICT

- [Smart money index — Wikipedia](https://en.wikipedia.org/wiki/Smart_money_index) — *related but distinct* indicator concept; do not confuse with ICT/SMC. (A)
- [Harmonic Patterns — LuxAlgo Library](https://www.luxalgo.com/library/concept/harmonic-patterns/) — vendor education for pattern terminology used by SMC/ICT communities. (A)
- Gap: no canonical ICT reference exists. Community material is
  video/course based and not encyclopedically stable; coverage for F04
  should rely on `api_wikipedia` search hits plus vendor libraries,
  not on a single authoritative page.

## F05 — Technical Analysis & Chart Patterns

- [Technical analysis — Wikipedia](https://en.wikipedia.org/wiki/Technical_analysis) (A)
- [Head and shoulders (chart pattern) — Wikipedia](https://en.wikipedia.org/wiki/Head_and_shoulders_(chart_pattern)) (A)
- [Candlestick pattern — Wikipedia](https://en.wikipedia.org/wiki/Candlestick_pattern) (B)

## F06 — Harmonic Patterns & Elliott Wave

- [Elliott wave principle — Wikipedia](https://en.wikipedia.org/wiki/Elliott_wave_principle) (A, fetched live)
- [Harmonic Patterns — LuxAlgo Library](https://www.luxalgo.com/library/concept/harmonic-patterns/) — Gartley/Bat/Butterfly/Crab ratio rules. (A)
- [Elliott Wave Theory — LuxAlgo Library](https://www.luxalgo.com/library/concept/elliott-wave-theory/) (A)

## F07 — Specialized Trading Schools

- [Ichimoku Kinkō Hyō — Wikipedia](https://en.wikipedia.org/wiki/Ichimoku_Kink%C5%8D_Hy%C5%8D) (A)
- [W. D. Gann — Wikipedia](https://en.wikipedia.org/wiki/W._D._Gann) (B)

## F10 — Chart Types & Price Visualization

- [Renko chart — Wikipedia](https://en.wikipedia.org/wiki/Renko_chart) (A)
- [Point and figure chart — Wikipedia](https://en.wikipedia.org/wiki/Point_and_figure_chart) (A)
- [Kagi chart — Wikipedia](https://en.wikipedia.org/wiki/Kagi_chart) (A, talk page confirms article)
- [Heikin-Ashi — Wikipedia](https://en.wikipedia.org/wiki/Heikin-Ashi) (B — verify title on first api_wikipedia run)

## F09 — Trading Styles & Timeframes

- [Day trading — Wikipedia](https://en.wikipedia.org/wiki/Day_trading) — incl. scalping and swing-trading sections. (A)
- [Trading strategy — Wikipedia](https://en.wikipedia.org/wiki/Trading_strategy) (A)

## F11 — Market Scanning & Signal Discovery

- [Trading strategy — Wikipedia](https://en.wikipedia.org/wiki/Trading_strategy) (A)
- [TradingView Pine Script documentation](https://www.tradingview.com/pine-script-docs/) — screener/alert scripting reference. (B)

## C01 — Market Microstructure & Order Book

- [Order book — Wikipedia](https://en.wikipedia.org/wiki/Limit_order_book) (A)
- [ABIDES-ecosystem simulators on GitHub](expansion/GITHUB_LINKS.md) — see expansion file, C01 section. (A)

## C04 — HFT & Market Making

- [High-frequency trading — Wikipedia](https://en.wikipedia.org/wiki/High-frequency_trading) (A)
- [hftbacktest — GitHub](https://github.com/nkaz001/hftbacktest) (A, API 200)

## H03 — Regulation, Compliance & Market Integrity

- [Spoofing (finance) — Wikipedia](https://en.wikipedia.org/wiki/Spoofing_(Finance)) (A)
- Regulator/publisher homes already allow-listed in `config.OPEN_DOMAINS`
  (SEC, CFTC, ESMA, FCA, BIS, IOSCO, ECB, Bank of England). (B — domains, not deep links)

## H04 — Prop-Firm, Retail Systems & Grid Trading

- [Proprietary trading — Wikipedia](https://en.wikipedia.org/wiki/Proprietary_trading) — incl. retail funded-account model and MetaQuotes prop-firm cutoff. (A)

## H05 — Market Data Levels, Feeds & Architecture

- [NASDAQ TotalView-ITCH 5.0 specification (PDF, Nasdaq)](https://www.nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/NQTVITCHspecification.pdf) (A — canonical spec URL found via search)
- [MoldUDP64 specification (PDF, Nasdaq)](https://www.nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/moldudp.pdf) (A — same source)

## H06 — Exchange Connectivity, APIs & OMS

- [FIXatdl — Wikipedia](https://en.wikipedia.org/wiki/FIXatdl) (A)
- [Algorithmic trading — Wikipedia](https://en.wikipedia.org/wiki/Algorithmic_trading) (A)
- [FIX Trading Community](https://www.fixtrading.org/) — standards body. (B)
- [QuickFIX — GitHub](https://github.com/quickfix/quickfix) (A, in expansion file)
- [CCXT — GitHub](https://github.com/ccxt/ccxt) (A, in expansion file)
- [CCXT documentation](https://docs.ccxt.com/) (B)

## H08 — Trading Platforms & Tools

- [QuantConnect Lean — GitHub](https://github.com/QuantConnect/Lean) (A, expansion file)
- [backtrader — GitHub](https://github.com/mementum/backtrader) (A, expansion file)
- [vectorbt — GitHub](https://github.com/polakowo/vectorbt) (A, expansion file)
- [vn.py — GitHub](https://github.com/vnpy/vnpy) (A, API 200)
- [TA-Lib — GitHub](https://github.com/TA-Lib/ta-lib) (A, API 200) · [ta-lib.org](https://ta-lib.org/) (B)
- [MetaTrader 5](https://www.metatrader5.com/) (B) · [MQL4 reference](https://docs.mql4.com/) (B) · [MQL5 documentation](https://www.mql5.com/en/docs) (B)
- [NautilusTrader](https://nautilustrader.io/) (B)

## B01/B03 — ML / RL in Finance (software)

- [mlfinlab — GitHub](https://github.com/hudson-and-thames/mlfinlab) (A, API 200)
- [FinRL — GitHub](https://github.com/AI4Finance-Foundation/FinRL) (A, API 200)

## E01 — Derivatives, Options & Volatility (software)

- [QuantLib — GitHub](https://github.com/lballabio/QuantLib) (A, API 200) · [quantlib.org](https://www.quantlib.org/) (B)

## A04 — Backtesting & Validation (software)

- [backtesting.py — GitHub](https://github.com/kernc/backtesting.py) (A, API 200)
- Full live-fetched set: [expansion/GITHUB_LINKS.md](expansion/GITHUB_LINKS.md) (189 repos, 13 categories). (A)
