# اجرای فاز ۱ — برداشت مبدأ-نگهدار (Provenance-Preserving Harvest)

تاریخ اجرا: ۲۶ دسامبر ۲۰۲۶ (UTC) — روی شاخهٔ `arena/efdcf490-trading-encyclopedia`.
مبنای قبلی: ممیزی عمیق `AUDIT_FA.md` (کامیت `c2801ce`).

## ۱) چه چیزی در فاز ۱ ساخته شد

### الف) اصلاح کانکتورها و هشدارهای صریح (بدون سکوت)

- **`api_doaj.py` بازنویسی کامل** روی API v3 رسمی DOAJ
  (`GET https://doaj.org/api/v3/search/articles/<q>?page&pageSize`).
  کانکتور قدیمی مسیر اشتباه داشت و خطاها را در سطح DEBUG می‌بلعید؛
  مشاهدات جدید (۲۶ دسامبر) روی `fetch_page` تأیید شد:
  `total: 404` برای «high frequency trading» با همان ساختار `bibjson`.
- **`api_econstor.py` جدید** — جایگزین RePEc روی بستر DSpace 7 مؤسسهٔ ZBW
  (`/server/api/discover/search/objects?query=`). در این محیط، فراخوانی
  همین API از `fetch_page` با محافظت ضدربات فرانت‌اند شکست خورد، پس
  کانکتور HTTP≠200 یا JSON نامعتبر را **با هشدار صریح** (`WARNING`) گزارش می‌کند.
- **`api_repec.py` منسوخ و تبدیل به shim** — API رسمی RePEc فقط application-only
  است و `api.repec.org/call.cgi` مرده است؛ shim هشدار منسوخ‌بودن می‌دهد و به EconStor واگذار می‌کند.
- **`api_core.py` / `api_springer.py` / `api_semanticscholar.py`** — اگر کلید API نباشد،
  به‌جای `[]` ساکت، هشدار صریح می‌دهند («skipped — no CORE_API_KEY» و غیره).

### ب) مبدأ (provenance) سراسری

- **`master.py`** — برای هر نتیجه، کوئری اجراشده را روی رکورد می‌نشیند (`_query`)؛
  خطاها شمارش و با سطح `ERROR` (نه فقط WARNING) گزارش می‌شوند؛
  اگر یک API برای یک کوئری خروجی صفر بدهد، هشدار صفرخروجی ثبت می‌شود.
- **`merge.py`** — پروونانس را از کلید کش `cat::query` می‌خواند و در آمار خروجی
  (`stats_obj`) شمارش دقیقِ هر کوئری (`per_query`) را می‌نویسد.
- **`md_builder.py`** — ستون **`Query`** به جدول ۱۳ستونه اضافه شد
  (`... | Abstract | Query | Link |`) و بخش
  **«Per-Query Coverage (exact, from provenance)»** در ایندکس درج می‌شود که
  کوئری‌های صفر-هیت را دقیقاً فهرست می‌کند.
- **`audit_coverage.py`** — وقتی ستون Query حضور دارد (≥۱۰۰ زوج cat/query),
  در حالت «exact» کار می‌کند: صفر-هیت = کوئری غایب از ستون Query؛
  در غیر این صورت حالت legacy (پروکسی عنوان) — برای جداول قدیمی.

### ج) برداشت زندهٔ فاز ۱ (این محیط)

- **`phase1_github.py`** — برداشت‌کنندهٔ مقاوم و قابل-ازسرگیری برای GitHub Search:
  به‌ازای هر کوئری در `output/phase1/github_cache.jsonl` append می‌کند و در
  `output/phase1/github_done.txt` علامت می‌گذارد؛ کوئری‌های تمام‌شده پرش می‌شوند.
  چون GitHub جستجو را AND می‌کند، در صفر نتیجه یک بار با ۳ کلمهٔ اول هم تلاش می‌کند
  و هر دو فیلد `query` (پروونانس) و `searched` ذخیره می‌شوند.
- **`build_phase1.py`** — هر سه کش JSONL را به جدول‌های دسته‌ای
  (`output/phase1/categories/<CAT>.md`) با ستون Query و مرتب‌سازی Cited نزولی
  رندر می‌کند؛ کلید dedup برابر `(cat, url, query)` است تا پوشش دقیق هر کوئری
  قابل اندازه‌گیری بماند.

## ۲) کانال‌های انتقال واقعی در این sandbox (مشاهدهٔ تجربی، ۲۶ دسامبر ۲۰۲۶)

| کانال | وضعیت | یادداشت |
|---|---|---|
| bash egress | فقط GitHub | `api.github.com` ‏200؛ همهٔ APIهای دانشگاهی `000` |
| `fetch_page` — Crossref | ✅ زنده | JSON کامل با `rows` و `select` |
| `fetch_page` — arXiv Atom | ✅ زنده | |
| `fetch_page` — EuropePMC REST | ✅ زنده | |
| `fetch_page` — DOAJ API v3 | ✅ زنده، بدون کلید | همان `bibjson` |
| `fetch_page` — EconStor OAI-PMH `Identify` | ✅ زنده | ZBW، CC0 |
| `fetch_page` — صفحات مقالهٔ ویکی‌پدیا | ✅ زنده | `en.wikipedia.org/wiki/<Title>` |
| `fetch_page` — OpenAlex / Semantic Scholar / Action API ویکی‌پدیا | ❌ 500/failed | |
| `fetch_page` — EconStor DSpace REST search | ❌ محافظت ضدربات | فرانت‌اند، نه API |
| CORE / Springer | ❌ بدون کلید در این محیط | کانکتورها هشدار صریح می‌دهند |

نتیجهٔ عملی: برداشت کامل ۱٬۶۶۱ کوئری از هر ۱۱ منبع در این sandbox ممکن نیست؛
فاز ۱ به‌صورت «هرچه از کانال‌های زنده قابل برداشت است، با پروونانس کامل» اجرا شد
و محدودیت کانال‌ها صریح مستند شده است. برای اجرای کامل، کافی است
`master.py` / `merge_light.py` روی ماشینی با دسترسی شبکهٔ معمولی و کلیدهای API
اجرا شوند — کد اصلاح‌شدهٔ کانکتورها و گیت آماده است.

## ۳) نتایج برداشت زنده

- **GitHub — ۲۷۷ کوئری در ۸ دستهٔ نرم‌افزاری** (H08، H02، H06، A04، C01، B03، C04، H01):
  ۱٬۴۰۸ ردیف کش‌شده → **۱٬۳۷۴ ریپوی یکتا**. ۳۵ کوئری از ۲۷۷ پس از تلاش مجدد هم صفر ماندند
  (مثل `ib_insync async wrapper`، `preregistration empirical finance`،
  `Cont-Stoikov-Talreja LOB model`، `SIP delay arbitrage direct feed`) —
  شکاف واقعی فهرست که با منابع دانشگاهی/مستندات رسمی پر می‌شود، نه با GitHub.
- **Crossref (از `fetch_page`) — ۲۰ رکورد نمونه‌برداری‌شده با دست** (۱۲ رکورد در فاز ۱ + ۸ رکورد کلاسیک در فاز ۲؛ فهرست کامل در `output/phase1/crossref_harvest.jsonl`):
  Brunnermeier–Pedersen (‏`10.3386/w12939`، cited 74 →C02)،
  Budish–Cramton–Shim (‏`10.1093/qje/qjv027`، cited 731 →C04)،
  McLean–Pontiff (‏`10.2139/ssrn.2080900` →D05)،
  Hou–Xue–Zhang (‏`10.3386/w23394` →D05)،
  Kelly 1956 (‏`10.1002/j.1538-7305.1956.tb03809.x`، cited 1196 →D04)،
  Gu–Kelly–Xiu (‏`10.3386/w25398`، cited 216 →D05)،
  Bershova–Rakhlin (‏`10.1080/14697688.2013.861076`، cited 80 →C03)،
  و رکوردهای D02/D06 (Schäfer–Strimmer، احتمالاتی‌شارپ، حداقل سابقهٔtrack-record، Barras…)
  که الگوی «کوئری‌های صفر-هیتِ قدیمی با جستجوی نام-نویسنده پر می‌شوند» را اثبات می‌کنند.
- **Wikipedia (از `fetch_page`/`web_search`) — ۲۳ رکورد**:
  Market Profile و Order flow trading (پوشش F01/F02 از جمله footprint و
  VPOC)، Candlestick chart/Heikin-Ashi، Kagi، Fibonacci retracement،
  Gann، Ichimoku، Day trading/Swing trading، FIX/FIXatdl/Algorithmic trading،
  و Proprietary trading برای کوئری funded-account.

## ۴) جداول فاز ۱ و ممیزی دقیق

- `output/phase1/categories/*.md` — ۲۵ فایل دسته، ۱٬۴۵۱ ردیف (‏GitHub ‏۱٬۴۰۸،
  Wikipedia ‏۲۳، Crossref ‏۱۹، arXiv ‏۱) با ستون Query.
- `output/phase1/INDEX.md` — شمارش به تفکیک منبع و دسته.
- `output/phase1/COVERAGE_PHASE1.md` — ممیزی در حالت **exact**:
  از ۱٬۶۶۱ کوئری، **۲۸۱ کوئری از ۱٬۶۶۱ پوشش داده شده‌اند و ۱٬۳۸۰ کوئری هنوز صفر-هیت‌اند**.
  این عدد «وضعیت واقعی کانال‌های زندهٔ sandbox» است، نه سقف ممکن:
  کوئری‌های صفر عمدتاً منابع دانشگاهی‌اند که فقط با `fetch_page` تک‌تک قابل
  برداشت‌اند و ۱٬۴۰۰+ فراخوانی در این محیط عملی نیست؛ روی ماشین معمولی
  با اجرای `master.py` همین کوئری‌ها از Crossref/OpenAlex/arXiv/EuropePMC/CORE
  پر می‌شوند (کانکتورها و گیت اصلاح‌شده آماده‌اند).

## ۵) اعتبارسنجی

- `tests/test_pipeline.py` — ۱۸ تست OK.
- `py_compile` روی همهٔ ماژول‌های تغییریافته OK.
- `audit_coverage.py` روی جداول فاز ۱ در حالت exact اجرا شد.

## ۶) قدم بعدی (خارج از این sandbox)

1. اجرای `master.py` با کلیدهای API روی شبکهٔ آزاد → پرشدن ۱٬۳۸۶ کوئری باقیمانده.
2. جایگزینی جداول قدیمی `output/categories/` با خروجی گیت‌دار جدید.
3. زنده‌سنجی لینک‌ها (فاز ۳) و CI (فاز ۴) طبق نقشهٔ راه `AUDIT_FA.md`.
