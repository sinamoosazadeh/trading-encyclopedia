# اجرای فاز ۳ — زنده‌سنجی لینک‌ها (Link Liveness)

تاریخ اجرا: ۲۶ دسامبر ۲۰۲۶ (UTC) — روی شاخهٔ `arena/efdcf490-trading-encyclopedia`،
پس از کامیت فاز ۲ (`ce4e9ad`). مبنا: نقشهٔ راه `AUDIT_FA.md`، فاز ۳.

## ۱) ابزار ساخته‌شده: `link_checker.py`

- هدف‌ها را از بدنهٔ یکپارچهٔ فاز ۲ (`build_phase2.collect()`) می‌گیرد:
  هر URL یکتا همراه با اولین مبدأ مشاهده‌شده (cat/query/source).
- روش: `HEAD` اول، و در صورت 405/501 سقوط به `GET` جزئی؛ ریدایرکت‌ها دنبال
  می‌شوند؛ `final_url` و زمان پاسخ (ms) ثبت می‌شود؛ خروجی در کش JSONL
  قابل‌ازسرگیری (`output/phase3/link_cache.jsonl`) به‌صورت افزایشی append می‌شود.
- طبقه‌بندی وضعیت (تابع خالص `classify_status`/`classify_exception`، با تست واحد):
  - `LIVE` — کد نهایی 2xx/3xx
  - `DEAD` — فقط 404/410 (مدرک واقعی مرگ لینک)
  - `GATED` — 401/403 (دیوار پرداخت/ورود/ضدربات؛ وجود محتوا نه رد می‌شود نه اثبات)
  - `RATE_LIMITED` — 429؛ `SERVER_ERROR` — 5xx؛ `CLIENT_ERROR` — بقیهٔ 4xx
  - `REDIRECT_LOOP`، `TIMEOUT`، `UNREACHABLE`، `UNREACHABLE_SSL`، `INVALID`
- برای هر لینک مرده، پیشنهاد جایگزینی خودکار تولید می‌شود
  (`suggest`): برای GitHub بررسی از `api.github.com/repos/<owner>/<repo>`،
  برای DOI بررسی متادیتا در Crossref، برای arXiv کوئری Export API.
- گزارش نهایی: `output/phase3/LINK_REPORT.md` و آمار ماشینی `LINK_STATS.json`.
- اجرای زمان‌بندی‌شده/دستی در گیت‌هاب: `.github/workflows/link-check.yml`
  (هفتگی + `workflow_dispatch`، آرتیفکت ۹۰ روزه، بدون کامیت خودکار).

## ۲) اجرای کامل و نتایج عددی

اجرا: `link_checker.py --workers 24 --timeout 9` روی **هر ۱٬۴۵۵ URL یکتای بدنه**
(کش نهایی دقیقاً ۱٬۴۵۵ سطر دارد):

| وضعیت | تعداد | تفسیر |
|---|---:|---|
| LIVE | **۱٬۳۵۶** | پاسخ نهایی 2xx/3xx (همه روی میزبان github.com) |
| DEAD (404/410) | **۰** | هیچ لینک مردهٔ اثبات‌شده‌ای در کل بدنه نیست |
| GATED (401/403) | ۰ | — |
| RATE_LIMITED / SERVER_ERROR / CLIENT_ERROR | ۰ | — |
| UNREACHABLE_SSL | ۹۸ | خطای TLS/پروکسی sandbox برای میزبان‌های غیرمجاز egress |
| UNREACHABLE | ۱ | شکست اتصال |
| جمع | ۱٬۴۵۵ | |

## ۳) تفسیر صادقانهٔ ۹۹ مورد UNREACHABLE

- در همین sandbox، egress از bash فقط برای `github.com`/`api.github.com`
  باز است؛ برای doi.org/sec.gov/cme/nsader و غیره خروجی یا `000` است یا
  TLS پروکسی واسط نامعتبر برمی‌گردد (نمونهٔ واقعی از کش:
  `SSLError ... host='doi.org' ... /10.3386/w12939`). پس این ۹۹ مورد
  **حکم «مرده» ندارند**؛ فقط «در این محیط قابل داوری نیستند».
- راستی‌آزمایی کانال دوم (`fetch_page`) روی نمونه‌های تصادفی از همین
  گروه در همین دور: صفحهٔ SEC Rule 15c3-5 و PDF CME SPAN Methodology
  هر دو **زنده و کامل** دریافت شدند — یعنی دست‌کم آن دو URL حتماً زنده‌اند
  و خطای bash صرفاً محدودیت محیط بوده است. (یک تلاش برای Wikipedia
  خطای 500 گذرای خود کانال را داد و داوری نشد.)
- حکم قطعی برای ۹۹ مورد با اجرای `python3 link_checker.py --recheck`
  روی اینترنت آزاد (یا Action هفتگی) به دست می‌آید؛ ابزار و طبقه‌بندی
  آماده‌اند و کش قبلی دست‌نخورده می‌ماند.

## ۴) آزمون‌ها و بازتولید

- `tests/test_link_checker.py` — ۱۰ تست (طبقه‌بندی کدها، استثناها، پیشنهاد جایگزین).
  در مسیر ساخت، دو باگ واقعی پیدا و اصلاح شد: نام تایپ `TimeoutError`
  رسمیت نداشت و پارس مسیر GitHub در `suggest` یک جزء جلوتر بود.
- مجموع تست‌های پروژه پس از فاز ۳: **۳۸ تست OK** (۲۸ قبلی + ۱۰ جدید).
- بازاجرا بدون `--recheck` کش موجود را دوباره‌چِک نمی‌کند (idempotent)؛
  `--report-only` گزارش را از کش بازسازی می‌کند.

## ۵) خروجی‌های فاز ۳ در ریپو

- `link_checker.py` (ابزار)، `output/phase3/link_cache.jsonl` (۱٬۴۵۵ رکورد)،
  `output/phase3/LINK_REPORT.md`، `output/phase3/LINK_STATS.json`،
  تست‌ها، و گردش‌کار هفتگی لینک‌چک.
