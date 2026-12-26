# ممیزی عمیق و بایت‌به‌بایت ریپوی Trading Encyclopedia

> تاریخ ممیزی: 2026-12-26 · مبنا: کامیت `eb8612ea1a331f89f5c67f95adb968c807f08b61`
> شاخهٔ کاری: `arena/efdcf490-trading-encyclopedia`
> روش: استخراج ماشینیِ کاملِ هر ۷۴ فایلِ tracked (هش SHA-256، اندازه،
> خطوط، رمزگذاری)، پارسِ ردیف‌به‌ردیفِ هر ۵۰ جدول دسته‌بندی
> (۲۳۶٬۶۱۹ انتساب)، استخراجِ تاکسونومی ۱٬۶۶۱ کوئری از `config.py`،
> اجرای تجربیِ طبقه‌بندِ قدیم و جدید روی هر ۱۷۷٬۳۳۰ عنوانِ یکتا، و
> بررسیِ تو‌در‌توی `toobit.zip`. هیچ بخشی خلاصه یا حذف نشده است؛
> جداول کامل در پیوست همین فایل و در `output/COVERAGE_AUDIT.md` آمده‌اند.

## ۰) حکم نهایی — پاسخِ مستقیم به پرسش

**بله، توسعهٔ این ریپو تا پوششِ «برای تقریباً هر عبارتِ تاکسونومی یک
لینکِ در دسترس» ممکن است و زیرساختِ لازم (تاکسونومی دقیق، کانکتورهای
API، ماشینِ ادغام) از هم‌اکنون در ریپو هست.** اما سه قیدِ غیرقابل‌حذف
وجود دارد که بدون رفعِ آن‌ها این ادعا امروز **نادرست** است:

1. **خروجیِ committed فعلی آلوده است.** از ۲۳۶٬۶۱۹ ردیف، فقط حدود
   ۳۵٪ عنوانشان واژهٔ مالی دارد؛ صدرِ چند دسته پر از مقالات
   زیست‌پزشکیِ پُراستناد است (مثلاً صدر A01 مقالهٔ AlphaFold با
   ۳۷٬۰۴۰ استناد است). علت، سه نقصِ همزمان است: الگوهای بیش‌ازحد
   کلی در `classifier.py`، انتسابِ خودکارِ «دستهٔ مبدأِ کوئری» بدون
   قیدِ مرتبط‌بودن، و کانکتورِ EuropePMC بدون هیچ فیلترِ موضوعی.
2. **نیمی از دسته‌ها (F و Hِ عملی) با APIهای دانشگاهی اصولاً پر
   نمی‌شوند.** Wyckoff، ICT/SMC، Elliott Wave، Renko، قوانینِ
   prop-firm و پلتفرم‌ها در Crossref/OpenAlex/arXiv نمایندگیِ
   قابل‌توجهی ندارند؛ ۸۱ کوئری از ۱٬۶۶۱ کوئری در فایلِ دستهٔ خودشان
   حتی یک عنوانِ منطبق ندارند و این‌ها عمدتاً همین دسته‌ها و
   کوئری‌های نام‌خاص‌اند.
3. **پوششِ «به‌ازای هر عبارت» امروز قابل‌اندازه‌گیری نیست**، چون
   خروجی هیچ ستونِ provenance (کدام کوئری/کدام منبع) ندارد و فایل‌های
   میانیِ `data/batch_*.json` در گیت نیستند (`.gitignore`).

در همین نوبت، بخشِ کدِ رفعِ نقص‌ها و گسترشِ منابع اعمال و آزموده شد
(بند ۹). بازتولیدِ کاملِ جدول‌های ۴۹ مگابایتی نیازمندِ دسترسیِ
اینترنت به APIهای علمی و کلیدهای آن‌هاست که در این محیطِ sandbox
مسدود است (اثبات در بند ۱۰)؛ بنابراین ادعای نهایی باید بعد از یک
اجرای کامل روی ماشینی با اینترنت و کلیدها، با سنجه‌های
`audit_coverage.py` صادر شود — نه پیش از آن.

## ۱) موجودیِ بایت‌به‌بایتِ درختِ مبنا (۷۴ فایل)

هر فایلِ tracked در کامیتِ مبنا با اندازهٔ دقیقِ بایتی، ۱۲ کاراکترِ
اولِ SHA-256 و وضعیتِ رمزگذاری (UTF-8 سالم یا باینری) در پیوستِ
الف آمده است. جمع‌ها: **۵۶٬۶۹۷٬۳۹۴ بایت** در کلِ درخت، که
**۴۸٬۹۴۶٬۶۴۵ بایت** آن ۵۰ فایلِ دسته‌بندیِ `output/categories/` و
**۷٬۵۶۸٬۱۵۰ بایت** آن `toobit.zip` (نامرتبط با موضوع، بند ۸-د۱۱)
است. کدِ پایتونِ مبنا ~۱۷۳ کیلوبایت (۱۷۳٬۳۳۸ بایت) در ۱۸ فایل است؛ بزرگ‌ترین فایلِ
کد `config.py` با ۷۶٬۷۹۵ بایت و ۱٬۹۳۶ خط (تاکسونومی) است.

## ۲) معماری و جریانِ داده

```
config.py (تاکسونومی: ۵۰ دسته، ۱٬۶۶۱ کوئری)
   │
master.py ──► api_*.py (۹ کانکتورِ قدیم + wikipedia/github جدید)
   │            │  هر کانکتور: search(query, limit) -> records
   │            ▼
   │       data/batch_<api>.json   (در .gitignore؛ در ریپو غایب)
   │
merge.py / merge_light.py ──► فیلتر زبان + dedup + classify()
   │                            classifier.py (الگوهای INFORMAL)
   ▼
md_builder.py (قالبِ ۱۲ ستونه)  یا  merge_light.py (قالبِ ۹ ستونهٔ committed)
   │
   ▼
output/INDEX.md + STATISTICS.md + categories/*.md (+ کپیِ /sdcard)
```

نکتهٔ ساختاریِ مهم: **دو مسیرِ تولیدِ جدول وجود دارد و خروجیِ
committed از مسیرِ دوم (`merge_light.py`، قالبِ ۹ ستونه با برشِ
عنوان به ۸۰ و نویسنده به ۶۰ کاراکتر) ساخته شده، نه از
`md_builder.py` فعلی (قالبِ ۱۲ ستونه با Type/Keywords/Abstract).**
اجرای فعلیِ `merge.py` خروجی‌ای با شکلِ متفاوت از فایل‌های committed
تولید می‌کند؛ این دوگانگی باید با انتخابِ یک مسیرِ canonical رفع شود
(پیشنهاد: `merge.py` + `md_builder.py`).

## ۳) تاکسونومی (config.py)

- ۵۰ دسته در ۸ بلوک: A ریاضی/کمی (۵)، B هوش مصنوعی و داده (۴)،
  C ریزساختار و اجرا (۷)، D پرتفوی و ریسک (۷)، E ابزارهای مالی (۵)،
  F روش‌ها و سبک‌های معامله (۱۱)، G بنیادی و کلان (۳)،
  H زیرساخت و مقررات (۸).
- مجموعِ کوئری‌ها: **۱٬۶۶۱** (به‌ازای دسته بین ۲۸ تا ۶۸؛ کمینه
  D04/H04 با ۲۸، بیشینه A05 با ۶۸). توزیعِ بلوکی: F ‏۳۳۷، A ‏۲۶۲،
  H ‏۲۵۴، C ‏۲۲۳، D ‏۲۱۱، E ‏۱۵۱، B ‏۱۳۳، G ‏۹۰.
- فقط **۳ کوئری دقیقاً تکراری** بین دسته‌ها هست:
  `kernel bypass dpdk openonload`، `hardware timestamping nic trading`،
  `liquidation cascade leverage crypto` — یعنی تاکسونومی از نظر
  واژگانی تقریباً بدونِ هم‌پوشانیِ لفظی طراحی شده، هرچند هم‌پوشانیِ
  *مفهومی* (مثلاً کوئری‌های روش‌های آماری در A05 و کاربردشان در D/E)
  عمدی و زیاد است.
- تنظیماتِ اجرا از محیط خوانده می‌شود (`RESULTS_PER_QUERY=50`،
  `REQUEST_DELAY=1.5`، `MAX_WORKERS=2`، `TIMEOUT=35`،
  `MAX_RETRIES=4`) و کلیدهای API فقط از env — طراحیِ امنیتیِ درستی
  است (کامیتِ مبنا هم هات‌فیکسِ حذفِ credential بوده).

## ۴) منابعِ موجود و سهمِ واقعیِ آن‌ها در خروجی

۹ کانکتورِ قدیم: Crossref، OpenAlex، Semantic Scholar، Springer،
arXiv، CORE، EuropePMC، DOAJ، RePEC. سهمِ واقعی در خروجیِ ۲۰۲۶-۱۰-۱۵
(جمعِ یکتایِ by-source در `STATISTICS.md` = **۱۷۷٬۴۴۴ آیتم**):

| منبع | آیتمِ یکتا | وضعیت |
|---|---:|---|
| CrossRef | ۶۰٬۷۷۸ | فعال‌ترین |
| arXiv | ۳۲٬۳۹۸ | فعال |
| EuropePMC | ۳۲٬۲۹۶ | فعال، ولی عاملِ اصلیِ آلودگی (بند ۸-د۱) |
| CORE | ۲۶٬۷۷۱ | فعال (کلید داشته) |
| OpenAlex | ۲۵٬۱۶۹ | فعال |
| SemanticScholar | **۳۲** | عملاً مرده (بدون کلید، rate-limit) |
| Springer | **۰** | بدون کلید اجرا نشده |
| DOAJ | **۰** | صفر — احتمالاً پارامتر/نسخهٔ API ناسازگار |
| RePEC | **۰** | صفر — endpointِ `api.repec.org/call.cgi` مشکوک |

هاست‌های برترِ لینک‌ها (روی ۲۳۶٬۶۲۰ لینکِ استخراج‌شده): `doi.org`
با ۱۳۱٬۵۲۳، `arxiv.org` با ۴۵٬۶۰۵، `core.ac.uk` با ۳۴٬۸۲۱، سپس
ناشرانِ تجاری (MDPI، ScienceDirect، Springer، Wiley و…).
DOIِ یکتا: **۹۸٬۴۷۰**؛ URLِ یکتا: **۱۷۶٬۸۱۳**؛ URLهایی که در بیش از
یک دسته تکرار شده‌اند: **۴۶٬۳۴۹** (توزیع: ۲ دسته ۳۵٬۵۶۴، ۳ دسته
۸٬۹۰۲، … بیشینه ۲۰ دسته برای یک URL).

## ۵) سنجه‌های پوششِ امروز (روی committed output)

- انتساب (ردیف در همهٔ فایل‌ها): **۲۳۶٬۶۱۹**؛ آیتمِ یکتا: **۱۷۷٬۴۴۴**؛
  یعنی هر آیتم به‌طور میانگین در ۱٫۳۳ دسته نشسته است. نرخِ کلیِ
  «عنوانِ دارای واژهٔ مالی» با واژه‌نامهٔ گستردهٔ ممیزیِ اول ۳۵٫۳٪
  و با regexِ دروازهٔ جدید (مبنای جدولِ پیوستِ ج) حدود ۳۱٪ است؛
  اختلاف، اختلافِ تعریفِ سنجه است نه داده.
- عنوان‌های بریده‌شده در ۸۰ کاراکتر: **۹۷٬۰۴۷ ردیف (۴۱٪)**؛
  نویسنده‌های بریده‌شده در ۶۰ کاراکتر: **۴۹٬۵۱۷ ردیف**.
- ستونِ Src به ۴ کاراکتر بریده شده (`Cros/Euro/Open/arXi/Sema/CORE`).
- ستونِ Access فقط دو مقدار دارد: `OPEN` ‏۱۳۴٬۸۲۴ و `?` ‏۱۰۱٬۷۹۵؛
  مقادیرِ PART/GATE/PAY در خروجیِ `merge_light` نگاشت نشده‌اند و
  DOIها ذاتاً `?` گرفته‌اند.
- Year ناموجود (`-`): ۲۱٬۸۴۵؛ Venue ناموجود: ۱۰۵٬۷۲۶؛ Authors
  ناموجود: ۱۸٬۵۴۴.
- کوئری‌های zero-hit (هیچ عنوانی در فایلِ دستهٔ خودشان حتی نیمی از
  واژه‌های متمایزِ کوئری را ندارد): **۸۱ از ۱٬۶۶۱ (۴٫۹٪)**؛ و
  ۹۹ کوئریِ دیگر فقط ۱–۲ عنوان دارند. فهرستِ کاملِ هر ۸۱+۹۹ کوئری
  در `output/COVERAGE_AUDIT.md` و پیوستِ ب آمده است. این سنجه
  «کرانِ پایینِ» شکاف است: عنوانِ آیتمِ بازیابی‌شده الزاماً واژهٔ
  کوئری را ندارد، ولی نبودِ provenance یعنی سنجهٔ دقیق‌تر از
  committed output ممکن نیست (د۸).
- جدولِ کاملِ ۵۰ دسته (ردیف، URL یکتا، درصدِ عنوانِ مالی، منابع،
  OPEN٪، بریدگیِ عنوان٪) در پیوستِ ج و در `COVERAGE_AUDIT.md` است.
  کمترین نرخِ عنوانِ مالی: F06 ‏‏۴٫۴٪، F07 ‏‏۶٫۳٪، F10 ‏‏۷٫۳٪،
  H07 ‏‏۸٫۶٪، H06/F03 ‏‏۹٫۲٪؛ بیشترین: E01 ‏‏۶۱٫۰٪، D01 ‏‏۵۴٫۸٪،
  E02 ‏‏۵۴٫۹٪.

## ۶) شواهدِ عینیِ آلودگی (نمونه‌های صدرِ دسته‌ها)

- A01: «Highly accurate protein structure prediction with AlphaFold»
  (۳۷٬۰۴۰ استناد)، MEGA7، ColabFold، ff14SB — زیست‌شناسیِ ساختاری.
- A03: همان AlphaFold و «Accurate structure prediction of biomolecular
  interactions with AlphaFold 3».
- A05: «A global reference for human genetic variation»،
  «Naive Bayesian classifier for rapid assignment of rRNA sequences».
- F03 (Wyckoff): «Obesity is associated with macrophage accumulation…»,
  «The global distribution and burden of dengue» — چون الگوی
  `\baccumulat` و `\bdistribution\b` در هر علمی match می‌شود.
- C01: «Massively parallel digital transcriptional profiling of single
  cells»، «Decoding tumour phenotype by noninvasive imaging…».
- H08: «Squidpy: a scalable framework for spatial omics»،
  «The art of t-SNE for single-cell transcriptomics».

مرتب‌سازی بر اساسِ تعدادِ استناد (`sorted(..., cited_by, reverse)`)
این آلودگی را دقیقاً به صدرِ هر دسته هل داده است، یعنی بدترین
نمونه‌ها اولین چیزی‌اند که کاربر می‌بیند.

## ۷) نتیجهٔ آزمایشِ کنترل‌شده روی طبقه‌بند

روی هر ۱۷۷٬۳۳۰ عنوانِ یکتایِ committed output، طبقه‌بندِ قدیم
(فقط الگوها، بدونِ source_category) با طبقه‌بندِ جدید مقایسه شد:

- قدیم: ۵۹٬۷۸۰ عنوان (۳۳٫۷٪) دست‌کم یک الگو match کردند و ۷۹٬۵۳۲
  انتساب ساختند؛ **۶۶٪ عنوان‌ها هیچ الگویی نداشتند و فقط به‌خاطرِ
  انتسابِ خودکارِ source_category واردِ خروجی شده بودند** — این
  مکانیزمِ اصلیِ آلودگی است.
- جدید (دروازهٔ مرتبط‌بودن): ۴۴٬۰۰۰ عنوان و ۵۷٬۷۷۱ انتساب؛ نرخِ
  عنوانِ مالی از ۴۳٫۲٪ به **۵۹٫۵٪** رسید و از ۳۴٬۳۶۰ انتسابِ
  دارای واژهٔ مالیِ قدیم، **۳۴٬۳۴۷ انتساب (۹۹٫۹۶٪) حفظ شد**؛ یعنی
  دروازه تقریباً همهٔ انتساب‌های مرتبط را نگه داشت و عمدهٔ
  ۲۱٬۷۶۱ انتسابِ حذف‌شده، نامرتبط بودند.
- نمونه‌ها: AlphaFold ← `[]`؛ چاقی/ماکروفاژ ← `[]`؛
  «Random search for hyper-parameter optimization» ← ‏A01 (حفظ شد)؛
  مقالهٔ unit-root ← ‏A05 (حفظ شد، و دیگر به‌اشتباه F03 نیست)؛
  «Forecasting stock market volatility with GARCH» ← ‏A03+A05.

## ۸) فهرستِ نقص‌ها با ارجاعِ دقیق

- **د۱ (بحرانی) — آلودگیِ زیست‌پزشکیِ EuropePMC + انتسابِ خودکارِ
  source_category.** در `classifier.py` قدیم، `classify()` دستهٔ
  مبدأ را بی‌قید اضافه می‌کرد و اگر هیچ الگویی match نمی‌کرد همان
  را برمی‌گرداند؛ در `api_europepmc.py` کوئری بدونِ فیلترِ موضوعی
  به کالکشنِ عمدتاً زیست‌پزشکی می‌رفت و مرتب‌سازیِ `CITED desc`
  پُراستنادترین مقالاتِ زیست‌شناسی را برمی‌گرداند.
- **د۲ — الگوهای genericِ بیش‌ازحد کلی.** ساقه‌های
  `\boptimi[sz]`، `\bsimulat`، `\bpredict`، `\bforecast`، `\bvalidat`،
  `\bdistribution\b`، `\baccumulat`، `\bqueue\b`، `\bexecution\b`،
  `\bwolf\b`، `\bpca\b` (در زیست‌شناسی: آنتی‌ژنِ پروستات!) و …
  به‌تنهایی هر علمی را match می‌کنند. غلطِ تایپیِ `\bbownian motion\b`
  (به‌جای brownian) در E04 هم یک الگوی مرده ساخته بود.
- **د۳ — کدِ مرده.** `_extract_terms`، `_make_pattern`،
  `_build_patterns` و ثابت‌های `STRONG_SINGLES/STRONG_PHRASES` در
  `classifier.py` تعریف شده‌اند ولی هیچ‌جا فراخوانی نمی‌شوند؛
  `classify()` واقعی فقط از `INFORMAL_PATTERNS` استفاده می‌کرد.
- **د۴ — برشِ مخرب و dedupِ اشتباه.** در `merge_light.py` عنوان به
  ۸۰ و نویسنده به ۶۰ کاراکتر بریده می‌شود (۴۱٪ و ~۲۱٪ ردیف‌ها) و
  کلیدِ dedup هم عنوانِ نرمال‌شدهٔ **۸۰-کاراکتری** بود؛ دو عنوانِ
  متمایز با پیشوندِ مشترکِ ۸۰ کاراکتری یکی حذف می‌شد. همین برش در
  `utils.deduplicate` هم بود.
- **د۵ — دوگانگیِ قالب و برشِ منبع.** خروجیِ committed قالبِ
  `merge_light` است (۹ ستون، Src چهارکاراکتری)؛ `md_builder.py`
  فعلی قالبِ ۱۲ ستونه می‌سازد و `AUTHORS_INDEX/VENUES_INDEX/
  DOMAINS_GUIDE` را هم در `build_all` می‌نویسد که در ریپو غایب‌اند.
- **د۶ — سطحِ دسترسیِ ناقص.** `get_access_level` قدیم با
  substring روی کلِ URL کار می‌کرد (تقلب با query-string ممکن بود)
  و DOIها را ذاتاً `UNKNOWN` می‌گذاشت؛ خروجی فقط OPEN/? دارد.
- **د۷ — مسیرهای hard-coded و کرش هنگامِ import.** `utils.py`
  هنگامِ import روی `~/encyclopedia/run.log` دست می‌گذاشت و اگر
  آن پوشه نبود `FileNotFoundError` می‌داد (در این محیط با
  `HOME=/tmp/...` بازتولید شد). `merge_light.py` و `git_sync.py`
  مسیرهای `~/encyclopedia` و `/sdcard/...` را hard-code کرده‌اند
  و `merge_light.py` هنگامِ import کلِ build را اجرا می‌کند
  (بدونِ `__main__` guard).
- **د۸ — نبودِ provenance.** هیچ ستونی نمی‌گوید هر ردیف از کدام
  کوئری/دستهٔ مبدأ/منبع آمده؛ `data/batch_*.json`ها در
  `.gitignore`‌اند و در ریپو نیستند. پس پوششِ «به‌ازای عبارت»
  قابل‌ممیزی نیست و بازتولیدِ خروجی از روی ریپو ممکن نیست.
- **د۹ — سه کانکتورِ صفرخروجی** (جدولِ بند ۴): DOAJ و RePEC بدونِ
  پیامِ خطا صفر برمی‌گردانند (خطاها فقط با `log.debug` بلعیده
  می‌شوند) و SemanticScholar عملاً ۳۲ آیتم داده است؛ Springer
  بدونِ کلید ساکت است. در `master.py` هم هیچ گزارشی از «منبعِ
  صفرخروجی» در پایانِ اجرا نیست.
- **د۱۰ — ناسازگاریِ ساختاریِ دسته‌های عملی با API دانشگاهی**
  (بند ۰-۲): F01–F11 و H04–H08 عمدتاً اصطلاحاتِ practitioner و
  محصول‌اند؛ ۸۱ کوئریِ zero-hit تقریباً همه از این جنس‌اند
  (نمونه‌های واقعی: `Dalton mind over
  markets`، `BAMM bat action magnet move`، `TC2000 scanner`،
  `Heikin-Ashi smoothing modified OHLC`، `auto-deleveraging ADL`).
- **د۱۱ — `toobit.zip` نامرتبط.** یک باندلِ حسابرسیِ تو‌در‌تو از
  صرافیِ Toobit (ZIP حاویِ ZIP با ۳۹۳ فایلِ evidence از klineها و
  نتایجِ تست؛ هشِ داخلیِ `.sha256` با فایلِ بیرونی مطابق است:
  `27c2e4bc…`) با حجمِ ۷٬۵۶۸٬۱۵۰ بایت — ۱۳٪ کلِ ریپو — که هیچ
  نسبتی با دایرةالمعارف ندارد و بهتر است از ریپو خارج (مثلاً به
  ریپوی خودش) شود.
- **د۱۲ — زیرساختِ توسعه.** `requirements.txt`، تست، CI و README
  در ریشه نبودند؛ `preflight.py` (که خودش خوب و امن است) تنها
  `langdetect` را FAIL می‌داد چون dependency اعلام نشده بود.

## ۹) چه چیزی در همین نوبت اعمال و آزموده شد

1. **`classifier.py` — دروازهٔ مرتبط‌بودن:** ساقه‌های generic فقط با
   وجودِ بافتِ مالی/اقتصادی در عنوان/چکیده دسته می‌سازند؛ نشتِ
   آشکارِ زیست‌پزشکی/علومِ طبیعی بدونِ واژهٔ سختِ مالی حذف می‌شود؛
   `source_category` رأی است نه انتسابِ خودکار؛ غلطِ `bownian`
   اصلاح شد؛ الگوهای مرده/گمراه‌کنندهٔ F03 (`distribution/spring`
   تنها) حذف و الگوهای A05 (`heteroskedastic/autocorrelat/
   econometric/engle/granger/johansen`) تقویت شدند. اثرِ تجربی:
   بندِ ۷.
2. **`utils.py`:** import هرگز به‌خاطرِ نبودِ پوشهٔ لاگ کرش نمی‌کند
   (با `HOME` تازه آزموده شد)؛ `deduplicate` با عنوانِ کامل کار
   می‌کند؛ `get_access_level` روی هاستِ واقعی (suffix match)
   کار می‌کند؛ توابعِ دروازهٔ `finance_context/hard_finance/
   offtopic_leak` برای استفادهٔ مشترکِ طبقه‌بند و کانکتورها اضافه
   شدند.
3. **`api_europepmc.py` و `api_arxiv.py`:** پس‌فیلترِ نشتِ off-topic
   در خودِ کانکتور، پیش از آن‌که آیتم واردِ batch شود.
4. **`merge.py`/`merge_light.py`:** چکیده به `classify()` پاس داده
   می‌شود؛ در `merge_light` مسیرها از `config.py` می‌آیند و
   `/sdcard` best-effort شد و کلیدِ dedupِ ۸۰-کاراکتری حذف شد.
5. **کانکتورِ جدیدِ `api_wikipedia.py`:** برای هر عبارتِ
   تاکسونومی، مقالهٔ دایرةالمعارفیِ canonical را از MediaWiki API
   می‌گیرد (کلید لازم نیست) — این تنها راهِ مقیاس‌پذیر برای
   دسته‌های F/H است.
6. **کانکتورِ جدیدِ `api_github.py` + اجرای زنده:** در این محیط
   GitHub در دسترس بود؛ `expand_github.py` با API واقعی اجرا شد و
   **۱۸۹ ریپوی یکتایِ زنده در ۱۳ دسته** در
   `output/expansion/GITHUB_LINKS.md` نشست (از جمله
   `QuantConnect/Lean`، `mementum/backtrader`، `polakowo/vectorbt`،
   `ccxt/ccxt`، `quickfix/quickfix` با ستاره‌های واقعی).
7. **`output/CURATED_LINKS.md`:** لینک‌های گزیدهٔ دستیِ راستی‌آزمایی‌شده
   (Wikipedia، مشخصاتِ رسمیِ NASDAQ ITCH/MoldUDP، داکِ MQL/Pine،
   QuantLib/TA-Lib و…) برای دسته‌های ضعیف، با درجه‌بندیِ اطمینانِ
   A/B و ذکرِ صریحِ خلأِ ICT (هیچ منبعِ canonicalای ندارد؛ نباید
   جعل شود).
8. **`audit_coverage.py`:** سنجهٔ دائمیِ پوشش (همین پیوست‌ها را
   تولید می‌کند؛ stdlib-only، بدونِ شبکه).
9. **`tests/test_pipeline.py` (۱۸ تست) + `requirements.txt` +
   `README.md` ریشه:** همهٔ تست‌ها سبز اجرا شدند
   (`python3 -m unittest discover -s tests -v` → OK).
   `preflight.py` هم اجرا شد (به‌جز `langdetect` نصب‌نشده در این
   محیط — که اکنون در requirements اعلام شده — بقیه PASS/WARN).

## ۱۰) محدودیت‌های صادقانهٔ این محیط (چرا بازتولیدِ کامل همین‌جا نشد)

- خروجیِ شبکهٔ bash در این sandbox فقط به `github.com`،
  `api.github.com`، `registry.npmjs.org`، `pypi.org` محدود است؛
  درخواست به Crossref/OpenAlex/arXiv از bash پاسخِ `000` داد
  (آزموده شد). پس اجرای `master.py --api crossref|openalex|arxiv|…`
  و بازساختنِ ۱۷۷ هزار آیتم اینجا ممکن نیست — کدِ آن آماده است و
  روی ماشینِ آزاد اجرا می‌شود.
- هیچ کلیدِ APIای در محیط نیست (`preflight`: یک provider
  configured، ده‌تای دیگر بدونِ کلید)؛ CORE/Springer/
  SemanticScholar بدونِ کلید عملاً صفر/ناچیزند.
- گواهیِ SSLِ پروکسیِ sandbox در certifi پایتون نبود
  (`CERTIFICATE_VERIFY_FAILED` برای GitHub) و فقط برای اجرای
  محلیِ expansion با `REQUESTS_CA_BUNDLE=/etc/ssl/certs/...`
  دور زده شد؛ این ترفند مخصوصِ همین محیط است و در کدِ ریپو
  نیامده است.

## ۱۱) نقشهٔ راهِ تکمیل تا ادعای «تقریباً برای همه»

- **فاز ۰ — اندازه‌پذیری (الزامِ پیش از هر ادعا):** در `merge.py`
  ستون‌های `Query` و `SrcCat` (و در دادهٔ میانی، کلیدِ
  `category::query`) حفظ شود؛ `audit_coverage.py` از provenanceِ
  واقعی، پوششِ دقیقِ هر ۱٬۶۶۱ عبارت را بدهد (نه proxyِ عنوانی).
  یک مسیرِ تولیدِ canonical انتخاب شود و قالبِ ۱۲ ستونهٔ
  `md_builder` با truncationِ حداقلی (عنوانِ کامل، نویسنده تا
  سقفِ خوانا) مبنا قرار گیرد.
- **فاز ۱ — بازتولیدِ پاک:** اجرای کاملِ ۱۱ منبع
  (۹ قدیم + Wikipedia + GitHub) روی ۱٬۶۶۱ کوئری با دروازهٔ جدید؛
  کلیدهای CORE/SemanticScholar/Springer تهیه شود؛ برای DOAJ
  نسخهٔ API و برای RePEC جایگزینِ واقعی (مثلاً IDEAS/RePEc
  OAI یا Crossref با فیلترِ subject) تعیین و خطاهای صفرخروجی
  loud شوند. خروجیِ موردِ انتظار: سقوطِ آیتم‌های یکتا به مرتبهٔ
  ~۱۰۰–۱۳۰ هزار ولی با نرخِ مرتبط‌بودنِ بالای ۸۵٪ عنوانی.
- **فاز ۲ — منابعِ نهادی و صنعتیِ دسته‌به‌دسته:** مشخصاتِ
  بورس‌ها (NASDAQ ITCH/Ouch، CME MDP/SBE، Eurex EOBI)، استانداردِ
  FIX، اسنادِ ناشرانِ مرکزی (BIS/IMF/ECB/Fed/SEC/CFTC/ESMA/FCA —
  دامنه‌هایشان از هم‌اکنون در `OPEN_DOMAINS` هست، فقط کانکتورِ
  جست‌وجویشان لازم است)، اسنادِ فروشندگان (Bloomberg/Refinitiv
  API docs)، و منابعِ آموزشیِ رسمیِ سبک‌ها. برای F04/ICT خلأِ
  canonical پذیرفته و با چند لایهٔ vendor پوشش داده شود، نه با
  ادعای یک منبعِ واحد.
- **فاز ۳ — راستی‌آزماییِ لینک‌ها:** نمونه‌برداریِ HEAD/GET روی
  TTLهای DOI و URLهای ناشران، ثبتِ وضعیتِ 200/404/paywall، و
  جایگزینیِ لینک‌های مرده با DOI/arXiv mirror. امروز هیچ تضمینی
  از زنده‌بودنِ ۱۷۶٬۸۱۳ URL در دست نیست (در این sandbox قابلِ
  آزمودنِ انبوه نبود).
- **فاز ۴ — انتشار و نگهداری:** README ریشه (انجام شد)، CI برای
  تست‌ها، اجرای دوره‌ایِ فاز ۱–۳ با گزارشِ diff پوشش، و تصمیم
  دربارهٔ `toobit.zip` (خارج‌کردن از ریپو) و `merge_light.py`
  (حذف یا نگهداریِ صریحِ legacy).

## پیوستِ الف) موجودیِ بایت‌به‌بایتِ ۷۴ فایلِ کامیتِ مبنا

| بایت | SHA-256[:12] | رمزگذاری | خطوط | مسیر |
|---:|---|---|---:|---|
| 61 | afea619d95f5 | UTF-8 | 6 | `.gitignore` |
| 2,905 | 4cf7af0e06b3 | UTF-8 | 68 | `api_arxiv.py` |
| 2,849 | 66cae1b94f8b | UTF-8 | 68 | `api_core.py` |
| 2,342 | bf460155ce4f | UTF-8 | 54 | `api_crossref.py` |
| 2,716 | d989aa19ba2f | UTF-8 | 68 | `api_doaj.py` |
| 2,343 | 47d05b26c734 | UTF-8 | 55 | `api_europepmc.py` |
| 2,880 | f4f4da24029d | UTF-8 | 63 | `api_openalex.py` |
| 2,202 | ced167ff64c1 | UTF-8 | 52 | `api_repec.py` |
| 2,231 | b275fe78b7e7 | UTF-8 | 53 | `api_semanticscholar.py` |
| 2,791 | 96590f0d1819 | UTF-8 | 74 | `api_springer.py` |
| 20,036 | ae5a4e275b86 | UTF-8 | 481 | `classifier.py` |
| 76,795 | 754a2703b52f | UTF-8 | 1,936 | `config.py` |
| 2,105 | afad9709f16b | UTF-8 | 59 | `git_sync.py` |
| 4,830 | 543dc2a093c4 | UTF-8 | 152 | `master.py` |
| 19,292 | 459357cc07dc | UTF-8 | 428 | `md_builder.py` |
| 3,849 | 4e77be8419d6 | UTF-8 | 92 | `merge.py` |
| 12,275 | eee7d511fdd2 | UTF-8 | 297 | `merge_light.py` |
| 5,222 | 543225eb65a9 | UTF-8 | 55 | `output/INDEX.md` |
| 822 | e78569883be0 | UTF-8 | 29 | `output/README.md` |
| 2,508 | bcaf16224036 | UTF-8 | 68 | `output/STATISTICS.md` |
| 2,582,644 | 2a7ee4ec89fd | UTF-8 | 11,910 | `output/categories/A01_Optimization.md` |
| 1,739,692 | 2acdd64c9800 | UTF-8 | 8,225 | `output/categories/A02_Simulation.md` |
| 3,765,125 | 2d76ae5521d0 | UTF-8 | 17,310 | `output/categories/A03_Prediction_Forecasting.md` |
| 1,612,476 | b9d32163603c | UTF-8 | 7,808 | `output/categories/A04_Backtesting_Validation.md` |
| 3,408,076 | 7c65075a3fca | UTF-8 | 16,174 | `output/categories/A05_Probability_Statistics_Econometrics.md` |
| 2,275,193 | 8d41742516fa | UTF-8 | 10,413 | `output/categories/B01_Machine_Learning_Finance.md` |
| 1,349,543 | f16bc5b8a2e5 | UTF-8 | 6,187 | `output/categories/B02_Deep_Learning_Neural_Networks.md` |
| 1,075,984 | 99705f497dc8 | UTF-8 | 5,020 | `output/categories/B03_Reinforcement_Learning_Control.md` |
| 1,390,498 | 7b5fb8c80305 | UTF-8 | 6,489 | `output/categories/B04_NLP_Sentiment_Alternative_Data.md` |
| 1,164,641 | 55f02fd75c41 | UTF-8 | 5,657 | `output/categories/C01_Market_Microstructure_LOB.md` |
| 1,287,571 | 2a7b1fe3a594 | UTF-8 | 6,277 | `output/categories/C02_Liquidity_OrderFlow_Informed.md` |
| 893,411 | 075c27ab9e4f | UTF-8 | 4,318 | `output/categories/C03_Market_Impact_Execution.md` |
| 999,880 | 5c701c386651 | UTF-8 | 4,740 | `output/categories/C04_HFT_MarketMaking.md` |
| 907,935 | 1b93c7510a0d | UTF-8 | 4,355 | `output/categories/C05_Algorithmic_Systematic_Trading.md` |
| 947,387 | 3e03af121a1f | UTF-8 | 4,673 | `output/categories/C06_Trade_Lifecycle_Clearing.md` |
| 931,694 | 6aa02df3554c | UTF-8 | 4,552 | `output/categories/C07_Market_Participation_Modes.md` |
| 984,566 | 3fadab1a7c8b | UTF-8 | 4,635 | `output/categories/D01_Portfolio_Construction_Optimization.md` |
| 1,008,374 | a6c105ce8d9d | UTF-8 | 4,797 | `output/categories/D02_Covariance_Factor_Models.md` |
| 1,125,272 | 29d179d52af4 | UTF-8 | 5,418 | `output/categories/D03_Risk_Management_Tail_Stress.md` |
| 812,873 | e0955b6fbb20 | UTF-8 | 3,869 | `output/categories/D04_Position_Sizing_Kelly_Capital.md` |
| 1,131,887 | a17a8aec9f03 | UTF-8 | 5,557 | `output/categories/D05_Factor_Investing_Alpha_Anomalies.md` |
| 645,058 | c620273c0185 | UTF-8 | 3,227 | `output/categories/D06_Performance_Measurement_Attribution.md` |
| 607,559 | 1327b2e5fb0c | UTF-8 | 3,079 | `output/categories/D07_Trading_Journal_Development.md` |
| 781,928 | 2e8978968992 | UTF-8 | 3,963 | `output/categories/E01_Derivatives_Options_Volatility.md` |
| 939,658 | c7c4c8e3f4a4 | UTF-8 | 4,791 | `output/categories/E02_Fixed_Income_Rates_Credit.md` |
| 931,509 | 72393fb9bdf3 | UTF-8 | 4,677 | `output/categories/E03_Forex_Commodities_CrossAsset.md` |
| 671,092 | 7a8752596711 | UTF-8 | 3,420 | `output/categories/E04_Stochastic_Calculus_MathFinance.md` |
| 650,639 | aebe904214e0 | UTF-8 | 3,264 | `output/categories/E05_Statistical_Arbitrage_RelativeValue.md` |
| 623,388 | 414531f1d24c | UTF-8 | 3,234 | `output/categories/F01_MarketProfile_AuctionTheory.md` |
| 549,203 | 789655774adf | UTF-8 | 2,800 | `output/categories/F02_OrderFlow_Footprint_Tape.md` |
| 975,913 | 41ab17458431 | UTF-8 | 4,907 | `output/categories/F03_Wyckoff_VSA.md` |
| 539,592 | 8d1e51d18f3f | UTF-8 | 2,798 | `output/categories/F04_SmartMoney_ICT.md` |
| 566,214 | c3817b5f75db | UTF-8 | 3,010 | `output/categories/F05_Technical_Analysis_ChartPatterns.md` |
| 401,294 | eddc73be67c9 | UTF-8 | 2,092 | `output/categories/F06_Harmonic_ElliottWave.md` |
| 417,801 | aaecb3a5fcb5 | UTF-8 | 2,193 | `output/categories/F07_Specialized_Trading_Schools.md` |
| 544,560 | 565b97cce3fd | UTF-8 | 2,780 | `output/categories/F08_EventDriven_News_Trading.md` |
| 490,280 | 1dbb59ccf476 | UTF-8 | 2,461 | `output/categories/F09_Trading_Styles_Timeframes.md` |
| 417,097 | e0f940d4b3eb | UTF-8 | 2,166 | `output/categories/F10_Chart_Types_Visualization.md` |
| 462,234 | b704097ac1f4 | UTF-8 | 2,359 | `output/categories/F11_Market_Scanning_Screening.md` |
| 662,513 | 84bacf9f8c22 | UTF-8 | 3,281 | `output/categories/G01_Fundamental_Analysis_Valuation.md` |
| 662,993 | a963bbaa15be | UTF-8 | 3,420 | `output/categories/G02_Macro_Intermarket_CentralBanking.md` |
| 525,058 | c7150ceded0a | UTF-8 | 2,622 | `output/categories/G03_Behavioral_Finance_Decision.md` |
| 802,795 | 667bbb8f74d9 | UTF-8 | 3,868 | `output/categories/H01_Crypto_DeFi_OnChain.md` |
| 609,981 | b69cf00c523f | UTF-8 | 2,953 | `output/categories/H02_TradingSystems_Engineering.md` |
| 816,133 | 93cdd73216a8 | UTF-8 | 3,959 | `output/categories/H03_Regulation_Compliance_Integrity.md` |
| 390,030 | 21b84edf441a | UTF-8 | 1,986 | `output/categories/H04_PropFirm_Retail_Grid.md` |
| 468,371 | c477efd74e58 | UTF-8 | 2,378 | `output/categories/H05_MarketData_Feeds_Architecture.md` |
| 543,568 | e85f4662b26b | UTF-8 | 2,710 | `output/categories/H06_Exchange_Connectivity_API_OMS.md` |
| 570,055 | 8138a37183e0 | UTF-8 | 2,715 | `output/categories/H07_Network_Infrastructure_DataCenters.md` |
| 285,407 | 79e94eca461f | UTF-8 | 1,472 | `output/categories/H08_Trading_Platforms_Tools.md` |
| 5,766 | a6e4370ef2ae | UTF-8 | 152 | `preflight.py` |
| 648 | 96dd71c0dfb2 | UTF-8 | 27 | `setup_git.sh` |
| 7,568,150 | 954672f9c092 | BINARY | 27,560 | `toobit.zip` |
| 5,131 | 3ab2fe0fa70c | UTF-8 | 150 | `utils.py` |

## پیوستِ ب) کوئری‌های zero-hit ــ فهرستِ کامل

(منبع: `output/COVERAGE_AUDIT.md`، تولیدِ `audit_coverage.py`)

- `C01_Market_Microstructure_LOB` — microprice weighted mid fair value
- `C02_Liquidity_OrderFlow_Informed` — predatory trading Brunnermeier Pedersen
- `C03_Market_Impact_Execution` — Bershova Rakhlin metaorder empirical
- `C04_HFT_MarketMaking` — SIP delay arbitrage direct feed
- `C04_HFT_MarketMaking` — sub-penny arbitrage SEC Rule 612
- `C04_HFT_MarketMaking` — Budish Cramton Shim speed trading
- `C05_Algorithmic_Systematic_Trading` — order type taxonomy IOC FOK GTC
- `C07_Market_Participation_Modes` — funded account profit split drawdown
- `C07_Market_Participation_Modes` — ECN STP NDD broker model
- `D02_Covariance_Factor_Models` — Schäfer Strimmer analytical shrinkage
- `D02_Covariance_Factor_Models` — correlation matrix repair Rebonato Jackel
- `D04_Position_Sizing_Kelly_Capital` — Kelly 1956 new interpretation information
- `D04_Position_Sizing_Kelly_Capital` — fixed ratio sizing Ryan Jones
- `D05_Factor_Investing_Alpha_Anomalies` — replicating anomalies Hou Xue Zhang
- `D05_Factor_Investing_Alpha_Anomalies` — anomaly decay publication McLean Pontiff
- `D05_Factor_Investing_Alpha_Anomalies` — machine-learned factors Gu Kelly Xiu
- `D06_Performance_Measurement_Attribution` — probabilistic Sharpe ratio PSR Bailey
- `D06_Performance_Measurement_Attribution` — minimum track record length Bailey
- `D06_Performance_Measurement_Attribution` — Barras Scaillet Wermers fund alpha
- `E01_Derivatives_Options_Volatility` — vanna volga charm color speed
- `E02_Fixed_Income_Rates_Credit` — bear steepener bull flattener yield
- `F01_MarketProfile_AuctionTheory` — market profile TPO time price opportunity
- `F01_MarketProfile_AuctionTheory` — Dalton mind over markets profile
- `F01_MarketProfile_AuctionTheory` — Steidlmayer market profile trading
- `F01_MarketProfile_AuctionTheory` — developing value area DVAH DVAL
- `F01_MarketProfile_AuctionTheory` — volume profile VPOC HVN LVN
- `F01_MarketProfile_AuctionTheory` — session composite fixed range profile
- `F02_OrderFlow_Footprint_Tape` — footprint chart bid ask delta
- `F02_OrderFlow_Footprint_Tape` — pulling stacking DOM spoofing genuine
- `F02_OrderFlow_Footprint_Tape` — MarketDelta footprint originator
- `F03_Wyckoff_VSA` — spring shakeout phase C Wyckoff
- `F03_Wyckoff_VSA` — Wyckoff schematic trading
- `F04_SmartMoney_ICT` — equal highs lows EQH EQL pool
- `F04_SmartMoney_ICT` — inducement engineered liquidity IDM
- `F05_Technical_Analysis_ChartPatterns` — doji hammer hanging man shooting star
- `F06_Harmonic_ElliottWave` — BAMM bat action magnet move
- `F06_Harmonic_ElliottWave` — Fibonacci retracement 0.618 0.786 0.886
- `F06_Harmonic_ElliottWave` — Fibonacci extension 1.272 1.414 1.618
- `F06_Harmonic_ElliottWave` — Wave 3 never shortest Elliott rule
- `F06_Harmonic_ElliottWave` — NeoWave Glenn Neely retracement rules
- `F07_Specialized_Trading_Schools` — Gann fan angles 1x1 2x1 45 degree
- `F07_Specialized_Trading_Schools` — Ichimoku time theory Kihon Suchi
- `F07_Specialized_Trading_Schools` — failed to return FTR setup RTM
- `F07_Specialized_Trading_Schools` — fractal Williams five-bar pattern
- `F07_Specialized_Trading_Schools` — traders trick entry TTE anticipation
- `F09_Trading_Styles_Timeframes` — news scalping release trading
- `F10_Chart_Types_Visualization` — Heikin-Ashi smoothing modified OHLC
- `F10_Chart_Types_Visualization` — Renko chart brick size ATR
- `F10_Chart_Types_Visualization` — Kagi chart Yin Yang reversal
- `F10_Chart_Types_Visualization` — inverted scale yield bond chart
- `F10_Chart_Types_Visualization` — equity curve chart drawdown visualization
- `F11_Market_Scanning_Screening` — TradingView screener Pine Script
- `F11_Market_Scanning_Screening` — TC2000 scanner US equities
- `F11_Market_Scanning_Screening` — MarketSmith IBD scanner
- `F11_Market_Scanning_Screening` — Barchart commodity screener
- `G02_Macro_Intermarket_CentralBanking` — Non-Farm Payrolls GDP macro
- `G03_Behavioral_Finance_Decision` — pre-mortem decision journal trader
- `H01_Crypto_DeFi_OnChain` — auto-deleveraging ADL insurance fund
- `H02_TradingSystems_Engineering` — backtest live parity code path
- `H02_TradingSystems_Engineering` — ClickHouse QuestDB TimescaleDB
- `H03_Regulation_Compliance_Integrity` — Reg NMS Rule 611 order protection
- `H04_PropFirm_Retail_Grid` — prop firm trailing drawdown rules
- `H04_PropFirm_Retail_Grid` — tick scalping ban 30 seconds rule
- `H04_PropFirm_Retail_Grid` — high-water mark drawdown tracking
- `H04_PropFirm_Retail_Grid` — MQL4 MQL5 expert advisor MT4 MT5
- `H04_PropFirm_Retail_Grid` — CFD retail loss statistics ESMA
- `H04_PropFirm_Retail_Grid` — PAMM performance attribution
- `H05_MarketData_Feeds_Architecture` — SBE simple binary encoding format
- `H06_Exchange_Connectivity_API_OMS` — FIX NewOrderSingle ExecutionReport
- `H06_Exchange_Connectivity_API_OMS` — HMAC SHA256 signature API authentication
- `H06_Exchange_Connectivity_API_OMS` — ib_insync async wrapper
- `H06_Exchange_Connectivity_API_OMS` — sub-account API key permission
- `H07_Network_Infrastructure_DataCenters` — Equinix NY4 NY5 financial exchange
- `H07_Network_Infrastructure_DataCenters` — Equinix LD4 London CME Aurora
- `H08_Trading_Platforms_Tools` — cTrader cAlgo C# algorithmic
- `H08_Trading_Platforms_Tools` — NinjaTrader NinjaScript strategy
- `H08_Trading_Platforms_Tools` — Sierra Chart DOM footprint chart
- `H08_Trading_Platforms_Tools` — VectorBT vectorized backtesting
- `H08_Trading_Platforms_Tools` — Bookmap order book heatmap platform
- `H08_Trading_Platforms_Tools` — Jigsaw Trading DOM tape platform
- `H08_Trading_Platforms_Tools` — paperswithcode ML finance research

## پیوستِ ج) جدولِ کاملِ ۵۰ دسته

| Category | Rows | Unique URLs | Finance-title % | Src (top) | Access OPEN % | Title truncated (80c) % |
|---|---:|---:|---:|---|---:|---:|
| A01_Optimization | 11903 | 11901 | 30.1% | Cros:3341, Open:2834, Euro:2273 | 61.8% | 48.7% |
| A02_Simulation | 8218 | 8194 | 32.0% | Cros:2377, Open:1782, Euro:1568 | 58.7% | 41.4% |
| A03_Prediction_Forecasting | 17303 | 17273 | 40.1% | Cros:5306, Open:3958, Euro:3184 | 59.4% | 49.9% |
| A04_Backtesting_Validation | 7801 | 7785 | 27.3% | Cros:2229, Open:1788, Euro:1264 | 62.7% | 40.1% |
| A05_Probability_Statistics_Econometrics | 16167 | 16115 | 29.8% | Cros:4944, Open:3607, CORE:2789 | 59.3% | 43.4% |
| B01_Machine_Learning_Finance | 10406 | 10402 | 24.7% | Cros:2881, Open:2512, Euro:2007 | 64.3% | 50.0% |
| B02_Deep_Learning_Neural_Networks | 6180 | 6180 | 29.1% | Cros:1908, Open:1536, CORE:1199 | 61.7% | 48.7% |
| B03_Reinforcement_Learning_Control | 5013 | 5011 | 31.7% | Cros:1388, Open:1182, arXi:913 | 62.6% | 46.0% |
| B04_NLP_Sentiment_Alternative_Data | 6482 | 6479 | 26.2% | Cros:1775, Open:1519, Euro:1207 | 64.9% | 44.1% |
| C01_Market_Microstructure_LOB | 5650 | 5646 | 36.3% | Cros:1652, Open:1161, arXi:1009 | 60.6% | 36.1% |
| C02_Liquidity_OrderFlow_Informed | 6270 | 6255 | 50.0% | Cros:1964, Open:1419, arXi:1190 | 61.2% | 35.5% |
| C03_Market_Impact_Execution | 4311 | 4311 | 27.9% | Cros:1341, Open:933, arXi:793 | 61.1% | 38.0% |
| C04_HFT_MarketMaking | 4733 | 4732 | 36.0% | Cros:1609, Open:1066, arXi:955 | 61.3% | 37.5% |
| C05_Algorithmic_Systematic_Trading | 4348 | 4346 | 22.6% | Cros:1276, Open:1060, arXi:733 | 62.0% | 37.8% |
| C06_Trade_Lifecycle_Clearing | 4666 | 4665 | 30.1% | Cros:1248, Open:1066, arXi:982 | 66.0% | 34.4% |
| C07_Market_Participation_Modes | 4545 | 4543 | 35.7% | Cros:1269, Open:1100, arXi:811 | 65.9% | 35.4% |
| D01_Portfolio_Construction_Optimization | 4628 | 4628 | 54.8% | Cros:1437, Open:1236, Euro:705 | 58.1% | 41.8% |
| D02_Covariance_Factor_Models | 4790 | 4786 | 24.1% | Cros:1432, Open:982, arXi:866 | 59.0% | 43.2% |
| D03_Risk_Management_Tail_Stress | 5411 | 5410 | 40.1% | Cros:1854, Open:1386, CORE:803 | 57.0% | 38.9% |
| D04_Position_Sizing_Kelly_Capital | 3862 | 3861 | 17.2% | Cros:1116, Open:1072, Euro:581 | 61.8% | 38.4% |
| D05_Factor_Investing_Alpha_Anomalies | 5550 | 5544 | 33.9% | Cros:1957, arXi:1155, Open:1062 | 58.7% | 34.7% |
| D06_Performance_Measurement_Attribution | 3220 | 3219 | 18.3% | Cros:1189, arXi:655, CORE:642 | 56.7% | 40.0% |
| D07_Trading_Journal_Development | 3072 | 3062 | 15.2% | Cros:1136, Euro:689, CORE:687 | 57.0% | 40.1% |
| E01_Derivatives_Options_Volatility | 3956 | 3956 | 61.0% | Cros:1512, arXi:999, CORE:673 | 56.7% | 35.7% |
| E02_Fixed_Income_Rates_Credit | 4784 | 4784 | 54.9% | Cros:1833, arXi:1055, CORE:976 | 55.8% | 35.5% |
| E03_Forex_Commodities_CrossAsset | 4670 | 4666 | 48.6% | Cros:1854, arXi:882, CORE:870 | 54.3% | 38.4% |
| E04_Stochastic_Calculus_MathFinance | 3413 | 3402 | 14.5% | Cros:1268, arXi:892, CORE:660 | 57.1% | 34.0% |
| E05_Statistical_Arbitrage_RelativeValue | 3257 | 3255 | 42.0% | Cros:1248, arXi:683, CORE:652 | 54.1% | 38.4% |
| F01_MarketProfile_AuctionTheory | 3227 | 3223 | 11.1% | Cros:1226, CORE:757, arXi:704 | 55.4% | 37.9% |
| F02_OrderFlow_Footprint_Tape | 2793 | 2763 | 15.2% | Cros:1175, arXi:599, Euro:525 | 50.7% | 36.9% |
| F03_Wyckoff_VSA | 4900 | 4895 | 9.2% | Cros:1850, arXi:1039, CORE:918 | 54.9% | 40.4% |
| F04_SmartMoney_ICT | 2791 | 2783 | 16.6% | Cros:1075, arXi:822, CORE:581 | 57.0% | 32.0% |
| F05_Technical_Analysis_ChartPatterns | 3003 | 3000 | 12.2% | Cros:1220, CORE:827, arXi:492 | 52.4% | 31.4% |
| F06_Harmonic_ElliottWave | 2085 | 2083 | 4.4% | Cros:1163, CORE:549, Euro:328 | 37.4% | 34.3% |
| F07_Specialized_Trading_Schools | 2186 | 2184 | 6.3% | Cros:1127, CORE:589, Euro:305 | 43.8% | 34.5% |
| F08_EventDriven_News_Trading | 2773 | 2772 | 32.9% | Cros:1218, Euro:567, CORE:505 | 50.4% | 41.0% |
| F09_Trading_Styles_Timeframes | 2454 | 2453 | 28.4% | Cros:1144, Euro:602, arXi:568 | 45.0% | 41.2% |
| F10_Chart_Types_Visualization | 2159 | 2155 | 7.3% | Cros:1067, arXi:592, Euro:495 | 41.5% | 35.6% |
| F11_Market_Scanning_Screening | 2352 | 2352 | 14.2% | Cros:1125, arXi:776, Euro:447 | 43.9% | 36.5% |
| G01_Fundamental_Analysis_Valuation | 3274 | 3271 | 26.8% | Cros:1517, arXi:783, Euro:701 | 46.3% | 43.5% |
| G02_Macro_Intermarket_CentralBanking | 3413 | 3413 | 37.8% | Cros:1529, Euro:675, arXi:615 | 48.2% | 36.8% |
| G03_Behavioral_Finance_Decision | 2615 | 2611 | 18.8% | Cros:1277, Euro:705, arXi:552 | 41.0% | 41.3% |
| H01_Crypto_DeFi_OnChain | 3861 | 3860 | 49.1% | Cros:1651, arXi:1018, Euro:687 | 53.4% | 43.6% |
| H02_TradingSystems_Engineering | 2946 | 2945 | 15.2% | Cros:1522, arXi:727, Euro:570 | 44.4% | 37.8% |
| H03_Regulation_Compliance_Integrity | 3952 | 3950 | 24.1% | Cros:1676, Euro:1030, arXi:589 | 48.3% | 45.1% |
| H04_PropFirm_Retail_Grid | 1979 | 1979 | 13.5% | Cros:1044, arXi:500, Euro:376 | 41.5% | 35.7% |
| H05_MarketData_Feeds_Architecture | 2371 | 2371 | 17.3% | Cros:1301, arXi:558, Euro:435 | 37.9% | 37.6% |
| H06_Exchange_Connectivity_API_OMS | 2703 | 2703 | 9.2% | Cros:1274, arXi:840, Euro:587 | 47.8% | 35.6% |
| H07_Network_Infrastructure_DataCenters | 2708 | 2694 | 8.6% | Cros:1334, arXi:727, Euro:430 | 47.2% | 41.3% |
| H08_Trading_Platforms_Tools | 1465 | 1465 | 14.9% | Cros:982, arXi:409, Euro:72 | 32.4% | 30.6% |
