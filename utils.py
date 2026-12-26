import os, re, time, json, logging, threading, unicodedata
from urllib.parse import urlparse

# Log file lives next to the runtime home configured in config.py, but utils
# must stay importable before that directory exists (fresh checkout / CI).
# Create the parent directory lazily and never crash at import time.
_LOG_PATH = os.path.expanduser(
    os.getenv("TRADING_ENCYCLOPEDIA_LOG", "~/encyclopedia/run.log")
)
try:
    os.makedirs(os.path.dirname(_LOG_PATH), exist_ok=True)
    _handlers = [
        logging.FileHandler(_LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(),
    ]
except OSError:
    _handlers = [logging.StreamHandler()]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=_handlers,
    force=True,
)
log = logging.getLogger("encyclopedia")
cache_lock = threading.Lock()

def normalize(text):
    if not text: return ""
    text = str(text)
    text = re.sub(r"[-_\s]+", " ", text)
    text = text.lower().strip()
    return text

def is_english(text):
    if not text or len(text.strip()) < 5: return False
    text = str(text)
    latin = sum(1 for c in text if c.isalpha() and ord(c) < 256)
    total = sum(1 for c in text if c.isalpha())
    if total == 0: return False
    ratio = latin / total
    if ratio < 0.80: return False
    try:
        from langdetect import detect
        return detect(text[:300]) == "en"
    except:
        return ratio > 0.85

def is_valid_url(url):
    if not url or not isinstance(url, str): return False
    url = url.strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return False
    if len(url) < 15: return False
    if "." not in url[8:]: return False
    return True

def clean_title(text):
    if not text: return ""
    text = str(text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    text = text.replace("|", "-").replace("\n", " ")
    return text.strip()

def clean_authors(raw):
    if not raw: return "-"
    if isinstance(raw, str): return raw[:200]
    names = []
    for a in raw[:7]:
        if isinstance(a, dict):
            n = (a.get("name") or
                 (str(a.get("given","")) + " " + str(a.get("family",""))).strip() or
                 a.get("display_name","") or
                 a.get("creator",""))
        else:
            n = str(a)
        n = n.strip().replace("|","-")
        if n and n not in names: names.append(n)
    result = "; ".join(names)
    if len(raw) > 7: result += " et al."
    return result or "-"

def parse_pages(item):
    if not isinstance(item, dict): return "-"
    for key in ("page","pages"):
        val = str(item.get(key,"")).strip()
        if val and val != "None":
            if "-" in val:
                parts = val.split("-")
                try: return str(int(parts[-1]) - int(parts[0]) + 1)
                except: return val
            return val
    b = item.get("biblio") or {}
    fp, lp = str(b.get("first_page","")), str(b.get("last_page",""))
    if fp and lp and fp != "None" and lp != "None":
        try: return str(int(lp) - int(fp) + 1)
        except: return fp + "-" + lp
    return "-"

def _host_of(url):
    try:
        return (urlparse(str(url)).netloc or "").lower().split("@")[-1].split(":")[0]
    except Exception:
        return ""

def _host_matches(host, domains):
    # Suffix match on the real host (not substring anywhere in the URL, which
    # let e.g. "arxiv.org.evil.example" or a query string claim OPEN access).
    for d in domains:
        d = d.lower()
        if host == d or host.endswith("." + d):
            return True
    return False

def get_access_level(item):
    from config import OPEN_DOMAINS, PAYWALL_DOMAINS
    url = str(item.get("url","")).lower()
    oa  = item.get("open_access", False)
    if oa: return "OPEN"
    host = _host_of(url)
    if _host_matches(host, OPEN_DOMAINS): return "OPEN"
    if _host_matches(host, PAYWALL_DOMAINS): return "PARTIAL"
    # DOI links resolve to the publisher; without resolving we cannot know
    # the access level, so DOI URLs stay UNKNOWN unless flagged OA above.
    if item.get("unpaywall_pdf"): return "OPEN"
    return "UNKNOWN"

def deduplicate(items):
    seen_doi, seen_title, unique = set(), set(), []
    for item in items:
        doi = re.sub(r"https?://doi\.org/","", str(item.get("doi",""))).lower().strip()
        # Full normalized title (not an 80-char prefix): the old [:80] cut made
        # distinct long titles sharing an 80-char prefix collide and silently
        # drop legitimate items.
        title_norm = re.sub(r"\W+","", str(item.get("title","")).lower())
        if doi and doi in seen_doi: continue
        if title_norm and title_norm in seen_title: continue
        if doi: seen_doi.add(doi)
        if title_norm: seen_title.add(title_norm)
        unique.append(item)
    return unique

# ---------------------------------------------------------------
# Relevance gates (shared by classifier and API connectors)
# ---------------------------------------------------------------
# The 2026-10-15 corpus was built by fetching generic method words
# (prediction, simulation, optimization, distribution, ...) from sources
# with no subject filter (notably EuropePMC, whose collection is mainly
# biomedical). Highly-cited biology papers therefore flooded the output.
# These gates let a *generic method* match qualify a category only in a
# finance/economics context, and drop clear off-topic leakage outright.

FINANCE_CONTEXT_RE = re.compile(
    r"\b(trad\w*|financ\w*|stock\w*|market\w*|portfol\w*|equit\w*|bonds?|"
    r"options?|derivatives?|arbitrage|hedg\w*|liquidity|volatil\w*|yield|"
    r"credit|futures|perpetual swap|broker\w*|exchange|interest rate\w*|"
    r"monetary|fiscal|econometr\w*|asset pricing|capital market\w*|"
    r"crypto\w*|bitcoin|ethereum|order book|order flow|candlestick\w*|"
    r"ohlcv|vwap|twap|sharpe|kelly|markowitz|black.scholes|garch|"
    r"cointegrat\w*|time series|hurst|value at risk|expected shortfall)\b",
    re.IGNORECASE,
)

HARD_FINANCE_RE = re.compile(
    r"\b(trad\w*|financ\w*|stock\w*|portfol\w*|equit\w*|arbitrage|hedg\w*|"
    r"market microstructure|limit order book|order book|liquidity|"
    r"cryptocurrenc\w*|bitcoin|ethereum|derivatives?|candlestick\w*|"
    r"ohlcv|brokerage|securities|fixed income|yield curve|"
    r"technical analysis|fundamental analysis)\b",
    re.IGNORECASE,
)

# Strong signals that a title belongs to biomedicine / natural science
# leakage rather than trading, *unless* a hard-finance term is present.
OFFTOPIC_LEAK_RE = re.compile(
    r"\b(proteins?|genom\w*|transcriptom\w*|phylogen\w*|cancer|tumou?rs?|"
    r"carcinoma|metastasis|clinical|patients?|disease\w*|viruses|viral|"
    r"bacteri\w*|antibiotic\w*|pharmac\w*|drug\w*|vaccin\w*|"
    r"single.cell|rna|dna sequencing|gene expression|crispr|"
    r"ecolog\w*|species|climate change|weather forecast\w*|"
    r"neuroscience|brain|neurons?|mice|rats|zebrafish|"
    r"crystallograph\w*|molecular dynamics|quantum chemistry)\b",
    re.IGNORECASE,
)

def finance_context(text):
    return bool(text) and bool(FINANCE_CONTEXT_RE.search(str(text)))

def hard_finance(text):
    return bool(text) and bool(HARD_FINANCE_RE.search(str(text)))

def offtopic_leak(text):
    return bool(text) and bool(OFFTOPIC_LEAK_RE.search(str(text)))

def save_json(data, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

def load_json(path):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f: return json.load(f)
        except: pass
    return {}

def retry_get(session, url, params=None, headers=None, timeout=35, max_retries=4):
    from config import REQUEST_DELAY
    for attempt in range(max_retries):
        try:
            r = session.get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code == 200: return r
            if r.status_code == 429:
                wait = (2 ** attempt) * 5
                log.warning("Rate limit 429 — waiting " + str(wait) + "s")
                time.sleep(wait)
            elif r.status_code in (500,502,503,504):
                time.sleep(3 * (attempt+1))
            elif r.status_code == 404:
                return None
            else:
                log.debug("HTTP " + str(r.status_code) + " " + url[:60])
                return None
        except Exception as e:
            log.debug("Connection error attempt " + str(attempt+1) + ": " + str(e)[:50])
            time.sleep(2 * (attempt+1))
    return None

def progress_bar(done, total, width=35):
    pct = int(done / max(total,1) * width)
    bar = "#" * pct + "." * (width - pct)
    print("\r  [" + bar + "] " + str(done) + "/" + str(total), end="", flush=True)
    if done == total: print()
