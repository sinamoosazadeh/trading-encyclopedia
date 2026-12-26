# اجرای فاز ۲ — منابع نهادی و صنعتی (Institutional & Industry Sources)

تاریخ اجرا: ۲۶ دسامبر ۲۰۲۶ (UTC) — روی شاخهٔ `arena/efdcf490-trading-encyclopedia`.
مبنای قبلی: `AUDIT_FA.md` (نقشهٔ راه فاز ۲) و `PHASE1_FA.md` (کامیت `a3affca`).

## ۱) هدف فاز ۲ طبق نقشهٔ راه

پوشش دسته‌به‌دسته از منابع **نهادی/صنعتی** به‌جای صرفاً شاخص‌های ژورنالی:
مشخصات بورس‌ها (NASDAQ ITCH/OUCH/MoldUDP64، CME MDP 3.0/SBE، Eurex EOBI،
NYSE OpenBook)، استاندارد FIX، اسناد ناشران مرکزی و ناظر
(BIS/IMF/ECB/Fed/SEC/CFTC/ESMA/FCA/FATF/IOSCO/FSB)، زیرساخت تسویه
(CME SPAN، DTCC، Euroclear/CREST، Swift)، و مستندات فروشندگان/پلتفرم‌ها
(Bloomberg BLPAPI، LSEG Refinitiv، Databento، IBKR TWS API،
Binance/Coinbase/Alpaca/Deribit API، Pine Script، MQL4/MQL5، Equinix).

## ۲) چه چیزی ساخته شد (عملیاتی و قابل اجرا توسط کاربر)

- **`institutional_registry.py`** — رجیستری ۷۵ منبع راستی‌آزمایی‌شده.
  هر مدخل: `{id, source, title, url, authors, year, doc_type,
  access_level, categories, keywords, queries, note}`.
  نگاشت به تاکسونومی از دو مسیر: کلیدواژهٔ عبارتی روی متن کوئری +
  پین دقیق `queries` (با تست اعتبارسنجی در برابر `config.CATEGORIES`).
- **`api_institutional.py`** — کانکتور استاندارد پروژه (`search(query, limit)`)
  با دو لایه:
  1. لایهٔ رجیستری (آفلاین، قطعی، بدون کلید و بدون شبکه) — در CI و sandbox هم کار می‌کند؛
  2. لایهٔ زندهٔ اختیاری: **SEC EDGAR** جست‌وجوی تمام‌متن (`efts.sec.gov`)
     و **FRED series search** (فقط با `FRED_API_KEY`). شکست شبکه
     با `WARNING` صریح گزارش می‌شود و `[]` برمی‌گردد (نه crash، نه سکوت).
- **`master.py`** — ثبت منبع جدید: `python3 master.py --api institutional`
  (در `--api all` هم خودکار).
- **`phase2_harvest.py`** — برداشت قطعی روی هر ۱٬۶۶۱ کوئری →
  `output/phase2/institutional_cache.jsonl` (با پروونانس cat/query کامل).
  گزینهٔ `--live-sec` برای تکمیل لایهٔ زندهٔ SEC روی کوئری‌های بدون هیت رجیستری.
- **`build_phase2.py`** — ادغام بدنهٔ فاز ۱ (GitHub/Crossref/Wikipedia/arXiv)
  با برداشت نهادی → `output/phase2/categories/*.md` (۳۲ دسته، ستون Query)،
  `output/phase2/INDEX.md` و `output/phase2/STATS.json`.
  کلید dedup: `(cat, url, query)`.
- **`config.py`** — دامنه‌های ناشران فاز ۲ به `OPEN_DOMAINS` اضافه شد؛
  کلید `FRED_API_KEY` از محیط خوانده می‌شود (همچنین در `.env.example`).
- **`tests/test_institutional.py`** — ۱۰ تست جدید (صحت URLها، وجود دسته‌ها
  و کوئری‌های پین در تاکسونومی، تطبیق مثبت ITCH/SPAN/MiCA/spoofing،
  عدم تطبیق کوئری نامرتبط، شکل خروجی لایهٔ رجیستری بدون شبکه).
  مجموع تست‌ها: **۲۸ تست OK**.

## ۳) روش راستی‌آزمایی (بدون حدس و بدون جعل)

- egress از bash در این sandbox فقط GitHub را باز می‌گذارد
  (`curl` به bis.org/sec.gov/cmegroup.com/nasdaqtrader.com/fixtrading.org
  همگی `000`؛ `api.github.com` ‏`200`) — پس راستی‌آزمایی URLها با
  `web_search` (URL نتیجهٔ واقعی) و `fetch_page` (خواندن صفحهٔ زنده:
  NYSE Technical Documents، Databento MBP-10، Deribit API، BIS PFMI،
  FIXatdl) انجام شد و ریپوها با GitHub API ‏`200` تأیید شدند
  (binance-spot-api-docs، Refinitiv/Real-Time-SDK، QuickFIX، CCXT،
  coinbase-advanced-py).
- نتیجهٔ نامربوط صریحاً **رد** شد، نه اینکه ثبت شود: نمونه‌ها —
  Ho-Stoll (نتیجهٔ SSRN نامرتبط)، Vasicek (رسالهٔ SSRN نامرتبط)،
  Lee-Ready تلاش اول (شیمی، ChemRxiv). این‌ها جا ماندند تا ادعای
  پوشش با رکورد غلط باد نشود.
- برای F04/ICT همچنان هیچ «منبع canonical» جعل نشد (طبق `AUDIT_FA.md`).

### گروه‌های منبع در رجیستری (۷۵ مدخل)

| گروه | نمونه‌های کلیدی |
|---|---|
| مشخصات بورس/فید | Nasdaq TotalView-ITCH 5.0، MoldUDP64، SIP/CQT، NYSE Integrated/OpenBook Ultra/Aggregated/Symbology، CME MDP 3.0 + SBE، Eurex T7 EOBI + FIX LF، ICE Consolidated Feed |
| استاندارد FIX | FIX Latest، FIXatdl 1.1، QuickFIX |
| ناظرها و استانداردگذاران | SEC 15c3-5، سخنرانی enforcement مربوط به spoofing، لغو 2026 قواعد 611/610(e) در Reg NMS، CFTC position limits + large-trader Part 17/FIXML، ESMA Supervisory Briefing الگوریتمی 2026 + Art.48 + Q&A kill-functionality، FCA UK MAR، MiCA (EUR-Lex)، FATF VA/VASP 2025، IOSCO، FSB |
| بانک‌های مرکزی و داده | BIS PFMI (مرور + PDF کامل) و BCBS 239، BIS AER 2025/2026، Federal Reserve SR 26-2 (جایگزین SR 11-7)، یادداشت پیاده‌سازی پولی دسامبر ۲۰۲۵، NY Fed SRF، Bank of England Financial Stability، ECB، FRED API، IMF WEO/Data |
| تسویه و پساتجارت | CME SPAN Methodology + Margin Model، DTCC T+1 Playbook + Conversion Guide، Euroclear Settlement + CREST، Swift GPI |
| فروشندگان و APIها | Bloomberg BLPAPI docs + API Library، LSEG Refinitiv RT SDK، Databento (docs/MBP-10/Historical)، IBKR TWS API + API Solutions، Binance Spot API docs، Coinbase Advanced Trade docs + SDK، Alpaca Historical API، CCXT، Deribit API |
| پلتفرم‌ها | TradingView Pine Script، مستندات MQL4/MQL5، MetaTrader 5، QuantConnect LEAN |
| شبکه و زمان | Equinix Precision Time (PTP/IEEE 1588) و NY6 |

## ۴) نتایج عددی (ممیزی exact روی جداول فاز ۲)

- برداشت نهادی به‌تنهایی: **۱۶۱ ردیف** روی **۱۴۵ کوئری** از **۱۵ دسته**
  (H05 ‏۲۸ ردیف، C06 ‏۱۸، G02 ‏۱۶، H03 ‏۱۶، H06 ‏۱۵، H08 ‏۱۰، D03 ‏۸،
  C01 ‏۷، H07 ‏۶، C05 ‏۴، H04 ‏۴، H01 ‏۳، C04 ‏۳، E02 ‏۱، C02 ‏۱).
- بدنهٔ یکپارچهٔ فاز ۲ (فاز ۱ + نهادی):
  **۱٬۶۱۱ ردیف، ۳۲ دسته، ۳۸۷ کوئری پوشش‌داده‌شده از ۱٬۶۶۱ (۲۳٫۳٪)،
  ۱٬۲۷۴ کوئری صفر-هیت** — ممیزی در `output/phase2/COVERAGE_PHASE2.md`
  (حالت exact با ستون Query) و خلاصه در `output/phase2/STATS.json`.
  نسبت به پایان فاز ۱ (۲۸۱ کوئری) ‏۱۰۶ کوئری تازه از منابع نهادی پر شد.
- در همین دور کش Crossref هم با ۸ رکورد کلاسیک دیگر کامل شد
  (Lee–Ready 1991 ‏cited 2638، Kyle 1985 ‏cited 7545،
  Almgren–Chriss 2001 ‏cited 1317، Merton 1974 ‏cited 1628،
  Altman 1968 ‏cited 12662، Menkveld، Cont–Stoikov–Talreja، Hasbrouck)؛
  خروجی فاز ۱ نیز بازسازی شد (۱٬۴۵۱ ردیف، ۲۸۱ کوئری).

## ۵) محدودیت صادقانه و مسیر بستن آن

۱٬۲۷۴ کوئری صفر-هیت عمدتاً کوئری‌های **دانشگاهی** دسته‌های A/B/D/E/F/G هستند
که هیچ منبع نهادیِ مشروع آن‌ها را پر نمی‌کند (مثلاً معادلات GARCH یا
مدل‌های نرخ بهره). این خلأ با «اجرای کامل فاز ۱ روی شبکهٔ آزاد» بسته می‌شود:
کانکتورهای اصلاح‌شده و گیت آماده‌اند و کافی است:

```bash
pip install -r requirements.txt
cp .env.example .env        # کلیدهای اختیاری: CORE/SPRINGER/SEMANTIC_SCHOLAR/FRED/GITHUB
python3 master.py --api all # شامل institutional جدید
python3 merge.py
python3 audit_coverage.py   # پوشش دقیق پس از اجرا
```

لایهٔ زندهٔ SEC EDGAR در این sandbox (egress مسدود) با هشدار صریح
`WARNING ... SSLError` برمی‌گردد و خروجی صفر همان‌جا متوقف می‌شود؛
روی ماشین کاربر همان کد بدون تغییر کار می‌کند. برای SEC حتماً
`TRADING_ENCYCLOPEDIA_CONTACT_EMAIL` را در `.env` بگذارید (الزام fair-access خود SEC).

## ۶) نحوهٔ استفادهٔ مستقیم از خروجی فاز ۲

- خواندن انسانی: `output/phase2/INDEX.md` ← لینک هر دسته ← جدول با ستون Query.
- بازتولید کامل از صفر:
  `python3 phase2_harvest.py && python3 build_phase2.py && python3 audit_coverage.py --categories-dir output/phase2/categories --out output/phase2/COVERAGE_PHASE2.md`
- تست: `python3 -m unittest discover -s tests -v` (۲۸ تست، بدون شبکه).

## ۷) قدم بعدی (فاز ۳ و ۴ طبق نقشهٔ راه)

- فاز ۳: زنده‌سنجی لینک‌ها (HEAD/GET روی DOI و URLها، ثبت 200/404/paywall، جایگزینی مرده‌ها).
- فاز ۴: CI روی تست‌ها، اجرای دوره‌ای + گزارش diff پوشش، تصمیم دربارهٔ `toobit.zip` و `merge_light.py`، و اجرای کامل دانشگاهی برای بستن ۱٬۲۷۴ صفر-هیت باقیمانده.
