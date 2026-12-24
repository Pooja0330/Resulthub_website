# GoResultHub checker: official exam notices, controlled alert delivery, and source health diagnostics.
# Scanner refresh validation: 2026-10-19 live-notification investigation.
# Fresh-scan trigger: keep the homepage feed backed by recent source checks, not only browser polling.

import os
import re
import sys
import json
import time
import unicodedata
import hashlib
import random
import threading
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, urljoin, parse_qsl, urlencode, urlunparse, quote_plus
from concurrent.futures import ThreadPoolExecutor, as_completed, Future
from concurrent.futures import TimeoutError as FuturesTimeoutError

import requests
import certifi
from xml.sax.saxutils import escape as xml_escape
import feedparser
from bs4 import BeautifulSoup

# Rules for what does not belong on an exam site (checker/quality.py).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from quality import is_non_exam_notice  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOKEN = os.getenv("TG_TOKEN", "").strip()
ADMIN = os.getenv("TG_ADMIN", "").strip()
CHANNEL = os.getenv("TG_CHANNEL", "").strip()
TG_RATE_LIMITED = False

TIMEOUT = max(5, min(int(os.getenv("SOURCE_TIMEOUT_SECONDS", "20")), 30))
# Use moderate concurrency to reduce rate-limits and connection resets across government portals.
WORKERS = max(1, min(int(os.getenv("SOURCE_WORKERS", "12")), 16))
CHECKER_VERSION = "2026-11-30-source-recovery-v1"
# Circuit breaker: sources that keep failing (many Indian government sites block
# or time out requests from GitHub's overseas servers) are parked and retried only
# every PARK_RETRY_HOURS. Without this, ~130 dead sources each burn 40-60s of
# timeouts and make every scan 3-4x slower, which delays NEW notices on the site.
PARK_AFTER_FAILURES = max(1, int(os.getenv("PARK_AFTER_FAILURES", "3")))
PARK_RETRY_HOURS = max(1, int(os.getenv("PARK_RETRY_HOURS", "2")))
# Hard wall-clock budget for the source sweep (0 = no limit). When it runs out,
# sources still loading are recorded as failed for this run, so the scan always
# finishes, saves its results and publishes them before the job time limit.
SCAN_TIME_BUDGET_SECONDS = max(0, int(os.getenv("SCAN_TIME_BUDGET_SECONDS", "0") or 0))
# GitHub's overseas servers cannot reach many Indian portals that the India
# scanner (a laptop) can. With this set, a source that keeps failing for THIS
# scanner is parked even if the India scanner reached it recently.
PARK_IGNORE_REMOTE_OK = os.getenv("PARK_IGNORE_REMOTE_OK", "0").strip() == "1"


def completed_within_budget(jobs, budget_seconds):
    """Yield futures as they finish; after the budget, yield timed-out stand-ins."""
    if not budget_seconds:
        yield from as_completed(jobs)
        return
    done = set()
    try:
        for future in as_completed(jobs, timeout=budget_seconds):
            done.add(future)
            yield future
    except FuturesTimeoutError:
        late = [f for f in list(jobs) if f not in done]
        print(f"Scan time budget of {budget_seconds}s reached; "
              f"{len(late)} slow sources are recorded as failed for this run")
        for future in late:
            future.cancel()
            stand_in = Future()
            stand_in.set_exception(TimeoutError(
                f"scan time budget of {budget_seconds}s reached before this source answered"))
            jobs[stand_in] = jobs[future]
            yield stand_in
MAX_NEW_PER_SOURCE = max(1, min(int(os.getenv("MAX_NEW_PER_SOURCE", "20")), 20))
MAX_ARCHIVE_PER_SOURCE = max(20, min(int(os.getenv("MAX_ARCHIVE_PER_SOURCE", "250")), 500))
MAX_AGE_DAYS = 90

HOST_REQUESTS = {}
HOST_LAST_START = {}
HOST_REQUESTS_LOCK = threading.Lock()


def _request_with_host_limit(url, headers, timeout, verify):
    """Limit concurrent and burst requests to each official host."""
    host = (urlparse(url).hostname or "").lower()
    concurrency = max(1, min(int(os.getenv("SOURCE_HOST_CONCURRENCY", "2")), 4))
    interval = max(0.0, min(float(os.getenv("SOURCE_HOST_INTERVAL_SECONDS", "0.4")), 3.0))
    with HOST_REQUESTS_LOCK:
        gate = HOST_REQUESTS.setdefault(host, threading.BoundedSemaphore(concurrency))
    with gate:
        with HOST_REQUESTS_LOCK:
            now = time.monotonic()
            next_start = max(now, HOST_LAST_START.get(host, 0.0) + interval)
            HOST_LAST_START[host] = next_start
        if next_start > now:
            time.sleep(next_start - now)
        return requests.get(url, headers=headers or HEADERS, timeout=timeout,
                            allow_redirects=True, verify=verify)


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/rss+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,hi;q=0.7",
}

RULES = [
    ("result", re.compile(
        r"\b(result|results|scorecards?|score cards?|marks list|rank list|rank card)\b", re.I)),
    ("merit_list", re.compile(
        r"\b(merit list|final selection|selected candidates|qualified candidates|"
        r"provisional selection|selection list|final panel|allotment list|"
        r"provisional panel|shortlisted candidates|shortlisting of candidates|shortlisting candidates|"
        r"identity verification|document verification|verification of documents|"
        r"first round of tentative allocation|tentative allocation|"
        r"physical standard test|physical efficiency test|skill test|medical examination)\b", re.I)),
    ("cutoff", re.compile(
        r"\b(cut.?off marks?|qualifying marks?)\b", re.I)),
    ("admit_card", re.compile(
        r"\b(admit cards?|hall tickets?|call letters?|admission certificates?|"
        r"exam city intimation|city of examination|city intimation slip|download your admit card)\b", re.I)),
    ("answer_key", re.compile(
        r"\b(answer keys?|response sheets?|response sheet(?:s|\(s\))?|tentative answer keys?|objection tracker|challenge answer key)\b", re.I)),
    ("exam_schedule", re.compile(
        r"\b(exam date|examination date|exam schedule|examination schedule|"
        r"date sheet|exam calendar|exam postponement|exam rescheduled|"
        r"examination postponed|examination rescheduled|interview schedule|"
        r"written examination schedule|revised exam date|pre-examination training|pre examination training)\b", re.I)),
    ("scholarship", re.compile(
        r"\b(scholarships?|fellowships?|stipends?|student financial assistance|"
        r"national talent scholarship|post.?matric scholarship|pre.?matric scholarship)\b", re.I)),
    ("notification", re.compile(
        r"\b(exam notification|examination notification|recruitment notification|"
        r"recruitment advertisement|vacancy notification|information bulletin|"
        r"application dates|registration opens|apply online|online application|"
        r"application notice|applications invited|invites applications|"
        r"invited applications|application invited|inviting online application|"
        r"recruitment of|recruitment to|recruitment for|recruitment drive|"
        r"recruitment process|notification for recruitment|advertisement no\.?|"
        r"advertisement for|advertisement dated|recruitment notice|"
        r"vacancies for|vacancy for|tentative vacancies|last date to apply|application deadline|"
        r"corrigendum|addendum|extension of last date|revised vacancy|"
        r"additional vacancies|selection process for|selection list for recruitment|"
        r"preliminary examination|prelims examination|main examination|mains examination|"
        r"preliminary test|preliminary exam|mains exam|main written examination|"
        r"public notice|important notice|notice regarding|exam notice|examination notice|"
        r"admission notice|admission schedule|counselling schedule|counseling schedule|"
        r"application correction|correction window|registration extension|"
        r"exam-related circular|examination circular|"
        r"civil services \(preliminary\)|civil services \(main\)|state services \(preliminary\)|"
        r"state services \(main\))\b", re.I)),
]


SKIP = re.compile(
    r"\b(tender|quotation|procurement|request for proposal|request for quotation|"
    r"expression of interest|vendor registration|agency appointment|"
    r"public relations|social media agency|media agency|privacy policy|"
    r"photo gallery|annual report|media advisory|holiday list|meeting notice|"
    r"investor presentation|corporate announcement|"
    r"conference|workshop|symposium|seminar|research proposal|research grant|"
    r"inter college migration|inter-college migration|printing and supply|"
    r"purchase of books|faculty research programme|faculty research program|"
    r"glow dental clinic|sports meet|cultural fest|cultural festival|"
    r"skip to content|accessibility statement|accessibilitystatement|screen reader access|"
    r"about us|main functions|press information bureau|site map|contact us|quick links|"
    r"terms of use|feedback|login|log in|register|search|help|results 360 news|indiaresults blog|"
    r"accessibility options|skip navigation|back to top|rti|policy information|rti officers|case decisions|"
    r"research project|sponsored project|project staff|project assistant|project fellow|"
    r"families in transition|ice hockey association|sports association|tournament fixtures)\b", re.I
)

NAV_TITLE = re.compile(
    r"^(home|result|results|recruitment|careers?|advertisements?|"
    r"notifications?|notices?|latest news|read more|click here|"
    r"view all|view more|recruitment calendar|stages of recruitment|"
    r"reporting vacancies|detailed advertisement|call letters?|admit cards?|"
    r"answer keys?|cut.?off marks?|current openings|recruitment results|"
    r"recruitment archives|latest updates|date sheet|examination notice board|"
    r"results?\s*(?:&|and)\s*statistics|current vacancies|vacancies|"
    r"summer placements|research internship|scholarships|post based rosters|rosters?)$", re.I
)


def path(name):
    return ROOT / name


def load_json(name, default):
    try:
        with path(name).open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(name, value):
    target = path(name)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    # The public exam feed can contain thousands of records. Keep that
    # frequently downloaded browser payload compact so mobile browsers do not
    # have to parse/render megabytes of whitespace on every refresh.
    if name in {"site/data/results.json", "site/results.json"}:
        serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    else:
        serialized = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    temporary.write_text(serialized, encoding="utf-8")
    os.replace(temporary, target)


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def extract_notice_date(text):
    """Return a date only when the official listing labels it as a notice/upload date."""
    value = " ".join(str(text or "").split())
    date_pattern = (
        r"(\d{1,2}[./-]\d{1,2}[./-]\d{4}|"
        r"[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|"
        r"\d{1,2}\s+[A-Za-z]{3,9},?\s+\d{4})"
    )
    match = re.search(
        r"\b(?:date of upload|upload date|notice date|notification date|"
        r"published on|posted on|updated on|uploaded on|issued on|dated)\s*[:\-]?\s*"
        + date_pattern, value, re.I,
    )
    if not match:
        return ""
    raw = match.group(1).strip()
    for fmt in (
        "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%m/%d/%Y", "%m-%d-%Y",
        "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y",
        "%d %b %Y", "%d %B %Y", "%d %b, %Y", "%d %B, %Y",
    ):
        try:
            return datetime.strptime(raw, fmt).strftime("%d %b %Y")
        except ValueError:
            continue
    return raw


def exam_year_from_title(title):
    """Return a year only when explicitly present in the notice title."""
    match = re.search(r"\b(20\d{2})\b", str(title or ""))
    return match.group(1) if match else ""


def format_notice_date(value):
    """Normalize a known source date; never substitute today's date."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    for fmt in (
        "%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
        "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y",
        "%d %b, %Y", "%d %B, %Y",
    ):
        try:
            return datetime.strptime(raw, fmt).strftime("%d %b %Y")
        except ValueError:
            continue
    try:
        from email.utils import parsedate_to_datetime
        parsed = parsedate_to_datetime(raw)
        return parsed.strftime("%d %b %Y") if parsed else ""
    except (TypeError, ValueError, OverflowError):
        return ""


def host_allowed(url, hosts):
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host:
            return False
        if isinstance(hosts, str):
            hosts = [hosts]
        return any(
            host == str(h).lower()
            or host.endswith("." + str(h).lower())
            for h in hosts if h
        )
    except Exception:
        return False


def classify(title):
    if (
        not title
        or SKIP.search(title)
        or NAV_TITLE.fullmatch(title.strip())
        or is_navigation_noise_title(title)
    ):
        return None
    for category, pattern in RULES:
        if pattern.search(title):
            return category
    return None


def classify_source_title(title, source):
    """Classify normal exam notices; optionally index every entry from an official news feed."""
    category = classify(title)
    # University homepages contain many non-exam items. Only keep academic/exam
    # notices from university registries.
    if source.get("exam_category") == "University Results" and not re.search(
        r"\b(result|results|scorecard|marksheet|mark sheet|merit list|admission|admissions|"
        r"entrance|counselling|counseling|examination|exam|semester|hall ticket|admit card|"
        r"answer key|date sheet|time table|timetable|back paper|revaluation|supplementary)\b",
        str(title or ""), re.I
    ):
        return None
    # SBI's current-openings landing page exposes generic action links as
    # separate scraped titles. Keep them only when a post/recruitment is named.
    if re.match(r"^\s*(?:download advertisement|apply online)\b", str(title or ""), re.I) and not re.search(
        r"\b(post|officer|clerk|assistant|manager|engineer|probationary|junior associate|"
        r"recruitment|vacanc(?:y|ies)|advertisement no)\b", str(title or ""), re.I
    ):
        return None
    # Broad press-release feeds may index genuine announcements that do not
    # match exam-specific keywords, but never promote navigation/accessibility
    # links into notifications.
    if (
        source.get("include_all_items", False)
        and title
        and not SKIP.search(title)
        and not NAV_TITLE.fullmatch(title.strip())
    ):
        return category or "notification"
    return category


def infer_exam_category(title="", source_name="", source_id="", state=""):
    """Map notices to stable website filters instead of source-name labels."""
    text_value = " ".join(str(v or "") for v in (source_id, source_name, title, state)).lower()
    source = str(source_id or "").lower()
    name = str(source_name or "").lower()
    if source.startswith(("rrb-", "rrc-", "rrcb")) or "railway recruitment" in name or re.search(r"\b(rrb|rrc|ntpc|group d|assistant loco pilot|alp)\b", text_value):
        return "Railways"
    if source in {"ibps", "ibps-recent-updates", "ibps-po-mt", "sbi-careers", "sbi-current-openings", "sbi-recruitment-results", "rbi-opportunities"} or re.search(r"\b(ibps|state bank of india|sbi careers|reserve bank of india|rbi|banking|lic|insurance regulatory|niacl|uiic|pfrda)\b", text_value):
        return "Banking"
    if source.startswith("ssc") or "staff selection commission" in name or re.search(r"\bssc (cgl|chsl|mts|gd|stenographer)\b", text_value):
        return "SSC / Central Recruitment"
    if source.startswith("upsc") or "union public service commission" in name or re.search(r"\bupsc\b", text_value):
        return "UPSC / Central Recruitment"
    # Split high-demand exam families and preliminary/main stages.
    if re.search(r"\bjee\s*advanced\b", text_value) or source.startswith("jeeadv"):
        return "JEE Advanced"
    if re.search(r"\bjee\s*(main|mains)\b", text_value) or source.startswith("jeemain"):
        return "JEE Main"
    if re.search(r"\bneet\s*(pg|post.?graduate)\b", text_value) or source.startswith("neet-pg"):
        return "NEET PG"
    if re.search(r"\bneet\s*(ug|under.?graduate)\b", text_value) or source == "neet":
        return "NEET UG"
    if ("upsc" in text_value or source.startswith("upsc")) and re.search(r"\b(main|mains)\b", text_value):
        return "UPSC Mains"
    if ("upsc" in text_value or source.startswith("upsc")) and re.search(r"\b(preliminary|prelims)\b", text_value):
        return "UPSC Prelims"
    if re.search(r"\b(psc|public service commission|state services|state service|mpsc|uppsc|bpsc|rpsc|kpsc|tnpsc|opsc|gpsc|hpsc|jpsc|wbpsc)\b", text_value) and re.search(r"\b(main|mains)\b", text_value):
        return "State PSC Mains"
    if re.search(r"\b(psc|public service commission|state services|state service|mpsc|uppsc|bpsc|rpsc|kpsc|tnpsc|opsc|gpsc|hpsc|jpsc|wbpsc)\b", text_value) and re.search(r"\b(preliminary|prelims)\b", text_value):
        return "State PSC Prelims"
    if source.startswith(("nta", "jee", "neet", "cuet", "ugcnet", "gate")) or re.search(r"\b(nta|jee|neet|cuet|gate|ugc net|csir net|entrance exam)\b", text_value):
        return "Entrance & Eligibility"
    if re.search(r"\b(school board|board of school education|school education board|board of secondary education|secondary education board|cbse|cisce|nios|class 10|class 12|sslc|hsc|madhyamik)\b", text_value):
        return "School Board Results"
    if re.search(r"\b(police|constable|slprb|prpb)\b", text_value):
        return "State Recruitment / Police"
    if re.search(r"\b(ctet|tet|teacher|teaching|kvs|nvs|school service commission)\b", text_value):
        return "Teaching / Eligibility"
    if re.search(r"\b(defence|defense|army|navy|air force|agniveer|coast guard|crpf|bsf|cisf|itbp|ssb)\b", text_value):
        return "Defence"
    if re.search(r"\b(psc|public service commission|state service commission|technical service commission|direct recruitment commission|staff selection commission|subordinate services selection commission|recruitment board)\b", text_value):
        return "State PSC / Recruitment"
    if source.startswith(("icai", "icsi", "icmai", "nmc")) or re.search(r"\b(icai|icsi|icmai|chartered accountant|company secretary|medical commission)\b", text_value):
        return "Professional Exams"
    if source.startswith(("kvs", "nvs", "ctet")) or re.search(r"\b(kvs|nvs|ctet|tet|teacher|teaching)\b", text_value):
        return "Teaching / Eligibility"
    if source.startswith(("mahresult", "tnresults", "keralaresults", "wbresults", "karnataka-results", "odisha-results", "ap-results", "telangana-results")):
        return "School Board Results"
    if source.startswith(("nabard", "niacl", "uiic", "lic", "pfrda")) or re.search(r"\b(nabard|new india assurance|uiic|lic|pfrda)\b", text_value):
        return "Banking"
    if source.startswith(("epfindia", "indiapost")):
        return "UPSC / Central Recruitment"
    if state:
        return "State PSC / Recruitment"
    return "UPSC / Central Recruitment"


def normalize_notice_url(url):
    """Normalize tracking noise without collapsing distinct CMS notice URLs."""
    try:
        parsed = urlparse(str(url).strip())
        if parsed.scheme.lower() != "https" or not parsed.hostname:
            return ""
        host = parsed.hostname.lower()
        if host.startswith("www."):
            host = host[4:]
        path_value = re.sub(r"/+", "/", parsed.path or "/").rstrip("/") or "/"
        # Keep content-identifying query parameters (e.g. articleid); remove only
        # common analytics/click-tracking parameters.
        query_pairs = []
        for key, value in parse_qsl(parsed.query, keep_blank_values=True):
            key_lower = key.lower()
            if (
                key_lower.startswith("utm_")
                or key_lower in {"fbclid", "gclid", "dclid", "msclkid", "yclid", "ref_src"}
            ):
                continue
            query_pairs.append((key, value))
        query = urlencode(sorted(query_pairs))
        return urlunparse(("https", host, path_value, "", query, ""))
    except Exception:
        return ""


def normalize_notice_title(title):
    """Normalize punctuation, Unicode and harmless freshness labels for duplicate checks."""
    value = unicodedata.normalize("NFKC", str(title or "")).casefold()
    value = re.sub(r"\b(?:new|latest|updated)\b", " ", value)
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).replace("_", " ")
    return " ".join(value.split())


def normalize_notice_authority(item, normalized_url=""):
    """Map common display-name variants to one stable issuing-authority key."""
    raw = " ".join(str(
        item.get("source_name") or item.get("authority") or item.get("source_id") or
        urlparse(normalized_url).hostname or ""
    ).casefold().split())
    aliases = (
        (r"\b(?:upsc|union public service commission)\b", "upsc"),
        (r"\b(?:ssc|staff selection commission)\b", "ssc"),
        (r"\b(?:ibps|institute of banking personnel selection)\b", "ibps"),
        (r"\b(?:sbi|state bank of india)\b", "sbi"),
        (r"\b(?:rbi|reserve bank of india)\b", "rbi"),
    )
    for pattern, canonical in aliases:
        if re.search(pattern, raw, re.I):
            return canonical
    # Different registry labels can point to the exact same official portal.
    host = (urlparse(normalized_url).hostname or "").casefold()
    if host.startswith("www."):
        host = host[4:]
    if host:
        return host
    raw = re.sub(
        r"\b(?:active|current|openings?|recruitment|examinations?|notices?|official|website|portal|updates?)\b",
        " ", raw
    )
    return " ".join(raw.split())


def is_auxiliary_sbi_attachment(item):
    """Do not publish an SBI SCO biodata form as a second recruitment notice."""
    if not isinstance(item, dict):
        return False
    source_id = str(item.get("source_id") or "").casefold()
    source_name = str(item.get("source_name") or item.get("authority") or "").casefold()
    title = str(item.get("title") or item.get("exam") or "")
    url = str(item.get("url") or item.get("official_url") or "")
    parsed = urlparse(url)
    host = (parsed.hostname or "").casefold()
    # Require an actual SBI-hosted document. A stale/mislabelled SBI source
    # record must never cause an unrelated authority's biodata PDF to be hidden.
    is_sbi_host = host == "sbi.bank.in" or host.endswith(".sbi.bank.in") or host == "sbi.co.in" or host.endswith(".sbi.co.in")
    is_sbi = (
        source_id.startswith("sbi-")
        or "state bank of india" in source_name
        or re.search(r"\bsbi\b", source_name, re.I)
    )
    return bool(
        is_sbi
        and is_sbi_host
        and re.search(r"\b(?:sco|specialist cadre officer)\b", title, re.I)
        and re.search(r"bio[\W_]*data", parsed.path, re.I)
    )

def deduplicate_published_results(results):
    """Remove only exact canonical official URL duplicates; preserve distinct documents."""
    unique = []
    seen_urls = set()
    for item in results:
        if not isinstance(item, dict) or is_non_exam_notice(item.get("title")):
            continue
        normalized_url = normalize_notice_url(item.get("url") or item.get("official_url") or "")
        if not normalized_url or normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        unique.append(item)
    return unique

def dedupe_same_title_same_source(results, min_title_len=15):
    """Collapse records that show the SAME headline from the SAME source.

    Many portals repeat one menu/heading text next to many different links, which
    produced 17 identical rows for a single source. The earliest record is kept
    (stable ids, no churn); PIB press releases and very short generic titles are
    left alone."""
    kept, seen = [], set()
    for item in results:
        if not isinstance(item, dict):
            continue
        ident = str(item.get("id") or "")
        title = re.sub(r"[^a-z0-9]+", " ", str(item.get("title") or item.get("exam") or "").lower()).strip()
        source = str(item.get("source_id") or item.get("source_name") or item.get("authority") or "").lower()
        if ident.startswith("pib-") or len(title) < min_title_len or not source:
            kept.append(item)
            continue
        key = (title, source)
        if key in seen:
            continue
        seen.add(key)
        kept.append(item)
    return kept

def get_with_retries(url, headers=None):
    last_error = None
    # Three bounded attempts improve recovery from transient DNS resets, packet
    # loss, and temporary portal overload without letting one source stall a scan.
    # Certificate verification is always enabled; never fall back to verify=False.
    retryable_statuses = (408, 425, 429, 500, 502, 503, 504)
    attempts = max(1, min(int(os.getenv("SOURCE_RETRIES", "3")), 4))
    timeout = (min(TIMEOUT, 20), min(TIMEOUT, 25))
    system_ca = next((
        ca_path for ca_path in (
            "/etc/ssl/certs/ca-certificates.crt",
            "/etc/pki/tls/certs/ca-bundle.crt",
            "/etc/ssl/ca-bundle.pem",
        )
        if os.path.isfile(ca_path)
    ), None)

    for attempt in range(attempts):
        try:
            response = _request_with_host_limit(url, headers, timeout, certifi.where())
            if response.status_code in retryable_statuses and attempt < attempts - 1:
                retry_after = response.headers.get("Retry-After", "").strip()
                try:
                    delay = min(max(float(retry_after), 1.0), 8.0) if retry_after else min(2 ** attempt, 4)
                except ValueError:
                    delay = min(2 ** attempt, 4)
                delay += random.uniform(0.1, 0.6)
                response.close()
                print(
                    f"Retrying {urlparse(url).hostname} after HTTP "
                    f"{response.status_code}; attempt {attempt + 2}/{attempts}, wait={delay}s"
                )
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response
        except requests.exceptions.SSLError as exc:
            # Some official portals have chains trusted by the OS store but not
            # certifi. Retry once with the OS bundle, while retaining TLS checks.
            if attempt == 0 and system_ca:
                print(f"Retrying TLS verification with system CA bundle for {urlparse(url).hostname}")
                try:
                    response = _request_with_host_limit(url, headers, timeout, system_ca)
                    response.raise_for_status()
                    return response
                except requests.exceptions.SSLError:
                    raise exc
            raise
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_error = exc
            if attempt >= attempts - 1:
                raise
            delay = min(2 ** attempt, 8) + random.uniform(0.15, 0.75)
            print(
                f"Retrying {urlparse(url).hostname} after {type(exc).__name__}; "
                f"attempt {attempt + 2}/{attempts}, wait={delay}s"
            )
            time.sleep(delay)

    if last_error:
        raise last_error
    raise RuntimeError("Request failed after retries")

def telegram_send(chat_id, message, reply_markup=None):
    global TG_RATE_LIMITED
    if TG_RATE_LIMITED:
        print('Telegram is rate-limited; skipping further sends this run')
        return False
    if not TOKEN or not chat_id:
        print("Telegram delivery skipped: token or destination missing")
        return False

    try:
        response = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": message[:3900],
                "disable_web_page_preview": True,
                **({"reply_markup": reply_markup} if reply_markup else {}),
            },
            timeout=(5, 15),
        )

        try:
            result = response.json()
        except ValueError:
            print("Telegram returned an invalid response:", response.status_code)
            return False

        if response.status_code == 429 or result.get("error_code") == 429:
            retry_after = result.get("parameters", {}).get("retry_after", 0)
            TG_RATE_LIMITED = True
            print("Telegram rate limit reached (429); retry_after=" + str(retry_after) + "s. Stopping sends; alerts remain queued.")
            return False

        if response.status_code >= 400 or not result.get("ok"):
            print(
                "Telegram delivery failed:",
                response.status_code,
                result.get("description", "Unknown error"),
            )
            return False

        print("Telegram delivery confirmed")
        return True

    except requests.RequestException as exc:
        print("Telegram network error:", type(exc).__name__, str(exc)[:150])
        return False


def is_speculative_status_title(title):
    """Reject editorial placeholders that are not official notices."""
    value = " ".join(str(title or "").lower().split())
    if re.search(
        r"\b(placement drives?|campus recruitment drive|food stalls?|eye care|vaccination drive|"
        r"tenders?|quotations?|e-?auction|cultural (?:fest|festival|programme)|swachh|blood donation)\b",
        value,
    ):
        # General government/university news, not an exam notice - keep it out of the
        # website feed and the Telegram channel.
        return True
    return bool(re.search(
        r"\b(awaiting official update|expected soon|result expected soon|"
        r"result not yet declared|not yet declared by the authority)\b",
        value,
    ))


def is_navigation_noise_title(title):
    """Reject scraped site menus and concatenated link clusters, not real notices."""
    raw = " ".join(str(title or "").split())
    if is_non_exam_notice(raw):
        return True
    low = raw.lower()
    # GSEB and similar portals sometimes expose many unrelated navigation links
    # as one oversized anchor. It is not a single exam notice.
    if len(raw) > 150:
        repeated_exam_labels = re.findall(
            r"\b(?:registration|hall ticket|admit card|exam)\b", low
        )
        if len(repeated_exam_labels) >= 5:
            return True
    # Some portals expose icon accessibility labels inside scraped menu clusters.
    # UPSC What's New can collapse several menu/card headings plus a real notice
    # into one oversized anchor title. A single icon label is enough when many
    # unrelated section headings have been concatenated.
    if len(raw) > 100 and len(re.findall(r"\bopen_in_new\b", low)) >= 2:
        return True
    if len(raw) > 120 and len(re.findall(r"\bopen_in_new\b", low)) >= 1:
        upsc_cluster_labels = (
            "applicants' list", "notices", "corrigendum", "scrutiny",
            "interview schedules", "results", "marks information",
            "recruitment cases", "kept on hold",
        )
        if sum(label in low for label in upsc_cluster_labels) >= 5:
            return True
    if re.match(r"^\s*(?:download advertisement|apply online)\b", low) and not re.search(
        r"\b(post|officer|clerk|assistant|manager|engineer|probationary|junior associate|"
        r"recruitment|vacanc(?:y|ies)|advertisement no)\b", low
    ):
        return True
    value = re.sub(r"[^a-z0-9]+", "", low)
    # These are UPSC navigation destinations, not individual examination notices.
    # Exclude only exact generic labels; descriptive titles remain eligible.
    if value in {
        "corrigendum", "resultdetails", "provisionalanswerkey",
        "applicantslist", "notices", "scrutiny", "interviewschedules",
        "marksinformation", "recruitmentcaseskeptonhold",
        "writtenresults", "finalresults",
    }:
        return True

    # A repeated generic landing-page heading is navigation, not a result.
    if value in {"resultsstatisticsresultsstatistics", "resultstatisticsresultstatistics"}:
        return True

    # NTA/ICAR and similar WordPress portals can expose the entire exam
    # activity panel as the text of every individual anchor. The same long
    # concatenated heading then gets attached to several different URLs. Reject
    # that container text, while keeping each separately named PG/PhD notice.
    if len(raw) > 150:
        notice_cluster_patterns = (
            r"\badmit\s+card\b",
            r"\bdownload\s+confirmation\s+page\b",
            r"\badvance\s+city\s+intimation\b",
            r"\bcorrection\s+window\b",
            r"\bscore\s+cards?\b",
            r"\bfinal\s+answer\s+keys?\b",
            r"\bregistration\s+for\b",
        )
        cluster_hits = sum(len(re.findall(pattern, low, re.I)) for pattern in notice_cluster_patterns)
        if cluster_hits >= 5:
            return True

    # A notice may be detailed, but an anchor containing multiple independent
    # notice headings is almost always the text of a whole card/list container.
    repeated_heading = (
        len(re.findall(r"\bnotification\b", low)) >= 2
        or len(re.findall(r"\bresults?\b", low)) >= 3
        or (
            len(re.findall(r"\bresults?\b", low)) >= 2
            and len(re.findall(r"\bstatistics?\b", low)) >= 2
        )
        or len(re.findall(r"\badmissions?\b", low)) >= 3
        or len(re.findall(r"\bexaminations?\b", low)) >= 3
    )
    if repeated_heading and len(raw) > 65:
        return True

    # Gujarat Board and similar portals sometimes expose an entire group of
    # unrelated exam/registration links as one oversized scraped heading.
    # These clusters are not individual notices and should never reach the feed.
    if len(raw) > 150:
        cluster_terms = ("registration", "hall ticket", "admit card", "exam")
        if sum(len(re.findall(r"\b" + re.escape(term) + r"\b", low)) for term in cluster_terms) >= 5:
            return True

    menu_phrases = (
        "apply for job", "instructions to applicants", "quick links",
        "online services", "employee online", "management quota",
        "refund policy", "refund status", "photo gallery", "virtual tour",
        "about us", "contact us", "tenders", "downloads", "login",
        "screen reader", "accessibility", "fee payment", "mail service",
        "viewing marks", "personal interview", "screening written examination",
        "all notices", "programs", "view marksheet", "interview letters",
        "online application", "advertisements",
    )
    menu_hits = sum(phrase in low for phrase in menu_phrases)
    if menu_hits >= 2 and len(raw) > 45:
        return True
    generic_sections = (
        "all notices", "programs", "interviews", "results", "advertisement",
        "advertisements", "online application", "view marksheet",
        "interview letters", "call letters", "downloads", "latest updates",
    )
    generic_hits = sum(phrase in low for phrase in generic_sections)
    if len(raw) > 45 and generic_hits >= 3 and not re.search(
        r"\b(?:bpsc|upsc|ssc|ibps|rrb|nta|jee|neet|cgl|chsl|mts|po|clerk|"
        r"constable|officer|assistant|engineer|examination|exam|recruitment)\b", low
    ):
        return True

    # Reject concatenated navigation labels that individually contain exam
    # keywords (for example, RBI's "Current Vacancies / Call Letters / Results").
    navigation_labels = (
        r"\bhome\b", r"\bcurrent vacancies\b", r"\bvacancies\b",
        r"\bcall letters?\b", r"\brecruitment calendar\b",
        r"\bsummer placements\b", r"\bresearch internship\b",
        r"\bscholarships\b", r"\bpost based rosters?\b",
        r"\brosters? at (?:co|ros?)\b",
    )
    navigation_hits = sum(bool(re.search(pattern, low, re.I)) for pattern in navigation_labels)
    if len(raw) > 65 and navigation_hits >= 4:
        return True

    # Recognize known menu-cluster patterns even when punctuation is stripped.
    menu_terms = (
        "servicespayfeeonline", "officialemailservice",
        "jobsrecruitmentadvertisements", "callletters", "tendersnotices",
        "employeeonlineservices", "photogalleryconferences", "virtualtour",
        "esamikshya", "epratikaar",
    )
    hits = sum(term in value for term in menu_terms)
    if value.startswith("servicespayfeeonlineforofflineapplications") and hits >= 3:
        return True
    if value.startswith("epratikaar") and hits >= 3:
        return True
    if value == "jobsrecruitmentadvertisementscallletters":
        return True
    if len(value) > 100 and hits >= 2:
        return True

    # Reject long homepage summaries that combine unrelated campus topics.
    # Keep long single-subject recruitment/exam notices; only suppress when
    # several independent non-exam topics are bundled into one scraped title.
    unrelated_topic_patterns = (
        r"\bprincipals?\b", r"\bmanagement meeting\b", r"\bph\.?d\.?\b",
        r"\bvisvesvaraya scheme\b", r"\bdeveloper group\b",
        r"\bcampus news\b", r"\bactivities\b",
    )
    unrelated_hits = sum(bool(re.search(pattern, low, re.I)) for pattern in unrelated_topic_patterns)
    if len(raw) > 180 and unrelated_hits >= 3:
        return True

    # Do not reject a long title merely because it contains detailed notice text.
    return False


def is_stale_notice(title, published="", url=""):
    """Reject clearly old notices when the title or feed gives an explicit date."""
    candidates = []
    text_value = str(title or "")
    # Archive/PDF URLs often carry the original publication year even when
    # the scraped anchor title is generic (for example, "Timetable" linking
    # to /old-results/2020/...). Treat an explicitly old URL year as stale too.
    url_value = str(url or "")
    old_years = [
        int(year)
        for year in re.findall(r"\b(20\d{2})\b", text_value + " " + url_value)
    ]
    if old_years and max(old_years) < datetime.now(timezone.utc).year:
        return True
    for match in re.finditer(
        r"\b(?:(?:posted|published|updated|uploaded|issued|dated|issue\s+date)\s*[:\-]?\s*(?:on\s+)?)"
        r"(\d{1,2}[./-]\d{1,2}[./-]\d{4}|"
        r"[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|"
        r"\d{1,2}\s+[A-Za-z]{3,9},?\s+\d{4})",
        text_value,
        re.I,
    ):
        candidates.append(match.group(1).strip())
    if published:
        candidates.append(str(published).strip())

    # Official portals often append the issue date to a PDF/title without
    # labelling it (for example, "Notice 22/02/2023" or "2026-06-25 ...").
    # Parse full dates, but never treat a bare exam year such as "Result 2026"
    # as a publication date.
    unlabelled_date = re.compile(
        r"\b(?:20\d{2}-\d{1,2}-\d{1,2}|"
        r"\d{1,2}[./-]\d{1,2}[./-]20\d{2}|"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+20\d{2}|"
        r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*,?\s+20\d{2})\b",
        re.I,
    )
    candidates.extend(match.group(0).strip() for match in unlabelled_date.finditer(text_value + " " + str(url or "")))

    # Some official PDF filenames encode dates as DDMMYYYY or YYYYMMDD.
    # Interpret only complete eight-digit tokens and validate with real dates.
    for token in re.findall(r"(?<!\d)(?:20\d{6}|\d{8})(?!\d)", str(url or "")):
        for fmt in ("%Y%m%d", "%d%m%Y"):
            try:
                candidates.append(datetime.strptime(token, fmt).strftime("%d %b %Y"))
                break
            except ValueError:
                continue

    for value in candidates:
        parsed_date = None
        for fmt in (
            "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y",
            "%d %b %Y", "%d %B %Y", "%d %b, %Y", "%d %B, %Y",
            "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
            "%m/%d/%Y", "%m-%d-%Y", "%m.%d.%Y",
            "%Y-%m-%d",
        ):
            try:
                parsed_date = datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                continue
        if parsed_date is None:
            try:
                from email.utils import parsedate_to_datetime
                parsed_date = parsedate_to_datetime(value)
                if parsed_date and parsed_date.tzinfo is None:
                    parsed_date = parsed_date.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError, OverflowError):
                parsed_date = None
        if parsed_date and parsed_date < datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS):
            return True
    return False


def discover_listing_urls(soup, base_url, hosts, limit=6):
    """Find a small number of likely official notice-listing pages on the same allowlisted portal."""
    candidates = []
    seen = set()
    listing_hint = re.compile(
        r"(latest|what.?s new|news|notice|notification|announcement|circular|"
        r"result|recruitment|career|admit.?card|answer.?key|examination|"
        r"public notice|press release|updates|advertisement|next|older|previous|page)",
        re.I,
    )
    ignored_path = re.compile(
        r"\.(?:pdf|jpg|jpeg|png|gif|zip|docx?|xlsx?|pptx?)$",
        re.I,
    )
    base_host = (urlparse(base_url).hostname or "").lower()

    for anchor in soup.select("a[href]"):
        label = " ".join(anchor.get_text(" ", strip=True).split())
        href = urljoin(base_url, anchor.get("href", "")).split("#", 1)[0].strip()
        if not label or len(label) > 100 or not href or href in seen:
            continue
        if not host_allowed(href, hosts):
            continue
        parsed = urlparse(href)
        if parsed.scheme != "https" or ignored_path.search(parsed.path):
            continue
        if (parsed.hostname or "").lower() != base_host and not host_allowed(href, hosts):
            continue
        if href.rstrip("/") == base_url.rstrip("/"):
            continue
        # Avoid sending query-only links, login pages, search pages and generic navigation.
        if re.search(r"(login|sign.?in|register|search|contact|privacy|accessibility)", label + " " + parsed.path, re.I):
            continue
        # Pagination controls are useful only on the same official portal and
        # are kept behind the same strict six-page crawl bound.
        is_pagination = bool(re.search(r"(next|older|previous|page\s*\d+)", label, re.I)
                             or re.search(r"(?:[?&](?:page|paged|p)=\d+|/page/\d+)", href, re.I))
        if not listing_hint.search(label + " " + parsed.path) and not is_pagination:
            continue
        seen.add(href)
        priority = 0 if re.search(r"(latest|what.?s new|notice|notification|result|recruitment|announcement|updates)", label, re.I) else (1 if is_pagination else 2)
        candidates.append((priority, href))

    candidates.sort(key=lambda item: (item[0], item[1]))
    return [url for _, url in candidates[:max(0, min(limit, 6))]]


def _fetch_source_single(source):
    name = source.get("name", source.get("id", "Unknown"))
    url = source.get("url", "")
    hosts = source.get("allowed_hosts", [])

    if not url or not hosts or not host_allowed(url, hosts):
        raise ValueError("Source URL is missing or not allowlisted")

    # Third-party discovery sources are used only as discovery indexes. Their article URLs
    # are never published as official links: each candidate must contain a
    # destination hosted by a domain already allowlisted in our official-source
    # registry. This borrows the discovery workflow, not its protected content.
    if source.get("discovery_only"):
        # This source is discovery-only. Visit each listing article, extract
        # the actual destination hosted by an independently registered exam
        # authority, and publish ONLY that official destination. Never publish
        # a third-party aggregator URL as a student's official application link.
        listing = get_with_retries(url)
        if not host_allowed(listing.url, hosts):
            raise ValueError("Discovery listing redirected outside its configured allowlist")
        soup = BeautifulSoup(listing.text, "html.parser")
        discovered = []
        seen_links = set()
        official_hosts = source.get("official_hosts", [])
        authority_sources = source.get("authority_sources", [])
        limit = max(1, min(int(source.get("max_new", 30)), 60))
        article_limit = max(limit * 2, 40)
        article_count = 0
        for anchor in soup.select("a[href]"):
            title = " ".join(anchor.get_text(" ", strip=True).split())
            article_url = urljoin(listing.url, anchor.get("href", "")).split("#", 1)[0]
            parsed = urlparse(article_url)
            host = (parsed.hostname or "").lower()
            same_catalogue = host in hosts or any(host.endswith("." + h.lower()) for h in hosts)
            direct_authority = next(
                (entry for entry in authority_sources if host_allowed(article_url, entry.get("allowed_hosts", []))),
                None,
            )
            # Some trusted discovery indexes link straight to the issuing
            # authority (for example, IBPS registration/call-letter portals)
            # instead of an intermediate article. Accept only a registered
            # official HTTPS host; never publish the discovery-site URL.
            if parsed.scheme != "https" or (not same_catalogue and not direct_authority):
                continue
            category = classify(title)
            if not category or is_navigation_noise_title(title) or is_speculative_status_title(title):
                continue
            article_key = normalize_notice_url(article_url)
            if not article_key or article_key in seen_links:
                continue
            seen_links.add(article_key)
            context = ""
            for parent in list(anchor.parents)[:8]:
                if getattr(parent, "name", None) not in ("li", "tr", "article", "div", "section"):
                    continue
                candidate = " ".join(parent.get_text(" ", strip=True).split())
                if 15 <= len(candidate) <= 650 and not is_navigation_noise_title(candidate):
                    context = candidate
                    break
            published = extract_notice_date(context) or extract_notice_date(title)
            if is_stale_notice(title, published, article_url):
                continue
            if direct_authority:
                official_url = article_url
                normalized = normalize_notice_url(official_url)
                if not normalized or normalized in seen_links:
                    continue
                seen_links.add(normalized)
                discovered.append({
                    "title": (context if len(title) < 12 and context else title)[:260],
                    "url": official_url,
                    "official_url": official_url,
                    "category": category,
                    "source_name": direct_authority.get("name", "Official authority"),
                    "source_id": direct_authority.get("id", ""),
                    "source_url": official_url,
                    "published": published,
                    "reference_only": False,
                    "discovered_via": "JKINFO public catalogue (official destination)",
                    "archive": False,
                })
                if len(discovered) >= limit:
                    break
                continue
            article_count += 1
            if article_count > article_limit:
                break
            try:
                article = get_with_retries(article_url)
                if not host_allowed(article.url, hosts):
                    continue
                article_soup = BeautifulSoup(article.text, "html.parser")
                official_candidates = []
                for out in article_soup.select("a[href]"):
                    destination = urljoin(article.url, out.get("href", "")).split("#", 1)[0]
                    if not host_allowed(destination, official_hosts):
                        continue
                    label = " ".join(out.get_text(" ", strip=True).split())
                    href_lower = destination.lower()
                    label_lower = label.lower()
                    priority = 0
                    if re.search(r"apply online|login|candidate login|registration|download admit|download call letter|view result|score card|download result", label_lower):
                        priority = 5
                    elif re.search(r"official website|official portal|click here|download|result|admit card|call letter|answer key|application", label_lower):
                        priority = 3
                    elif any(word in href_lower for word in ("login", "candidate", "registration", "apply", "admit", "result")):
                        priority = 2
                    if destination.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                        continue
                    authority = next((s for s in authority_sources if host_allowed(destination, s.get("allowed_hosts", []))), None)
                    if authority:
                        official_candidates.append((priority, destination, authority, label))
                if not official_candidates:
                    # Discovery sites are research inputs only. Never publish their
                    # article URL as a student-facing destination. If no allowlisted
                    # official destination/login is present, skip this lead until it
                    # can be resolved to the issuing authority.
                    print(f"SKIP third-party lead without direct official destination: {title[:100]}")
                    continue
                official_candidates.sort(key=lambda x: x[0], reverse=True)
                _, official_url, authority, link_label = official_candidates[0]
                normalized = normalize_notice_url(official_url)
                if not normalized:
                    continue
                # Deduplicate by the actual official destination, not the
                # discovery article. Keep source attribution with the issuer.
                if normalized in seen_links:
                    continue
                seen_links.add(normalized)
                discovered.append({
                    "title": title[:260],
                    "url": official_url,
                    "official_url": official_url,
                    "category": category,
                    "source_name": authority.get("name", "Official authority"),
                    "source_id": authority.get("id", ""),
                    "source_url": official_url,
                    "published": published,
                    "reference_only": False,
                    "discovered_via": f"{name} public catalogue",
                    "archive": False,
                })
                if len(discovered) >= limit:
                    break
            except Exception as exc:
                print(f"Could not resolve official destination for catalogue item {title[:90]}: {type(exc).__name__}")
                # Preserve the listing as a reported lead when its article page
                # is temporarily unreachable; never claim official verification.
                reported_key = normalize_notice_url(article_url)
                if reported_key:
                    discovered.append({
                        "title": title[:260], "url": article_url, "official_url": "",
                        "category": category, "source_name": name,
                        "source_id": source.get("id", "reported-source"),
                        "source_url": article_url, "published": published,
                        "reference_only": True, "reported_only": True,
                        "reported_by": name,
                        "discovered_via": "Third-party report; official page could not be checked",
                        "archive": False,
                    })
                if len(discovered) >= limit:
                    break
                continue
        print(f"Discovery index {name}: {article_count} articles inspected; {len(discovered)} official or reported leads extracted")
        return discovered

    kind = str(source.get("kind", "html")).lower()
    response = get_with_retries(url)
    if not host_allowed(response.url, hosts):
        raise ValueError(f"Redirected outside the official allowlist: {urlparse(response.url).hostname or 'unknown host'}")

    def links_from_response(page_response):
        content_type = page_response.headers.get("content-type", "").lower()
        if kind == "rss":
            feed = feedparser.parse(page_response.content)
            if not feed.entries and getattr(feed, "bozo", False):
                raise ValueError("RSS feed could not be parsed")
            return [
                (
                    str(entry.get("title", "")).strip(),
                    str(entry.get("link", "")).strip(),
                    str(entry.get("published", entry.get("updated", ""))).strip(),
                )
                for entry in feed.entries
            ], []
        if "html" not in content_type and "xml" not in content_type:
            raise ValueError("Source did not return HTML or XML")

        soup = BeautifulSoup(page_response.text, "html.parser")
        links = []
        for anchor in soup.select("a[href]"):
            title = " ".join(anchor.get_text(" ", strip=True).split())
            # SBI renders each recruitment heading as a separate text block,
            # followed by advertisement details and an "APPLY ONLINE" anchor.
            # The heading is not always inside the anchor's parent card, so
            # recover the nearest preceding recruitment heading from the DOM.
            if (
                source.get("id") == "sbi-current-openings"
                and re.match(r"^apply online\\b", title, re.I)
            ):
                for previous_text in anchor.find_all_previous(string=True, limit=120):
                    previous = " ".join(str(previous_text).split())
                    if (
                        30 <= len(previous) <= 450
                        and re.match(r"^(?:RECRUITMENT OF|ENGAGEMENT OF)\\b", previous, re.I)
                        and re.search(
                            r"\b(officer|manager|assistant|associate|clerk|engineer|"
                            r"apprentice|specialist|recruitment|vacanc(?:y|ies))\\b",
                            previous, re.I
                        )
                    ):
                        title = previous
                        break
            context = ""
            # Official notice boards often render the date, title and PDF link
            # as separate elements in one card. Prefer the smallest containing
            # row/card that includes a recognizable notice title, rather than
            # taking a short "Read more"/PDF label as the announcement.
            parents = list(anchor.parents)[:12]
            for parent in parents:
                if getattr(parent, "name", None) not in ("tr", "li", "article", "div", "section"):
                    continue
                candidate_context = " ".join(parent.get_text(" ", strip=True).split())
                # Never promote a whole page/menu/link cluster into a notice title.
                # Real notice cards are short and must not contain navigation aggregates.
                if not (20 <= len(candidate_context) <= 700):
                    continue
                if is_navigation_noise_title(candidate_context):
                    continue
                if classify(candidate_context):
                    context = candidate_context
                    break
            # Some SSC notice cards have a separate date element next to a
            # linked title. Recover the date from the closest card even when
            # the title itself already classifies correctly.
            if not context:
                for parent in parents:
                    if getattr(parent, "name", None) not in ("tr", "li", "article", "div", "section"):
                        continue
                    candidate_context = " ".join(parent.get_text(" ", strip=True).split())
                    if (20 <= len(candidate_context) <= 700
                        and not is_navigation_noise_title(candidate_context)
                        and re.search(
                        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+20\d{2}\b|\b\d{1,2}\s+[A-Za-z]{3,9}\s+20\d{2}\b",
                        candidate_context, re.I
                    )):
                        context = candidate_context
                        break

            generic_label = (
                len(title) < 45
                or bool(NAV_TITLE.fullmatch(title.strip()))
                or bool(re.fullmatch(
                    r"(?:preliminary|main|mains|final)?\s*(?:examination\s+)?"
                    r"(?:result|results|result status|merit list|admit card|answer key|"
                    r"cut.?off|shortlisted candidates)",
                    title.strip(), re.I
                ))
            )
            if (context and classify(context) and not is_navigation_noise_title(context)
                    and generic_label and len(context) > len(title) + 10):
                title = context
            elif (context and classify(context) and not is_navigation_noise_title(context)
                    and not classify(title)):
                title = context

            published = extract_notice_date(context) or extract_notice_date(title)
            links.append((title, urljoin(page_response.url, anchor.get("href", "")), published))

        listing_urls = discover_listing_urls(soup, page_response.url, hosts) if kind != "rss" else []
        return links, listing_urls

    links, listing_urls = links_from_response(response)
    # Homepages frequently expose only a few generic links. If they yield fewer
    # than three useful notices, inspect up to three official listing pages as a
    # fallback; never crawl arbitrary external hosts or an unbounded link graph.
    # Count only fresh, publishable candidates. Three old notices on a homepage
    # must not prevent the scanner from checking the deeper official notice list.
    initial_urls = set()
    initial_count = 0
    for title, link, published in links:
        normalized = normalize_notice_url(link)
        if (normalized and normalized not in initial_urls
                and classify_source_title(" ".join(str(title or "").split()), source)
                and not is_navigation_noise_title(title)
                and not is_speculative_status_title(title)
                and not is_stale_notice(title, published, link)
                and host_allowed(link, hosts)):
            initial_urls.add(normalized)
            initial_count += 1

    pages_scanned = 1
    if kind != "rss" and source.get("discover_listing_pages", False) and initial_count < 3:
        # Inspect up to six official listing pages (including pagination) rather
        # than stopping at the first three links, which may be stale or generic.
        inspected_pages = set()
        page_queue = list(listing_urls)
        while page_queue and len(inspected_pages) < 3:
            listing_url = page_queue.pop(0)
            if listing_url in inspected_pages:
                continue
            inspected_pages.add(listing_url)
            try:
                listing_response = get_with_retries(listing_url)
                if not host_allowed(listing_response.url, hosts):
                    print(f"SKIP listing page redirected outside allowlist for {name}")
                    continue
                extra_links, extra_listing_urls = links_from_response(listing_response)
                links.extend(extra_links)
                for next_url in extra_listing_urls:
                    if next_url not in inspected_pages and next_url not in page_queue:
                        page_queue.append(next_url)
                pages_scanned += 1
            except Exception as exc:
                print(f"WARN listing page failed for {name}: {type(exc).__name__}: {str(exc)[:120]}")

    found = []
    seen_urls = set()
    for title, link, published in links:
        title = " ".join(str(title or "").split())
        link = str(link or "").split("#")[0].strip()
        if is_auxiliary_sbi_attachment({
            "source_id": source.get("id", ""),
            "source_name": source.get("name", ""),
            "title": title,
            "url": link,
        }):
            continue
        normalized = normalize_notice_url(link)
        if len(title) < 4 or not normalized or not host_allowed(link, hosts):
            continue
        if is_navigation_noise_title(title):
            print(f"INFO ignored navigation/menu text from {name}: {title[:100]}")
            continue
        category = classify_source_title(title, source)
        if not category or is_speculative_status_title(title) or normalized in seen_urls:
            continue
        if is_stale_notice(title, published, link) and not source.get("historical_archive", False):
            continue

        seen_urls.add(normalized)
        found.append({
            "title": title[:260],
            "url": link,
            "category": category,
            "source_name": name,
            "source_id": source.get("id", name),
            "source_url": url,
            "published": published[:100],
            "archive": bool(source.get("historical_archive", False)),
        })

    source_limit = int(source.get("max_new", MAX_ARCHIVE_PER_SOURCE if source.get("historical_archive", False) else MAX_NEW_PER_SOURCE))
    print(f"Source scan {name}: {pages_scanned} official page(s), {len(found)} matching notices")
    return found[:max(1, min(source_limit, 100))]

def fetch_source(source):
    """Fetch with safe fallbacks restricted to the source's configured official hosts."""
    primary_url = str(source.get("url", "")).strip()
    allowed_hosts = source.get("allowed_hosts", [])
    if not primary_url or not allowed_hosts or not host_allowed(primary_url, allowed_hosts):
        raise ValueError("Source URL is missing or not allowlisted")
    candidates = [primary_url]
    alternates = source.get("alternate_urls", [])
    if isinstance(alternates, str):
        alternates = [alternates]
    candidates.extend(str(value).strip() for value in alternates if str(value).strip())
    parsed = urlparse(primary_url)
    if source.get("auto_host_fallback", True):
        for allowed_host in allowed_hosts:
            host = str(allowed_host).strip().lower()
            if host and host != (parsed.hostname or "").lower():
                candidate = parsed._replace(netloc=host).geturl()
                if host_allowed(candidate, allowed_hosts):
                    candidates.append(candidate)
    attempted, failures = set(), []
    for candidate in candidates:
        if candidate in attempted:
            continue
        attempted.add(candidate)
        if not host_allowed(candidate, allowed_hosts):
            print(f"SKIP unallowlisted fallback for {source.get('id', 'unknown')}")
            continue
        candidate_source = dict(source)
        candidate_source["url"] = candidate
        try:
            found = _fetch_source_single(candidate_source)
            if candidate != primary_url:
                print(f"SOURCE RECOVERED via configured official host: {source.get('id', source.get('name', 'unknown'))} -> {urlparse(candidate).hostname}")
            return found
        except requests.RequestException as exc:
            failures.append(exc)
            print(f"SOURCE FALLBACK {source.get('id', source.get('name', 'unknown'))}: {urlparse(candidate).hostname} failed ({type(exc).__name__})")
    if failures:
        raise failures[-1]
    raise ValueError("No valid allowlisted source URL could be attempted")


def is_exam_alert_source(source):
    """Keep broad PIB press-release feeds out of the exam-alert pipeline."""
    source_id = str(source.get("id", "")).strip().lower()
    source_name = str(source.get("name", "")).strip().lower()
    return (
        source.get("enabled", True)
        and not source.get("include_all_items", False)
        and not source_id.startswith("pib-")
        and not source_name.startswith("press information bureau")
    )


def coalesce_sources_by_url(sources):
    """Scan an identical official listing URL once while retaining its coverage metadata."""
    merged = []
    positions = {}
    for original in sources:
        if not isinstance(original, dict):
            continue
        source = dict(original)
        normalized = normalize_notice_url(source.get("url", ""))
        # Invalid URLs must not be accidentally merged together.
        key = (normalized, str(source.get("kind", "html")).lower()) if normalized else (
            "source-id", str(source.get("id") or id(original))
        )
        if key not in positions:
            source["source_alias_ids"] = list(source.get("source_alias_ids") or [])
            source["source_alias_names"] = list(source.get("source_alias_names") or [])
            source["exam_categories"] = list(source.get("exam_categories") or [])
            if source.get("exam_category"):
                source["exam_categories"].append(source["exam_category"])
            positions[key] = len(merged)
            merged.append(source)
            continue

        target = merged[positions[key]]
        for field in ("categories", "allowed_hosts", "source_alias_ids", "source_alias_names", "exam_categories"):
            values = list(target.get(field) or []) + list(source.get(field) or [])
            target[field] = list(dict.fromkeys(str(value) for value in values if value))
        source_id = str(source.get("id") or "").strip()
        source_name = str(source.get("name") or "").strip()
        if source_id and source_id != target.get("id") and source_id not in target["source_alias_ids"]:
            target["source_alias_ids"].append(source_id)
        if source_name and source_name != target.get("name") and source_name not in target["source_alias_names"]:
            target["source_alias_names"].append(source_name)
        if source.get("exam_category") and source["exam_category"] not in target["exam_categories"]:
            target["exam_categories"].append(source["exam_category"])
        limits = [
            int(value) for value in (target.get("max_new"), source.get("max_new"))
            if value is not None and str(value).strip() and int(value) > 0
        ]
        if limits:
            target["max_new"] = max(limits)
        else:
            target.pop("max_new", None)
        target["discover_listing_pages"] = bool(
            target.get("discover_listing_pages") or source.get("discover_listing_pages")
        )
    return merged


def build_result(item, detected_at):
    # Match the JSON fields consumed by site/app.js.
    return {
        "id": item["id"],
        "title": item["title"],
        "exam": item["title"],
        "exam_category": item.get("exam_category") or infer_exam_category(
            item.get("title", ""), item.get("source_name", ""), item.get("source_id", ""),
            item.get("state", "")),
        "category": item["category"],
        "source_name": item["source_name"],
        "source_id": item.get("source_id", ""),
        "authority": item["source_name"],
        "url": item["url"],
        "official_url": item.get("official_url") or "",
        "reference_only": bool(item.get("reference_only", False)),
        "reported_only": bool(item.get("reported_only", False)),
        "reported_by": item.get("reported_by", ""),
        "verification_status": "reported_unverified" if item.get("reported_only") else "official_source_unverified",
        "source_url": item.get("source_url", ""),
        "published": format_notice_date(item.get("published", "")),
        "exam_year": exam_year_from_title(item.get("title", "")),
        "region": item.get("region", "Central"),
        "state": item.get("state", ""),
        "description": (
            "Historical entry discovered on an official archive listing. Open the issuing authority link to confirm the year, notice details and availability."
            if item.get("archive") else
            (
                f"Reported by {item.get('reported_by') or item.get('source_name') or 'a third-party source'}. "
                "This is not official confirmation. Check the issuing authority website before relying on dates, eligibility or application details."
            )
            if item.get("reference_only") else
            "Potential update detected on an allowlisted official website. Open the source to confirm the notice, dates and eligibility."
        ),
        "verified": False,
        "archive": bool(item.get("archive", False)),
        "detected_at": detected_at,
    }


def main():
    registry = load_json("checker/sources.json", {"sources": []})
    state = load_json(
        "checker/state.json",
        {"seen": {}, "source_health": {}, "pending_alerts": {}},
    )
    approval = load_json("checker/approved.json", {"pending": []})
    results_file = path("site/data/results.json")
    legacy_results_file = path("site/results.json")
    # Fail closed if both public feeds are missing/empty. Never rebuild the
    # homepage from only the handful of notices discovered in one partial scan:
    # that would silently erase the historical catalogue.
    primary_text = results_file.read_text(encoding="utf-8").strip() if results_file.exists() else ""
    legacy_text = legacy_results_file.read_text(encoding="utf-8").strip() if legacy_results_file.exists() else ""
    if not primary_text and legacy_text:
        results = load_json("site/results.json", [])
        print("WARNING: primary exam feed was empty; restored records from legacy mirror.")
    elif not primary_text and not legacy_text:
        raise SystemExit(
            "Refusing to run with both public exam feeds empty. Restore the last "
            "known-good site/data/results.json and site/results.json before scanning."
        )
    else:
        results = load_json("site/data/results.json", [])

    if not isinstance(registry, dict) or not isinstance(registry.get("sources"), list):
        raise SystemExit("Invalid checker/sources.json: expected a sources list")

    if not isinstance(results, list):
        raise SystemExit("Invalid site/data/results.json: expected a JSON list")
    if not results:
        raise SystemExit(
            "Refusing to publish an empty exam feed. Restore the last known-good "
            "feed before continuing; a partial source scan must never erase the catalogue."
        )

    source_by_id = {str(s.get("id", "")): s for s in registry["sources"] if s.get("id")}
    source_by_name = {str(s.get("name", "")).strip().lower(): s for s in registry["sources"] if s.get("name")}

    # Give discovery workers the official host allowlist and matching source
    # metadata. Third-party catalogue domains are deliberately excluded.
    official_sources = [
        s for s in registry["sources"]
        if s.get("enabled", True) and not s.get("discovery_only")
        and is_exam_alert_source(s) and s.get("allowed_hosts")
    ]
    official_hosts = sorted({
        str(host).lower()
        for s in official_sources for host in s.get("allowed_hosts", [])
        if host
    })
    for discovery_source in registry["sources"]:
        if discovery_source.get("discovery_only"):
            discovery_source["official_hosts"] = official_hosts
            discovery_source["authority_sources"] = official_sources

    # Clean old low-quality navigation links from the public website and keep
    # category labels aligned with the stricter title classifier.
    cleaned_results = []
    removed_result_rows = 0
    for item in results:
        if not isinstance(item, dict):
            removed_result_rows += 1
            continue
        title = str(item.get("title") or item.get("exam") or "").strip()
        if is_auxiliary_sbi_attachment(item):
            removed_result_rows += 1
            continue
        # Keep GoResultHub links on GoResultHub; do not publish third-party aggregator links.
        source_id_value = str(item.get("source_id") or "").strip().lower()
        source_name_value = str(item.get("source_name") or item.get("authority") or "").strip().lower()
        source_meta_for_cleanup = source_by_id.get(source_id_value, {})
        item_url_host = (urlparse(str(item.get("url") or item.get("official_url") or "")).hostname or "").lower()
        third_party_discovery_host = (
            item_url_host == "resultbharat.com" or item_url_host.endswith(".resultbharat.com")
            or item_url_host == "bharatresultfind.com" or item_url_host.endswith(".bharatresultfind.com")
            or item_url_host == "indiaresults.com" or item_url_host.endswith(".indiaresults.com")
        )
        if (
            source_id_value.startswith(("indiaresults-", "resultbharat-", "bharatresultfind-"))
            or third_party_discovery_host
            or "indiaresults.com" in source_name_value
            or source_name_value.startswith(("indiaresults", "resultbharat", "bharatresultfind"))
            or source_id_value.startswith("pib-")
            or source_meta_for_cleanup.get("include_all_items", False)
            or source_name_value.startswith("press information bureau")
        ):
            removed_result_rows += 1
            continue
        # Repair stale/mislabelled state metadata from the authoritative source registry.
        source_meta = source_by_id.get(str(item.get("source_id", ""))) or source_by_name.get(
            str(item.get("source_name") or item.get("authority") or "").strip().lower(), {}
        )
        registered_state = str(source_meta.get("state") or "").strip()
        if registered_state:
            item["state"] = registered_state
            item["region"] = str(source_meta.get("region") or registered_state)
        category = classify_source_title(title, source_meta)
        # Keep curated archive landing pages, but remove dated non-archive
        # notices outside the live 90-day window.
        if (not category or is_navigation_noise_title(title) or is_speculative_status_title(title)
                or is_stale_notice(title, item.get("published", ""), item.get("url") or item.get("official_url", ""))):
            removed_result_rows += 1
            continue
        item["title"] = title
        item["exam"] = str(item.get("exam") or title)
        item["category"] = category
        item["exam_category"] = item.get("exam_category") or infer_exam_category(
            title, item.get("source_name") or item.get("authority", ""),
            item.get("source_id", ""), item.get("state", ""),
        )
        cleaned_results.append(item)
    results = cleaned_results
    before_dedupe = len(results)
    results = dedupe_same_title_same_source(deduplicate_published_results(results))
    duplicate_rows_removed = before_dedupe - len(results)
    removed_result_rows += duplicate_rows_removed
    print(
        f"Website data cleanup: removed {removed_result_rows} generic/irrelevant/duplicate rows; "
        f"{len(results)} remain ({duplicate_rows_removed} duplicate URLs removed)"
    )

    seen = state.setdefault("seen", {})
    health = state.setdefault("source_health", {})
    pending = state.setdefault("pending_alerts", {})
    held = state.setdefault("held_alerts", {})
    # Existing website entries are authoritative for dedupe too. This protects
    # against repeated alerts if state.json is reset, missing, or not readable.
    published_urls = {
        normalize_notice_url(item.get("url") or item.get("official_url") or "")
        for item in results if isinstance(item, dict)
    }
    published_urls.discard("")
    # Keep a persistent delivery queue. Pending alerts must survive failed sends and
    # be retried on later scheduled runs; only a small batch is attempted per run.
    if not isinstance(pending, dict):
        pending = {}
        state["pending_alerts"] = pending

    # Re-evaluate held discovery notices against the actual issuing authority.
    # Older versions tagged every third-party discovery with the discovery-source
    # ID, so valid official URLs were incorrectly rejected by the queue validator.
    # Release only current, classifiable notices whose HTTPS host matches a
    # registered official source; leave every other held item untouched.
    held_recovered = 0
    for held_key, held_record in list(held.items()):
        if not isinstance(held_record, dict):
            continue
        held_item = held_record.get("item")
        if not isinstance(held_item, dict):
            continue
        held_url = str(held_item.get("url") or held_item.get("official_url") or "").strip()
        held_title = str(held_item.get("title") or "").strip()
        if not held_url or not held_title or not normalize_notice_url(held_url):
            continue
        matching_source = next(
            (entry for entry in registry["sources"]
             if entry.get("enabled", True) and not entry.get("discovery_only")
             and host_allowed(held_url, entry.get("allowed_hosts", []))),
            None,
        )
        if not matching_source:
            continue
        held_category = classify_source_title(held_title, matching_source)
        if (not held_category or is_speculative_status_title(held_title)
                or is_stale_notice(held_title, held_item.get("published", ""), held_url)):
            continue
        held_item = dict(held_item)
        held_item["source_id"] = matching_source.get("id", "")
        held_item["source_name"] = matching_source.get("name", "Official authority")
        held_item["category"] = held_category
        held_item["region"] = held_item.get("region") or matching_source.get("region", "Central")
        held_item["state"] = held_item.get("state") or matching_source.get("state", "")
        held_item["exam_category"] = held_item.get("exam_category") or matching_source.get("exam_category") or infer_exam_category(
            held_title, matching_source.get("name", ""), matching_source.get("id", ""),
            matching_source.get("state", ""),
        )
        pending.setdefault(held_key, {
            "item": held_item,
            "detected_at": held_record.get("detected_at") or held_item.get("detected_at") or now_utc(),
            "attempts": 0,
        })
        held.pop(held_key, None)
        held_recovered += 1
    if held_recovered:
        print(f"Recovered {held_recovered} valid official notice(s) from the held-review queue")

    # Restore valid notifications from the persistent Telegram delivery queue.
    # A queued item is already an official-source candidate; it must remain
    # visible on the website even when a later scan does not rediscover its URL.
    # This also repairs a feed that was emptied while checker/state.json still
    # contains pending alerts, without sending any extra Telegram messages.
    pending_restored = 0
    existing_ids = {
        str(item.get("id", "")).strip()
        for item in results if isinstance(item, dict)
    }
    existing_urls = {
        normalize_notice_url(item.get("url") or item.get("official_url") or "")
        for item in results if isinstance(item, dict)
    }
    for pending_key, pending_record in pending.items():
        if not isinstance(pending_record, dict):
            continue
        queued_item = pending_record.get("item")
        if not isinstance(queued_item, dict):
            continue
        queued_title = str(queued_item.get("title") or "").strip()
        queued_url = str(queued_item.get("url") or queued_item.get("official_url") or "").strip()
        if is_auxiliary_sbi_attachment(queued_item):
            continue
        normalized_queued_url = normalize_notice_url(queued_url)
        if not queued_title or not normalized_queued_url:
            continue

        # Older queue entries may carry a retired/renamed source_id. Resolve
        # the official authority from the URL host instead of silently leaving
        # valid Telegram alerts out of the website feed.
        source_meta = next(
            (source for source in registry["sources"]
             if str(source.get("id", "")) == str(queued_item.get("source_id", ""))
             and is_exam_alert_source(source)
             and host_allowed(queued_url, source.get("allowed_hosts", []))),
            None,
        )
        if source_meta is None:
            matching_sources = [
                source for source in registry["sources"]
                if is_exam_alert_source(source)
                and host_allowed(queued_url, source.get("allowed_hosts", []))
            ]
            if not matching_sources:
                continue
            def queued_source_specificity(source):
                return max(
                    (len(str(host)) for host in source.get("allowed_hosts", [])
                     if queued_url.lower().split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
                     .removeprefix("www.").endswith(str(host).lower().removeprefix("www."))),
                    default=0,
                )
            source_meta = max(matching_sources, key=queued_source_specificity)

        queued_id = str(queued_item.get("id") or pending_key).strip()
        if queued_id in existing_ids or normalized_queued_url in existing_urls:
            continue
        queued_item = dict(queued_item)
        queued_item["id"] = queued_id
        queued_item["source_id"] = source_meta.get("id", "")
        queued_item["source_name"] = source_meta.get("name", "Official authority")
        queued_item["source_url"] = queued_item.get("source_url") or source_meta.get("url", "")
        queued_item["category"] = classify_source_title(queued_title, source_meta)
        if not queued_item["category"] or is_speculative_status_title(queued_title):
            continue
        queued_item["region"] = queued_item.get("region") or source_meta.get("region", "Central")
        queued_item["state"] = queued_item.get("state") or source_meta.get("state", "")
        queued_item["exam_category"] = queued_item.get("exam_category") or source_meta.get(
            "exam_category",
            infer_exam_category(queued_title, source_meta.get("name", ""),
                                source_meta.get("id", ""), source_meta.get("state", "")),
        )
        detected = queued_item.get("detected_at") or pending_record.get("detected_at") or now_utc()
        results.append(build_result(queued_item, detected))
        existing_ids.add(queued_id)
        existing_urls.add(normalized_queued_url)
        pending_restored += 1
    if pending_restored:
        print(f"Recovered {pending_restored} website record(s) from the pending Telegram queue")

    # PIB has its own independent publisher and must never enter the exam-alert queue.
    # Its all-releases feed contains general government press releases, not just exams.
    sources = coalesce_sources_by_url([s for s in registry["sources"] if is_exam_alert_source(s)])
    all_alert_sources = list(sources)
    # Scheduled fast lane: check a curated set of high-priority official portals
    # every five minutes. The full registry is still scanned by the slower
    # scheduled run, manual dispatch, and code-push runs.
    source_ids_raw = os.getenv("SOURCE_IDS", "").strip()
    if source_ids_raw:
        requested_ids = {value.strip() for value in source_ids_raw.split(",") if value.strip()}
        sources = [source for source in sources if str(source.get("id", "")).strip() in requested_ids]
        matched_ids = {str(source.get("id", "")).strip() for source in sources}
        missing_ids = sorted(requested_ids - matched_ids)
        if missing_ids:
            print("WARNING: SOURCE_IDS not found in active source registry: " + ", ".join(missing_ids))
        if not sources:
            raise SystemExit("SOURCE_IDS did not match any active exam sources; refusing an empty scan.")
        print(f"Priority scan selected {len(sources)} official sources from SOURCE_IDS.")
        # Rotation: GitHub often skips the scheduled full sweep, which left the
        # other sources unchecked for 5-10 hours. Each fast scan also checks the
        # next ROTATE_EXTRA_SOURCES of them in turn, so every reachable source is
        # checked about once an hour. Sources failing repeatedly are left to the
        # full sweep. Set ROTATE_EXTRA_SOURCES to 0 to switch this off.
        rotate_count = max(0, min(int(os.getenv("ROTATE_EXTRA_SOURCES", "0") or 0), 100))
        if rotate_count:
            def _rotation_ok(source):
                record = health.get(str(source.get("id", source.get("name", ""))), {})
                return not (record.get("status") == "failed"
                            and int(record.get("fail_streak", 0) or 0) >= PARK_AFTER_FAILURES)
            others = sorted(
                (s for s in all_alert_sources
                 if str(s.get("id", "")).strip() not in requested_ids and _rotation_ok(s)),
                key=lambda s: str(s.get("id", "")),
            )
            if others:
                take = min(rotate_count, len(others))
                start = (int(time.time() // 300) * take) % len(others)
                extra = (others + others)[start:start + take]
                sources = sources + extra
                print(f"Rotation added {len(extra)} of {len(others)} other sources "
                      f"(starting at {extra[0].get('id')}).")
    candidates = []
    reported_candidates = []
    historical_candidates = []
    # Recover feed records if results.json was emptied or lost while state.json
    # still remembers previously delivered notices. Re-index them on the website
    # without sending duplicate Telegram alerts.
    recovered_candidates = []
    successful = 0
    failures = 0
    checked_at = now_utc()

    print(f"GoResultHub checker: {len(sources)} sources enabled")

    def _is_parked(source):
        # Never park a high-priority source in the five-minute fast lane.
        # Even temporarily failing portals must be retried on the next fast scan.
        if source_ids_raw:
            return False
        record = health.get(str(source.get("id", source.get("name", ""))), {})
        if record.get("status") != "failed":
            return False
        if record.get("checker_version") != CHECKER_VERSION:
            return False
        if int(record.get("fail_streak", 0) or 0) < PARK_AFTER_FAILURES:
            return False
        # A source that worked recently is merely flaky, not dead: keep scanning it
        # every run so a notice is not missed while it happens to be reachable.
        # (Skipped on GitHub's servers: "worked recently" there usually means the
        # India scanner reached it, which says nothing about reaching it from here.)
        try:
            if PARK_IGNORE_REMOTE_OK:
                raise ValueError("ignore last_ok_at written by another scanner")
            last_ok = datetime.fromisoformat(str(record.get("last_ok_at", "")).replace("Z", "+00:00"))
            if last_ok.tzinfo is None:
                last_ok = last_ok.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - last_ok < timedelta(days=3):
                return False
        except ValueError:
            pass
        try:
            last = datetime.fromisoformat(str(record.get("checked_at", "")).replace("Z", "+00:00"))
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
        except ValueError:
            return False
        return datetime.now(timezone.utc) - last < timedelta(hours=PARK_RETRY_HOURS)

    active_sources = [s for s in sources if not _is_parked(s)]
    parked_sources = [s for s in sources if _is_parked(s)]
    if parked_sources:
        print(f"Parked {len(parked_sources)} repeatedly failing sources "
              f"(retry every {PARK_RETRY_HOURS}h); scanning {len(active_sources)} active sources")
    # Parked sources keep their last failed health record and still count as failed
    # in status.json so the public health numbers stay honest and consistent.
    failures += len(parked_sources)

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        jobs = {executor.submit(fetch_source, s): s for s in active_sources}

        for future in completed_within_budget(jobs, SCAN_TIME_BUDGET_SECONDS):
            source = jobs[future]
            sid = source.get("id", source.get("name", "unknown"))

            try:
                items = future.result()
                successful += 1
                health[sid] = {
                    "status": "ok",
                    "checker_version": CHECKER_VERSION,
                    "checked_at": checked_at,
                    "last_ok_at": checked_at,
                    "new_candidates": 0,
                }

                for item in items:
                    normalized_url = normalize_notice_url(item.get("url", ""))
                    if not normalized_url:
                        continue

                    # Discovery indexes can surface official notices. Attribute
                    # state and exam filters to the issuing authority, not the
                    # discovery site (for example, a jobs index -> IBPS).
                    item_source = source_by_id.get(str(item.get("source_id", ""))) or source

                    key = hashlib.sha256(
                        normalized_url.encode("utf-8")
                    ).hexdigest()[:24]

                    # Third-party reports without a located official notice are
                    # shown as unverified leads on the website only. They are not
                    # added to the official pending queue and are never sent to Telegram.
                    if item.get("reported_only"):
                        if normalized_url in published_urls:
                            continue
                        item["id"] = key
                        item["region"] = item_source.get("region", source.get("region", "Central"))
                        item["state"] = item_source.get("state", source.get("state", ""))
                        item["exam_category"] = item_source.get("exam_category") or source.get("exam_category") or infer_exam_category(
                            item.get("title", ""), source.get("name", ""), source.get("id", ""),
                            item.get("state", ""),
                        )
                        item["detected_at"] = checked_at
                        item["reference_only"] = True
                        item["verified"] = False
                        reported_candidates.append(item)
                        continue

                    # Historical archive entries are indexed as archive records,
                    # never placed in the live alert queue.
                    if source.get("historical_archive", False):
                        if normalized_url in published_urls:
                            continue
                        item["id"] = key
                        item["region"] = item_source.get("region", "Central")
                        item["state"] = item_source.get("state", "")
                        item["exam_category"] = item_source.get("exam_category", "University Results")
                        item["archive"] = True
                        item["detected_at"] = checked_at
                        historical_candidates.append(item)
                        continue

                    # Never create a fresh alert for a notice already published
                    # on the site, even if persistent checker state is missing.
                    if normalized_url in published_urls:
                        seen.setdefault(key, {
                            "first_seen": checked_at,
                            "source_id": item.get("source_id", ""),
                            "url": item.get("url", ""),
                            "dedupe_reason": "already_present_on_website",
                        })
                        continue

                    if key in seen:
                        # A seen key is not proof that the website still contains
                        # the record. If the public feed was accidentally emptied,
                        # restore the notice from its official source without
                        # queueing another Telegram message.
                        item["id"] = key
                        item["region"] = item_source.get("region", "Central")
                        item["state"] = item_source.get("state", "")
                        item["exam_category"] = source.get(
                            "exam_category",
                            infer_exam_category(item.get("title", ""), source.get("name", ""),
                                                source.get("id", ""), item_source.get("state", "")),
                        )
                        item["detected_at"] = seen.get(key, {}).get("first_seen", checked_at)
                        item["recovered"] = True
                        recovered_candidates.append(item)
                        continue

                    if key in pending:
                        continue

                    item["id"] = key
                    item["region"] = item_source.get("region", "Central")
                    item["state"] = item_source.get("state", "")
                    item["exam_category"] = source.get(
                        "exam_category",
                        infer_exam_category(item.get("title", ""), source.get("name", ""),
                                            source.get("id", ""), item_source.get("state", "")),
                    )
                    item["detected_at"] = checked_at

                    # A URL previously held for review may be rediscovered with
                    # corrected official-source attribution or a better title.
                    # Refresh the held record instead of silently discarding it;
                    # the next run's held-review validator can then release it.
                    if key in held:
                        previous_held = held.get(key, {})
                        held[key] = {
                            **(previous_held if isinstance(previous_held, dict) else {}),
                            "item": item,
                            "detected_at": (
                                previous_held.get("detected_at", checked_at)
                                if isinstance(previous_held, dict) else checked_at
                            ),
                            "refreshed_at": checked_at,
                        }
                        print(
                            f"REFRESHED HELD NOTICE {key}: "
                            f"{item.get('source_name', source.get('name', 'official source'))} | "
                            f"{item.get('title', '')[:140]}"
                        )
                        continue

                    pending[key] = {
                        "item": item,
                        "detected_at": checked_at,
                        "attempts": 0,
                    }
                    candidates.append(item)
                    health[sid]["new_candidates"] += 1

                print(f"OK {source.get('name', sid)}: {len(items)} links scanned")

            except Exception as exc:
                failures += 1
                previous_streak = int(health.get(sid, {}).get("fail_streak", 0) or 0) \
                    if health.get(sid, {}).get("status") == "failed" else 0
                health[sid] = {
                    "status": "failed",
                    "checker_version": CHECKER_VERSION,
                    "checked_at": checked_at,
                    "fail_streak": previous_streak + 1,
                    "last_ok_at": health.get(sid, {}).get("last_ok_at", ""),
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                }
                print(f"FAIL {source.get('name', sid)}: {type(exc).__name__}: {str(exc)[:180]}")

    # Keep all previously published records; add new candidate records once.
    existing_ids = {
        str(item.get("id"))
        for item in results
        if isinstance(item, dict) and item.get("id")
    }

    published_urls = {
        normalize_notice_url(item.get("url") or item.get("official_url") or "")
        for item in results if isinstance(item, dict)
    }
    published_urls.discard("")
    for item in historical_candidates + recovered_candidates + candidates + reported_candidates:
        normalized_url = normalize_notice_url(item.get("url", ""))
        if item["id"] not in existing_ids and normalized_url not in published_urls:
            results.append(build_result(item, item["detected_at"]))
            existing_ids.add(item["id"])
            published_urls.add(normalized_url)

    # Review the persistent queue before sending. Invalid or irrelevant legacy
    # items are held for review, while valid failed deliveries remain retryable.
    source_by_name = {str(s.get("name", "")).strip().lower(): s for s in sources if s.get("name")}
    queue_held_this_run = 0
    for key in list(pending.keys()):
        record = pending.get(key, {})
        item = record.get("item", {}) if isinstance(record, dict) else {}
        if not isinstance(item, dict):
            item = {}
        if is_auxiliary_sbi_attachment(item):
            pending.pop(key, None)
            continue
        title = str(item.get("title", "")).strip()
        url = str(item.get("url", "")).strip()
        # Resolve by stable source ID first. Names can change or differ in
        # capitalization between the registry and older queued records.
        source = (
            source_by_id.get(str(item.get("source_id", "")))
            or source_by_name.get(str(item.get("source_name", "")).strip().lower())
        )
        stale_pending = is_stale_notice(title, item.get("published", ""), url)
        category = classify_source_title(title, source or {}) if title else None
        hold_reason = ""
        if not source:
            hold_reason = "Source ID/name no longer matches an enabled official source."
        elif not category or is_speculative_status_title(title):
            hold_reason = "Generic, irrelevant, speculative, or unclassifiable title."
        elif stale_pending:
            hold_reason = "Explicitly dated notice is outside the live 90-day window."
        elif not host_allowed(url, source.get("allowed_hosts", [])):
            hold_reason = "Notice URL could not be validated against its official source allowlist."

        if hold_reason:
            held[key] = {
                "item": item,
                "detected_at": record.get("detected_at", checked_at) if isinstance(record, dict) else checked_at,
                "held_at": checked_at,
                "hold_reason": hold_reason,
            }
            pending.pop(key, None)
            queue_held_this_run += 1
            print(f"ALERT QUEUE HOLD {key}: {hold_reason} | source={item.get('source_id', item.get('source_name', 'unknown'))} | title={title[:140]}")
    print(
        f"ALERT QUEUE CHECK: pending={len(pending)}, newly_held={queue_held_this_run}, "
        f"previously_held={len(held)}, candidates_this_run={len(candidates)}"
    )

    # Telegram is for *instant* alerts: send the newest notices first, skip notices that
    # have waited more than two days, and never flood the channel with the backlog of a
    # newly added source (only its newest few are posted; the rest stay on the website).
    max_pending_per_source = max(1, int(os.getenv("MAX_PENDING_PER_SOURCE", "3") or 3))
    max_pending_age_hours = max(1, int(os.getenv("MAX_PENDING_AGE_HOURS", "48") or 48))

    def _queued_at(rec):
        return str(rec.get("detected_at") or "") if isinstance(rec, dict) else ""

    def _age_hours(stamp):
        try:
            when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - when).total_seconds() / 3600
        except (TypeError, ValueError):
            return 0.0

    per_source_count = {}
    kept_pending = {}
    skipped_backlog = 0
    skipped_old = 0
    for key, rec in sorted(pending.items(), key=lambda kv: _queued_at(kv[1]), reverse=True):
        item = rec.get("item", {}) if isinstance(rec, dict) else {}
        if not isinstance(item, dict):
            item = {}
        sid = str(item.get("source_id") or item.get("source_name") or "unknown")
        per_source_count[sid] = per_source_count.get(sid, 0) + 1
        reason = ""
        if _age_hours(_queued_at(rec)) > max_pending_age_hours:
            reason = f"waited more than {max_pending_age_hours} hours; listed on website only"
            skipped_old += 1
        elif per_source_count[sid] > max_pending_per_source:
            reason = "bulk backlog from one source; listed on website only"
            skipped_backlog += 1
        if reason:
            seen[key] = {
                "first_seen": _queued_at(rec) or checked_at,
                "source_id": item.get("source_id", ""),
                "url": item.get("url", ""),
                "telegram_skipped": reason,
            }
            continue
        kept_pending[key] = rec
    pending.clear()
    pending.update(kept_pending)  # newest first
    if skipped_backlog or skipped_old:
        print(f"ALERT QUEUE TRIM: kept {len(pending)} newest; skipped {skipped_backlog} bulk-backlog "
              f"and {skipped_old} older-than-{max_pending_age_hours}h alerts (still on the website)")

    public_sent = 0
    public_attempts = 0
    # Limit attempts as well as successful deliveries. A Telegram 429 must not
    # cause the checker to hammer the API for every queued alert.
    # Drain the backlog faster while remaining below Telegram's per-chat rate.
    # Sends are still spaced by 1.1 seconds and 429 stops the batch immediately.
    max_public_alerts_per_run = max(
        1, min(int(os.getenv("MAX_PUBLIC_ALERTS_PER_RUN", "10")), 10)
    )
    # Retry valid pending alerts from previous runs as well as newly discovered
    # alerts. Failed sends therefore remain queued instead of being stranded.
    for key in list(pending.keys()):
        if TG_RATE_LIMITED:
            print('Telegram rate limited; alerts remain queued')
            break
        if public_attempts >= max_public_alerts_per_run:
            print(
                f"Public alert attempt limit reached ({max_public_alerts_per_run}); "
                f"{len(pending)} alerts remain queued"
            )
            break

        record = pending.get(key, {})
        item = record.get("item", {})
        if not isinstance(item, dict) or not item:
            pending.pop(key, None)
            continue

        # Resolve each queued notice from its own official source and URL.
        # Do not reuse loop variables from source scanning or queue validation.
        url = str(item.get("url", "")).strip()
        source = (
            source_by_id.get(str(item.get("source_id", "")))
            or source_by_name.get(str(item.get("source_name", "")).strip().lower())
        )
        if not source or not host_allowed(url, source.get("allowed_hosts", [])):
            held[key] = {
                "item": item,
                "detected_at": record.get("detected_at", checked_at),
                "held_at": checked_at,
                "hold_reason": "Queued notice URL could not be validated against its own official source allowlist.",
            }
            pending.pop(key, None)
            print("Held queued alert with missing source or invalid official URL")
            continue

        # Approved alerts must also be indexed in the public website feed.
        # Previously this queue could send a Telegram link to notice.html without
        # adding the corresponding record to site/data/results.json.
        item_id = str(item.get("id", "")).strip()
        item_title = str(item.get("title", "")).strip()
        normalized_item = dict(item)
        normalized_item["id"] = item_id or hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        normalized_item["title"] = item_title or url
        normalized_item["source_id"] = source.get("id", source.get("name", ""))
        normalized_item["source_url"] = normalized_item.get("source_url") or source.get("url", "")
        normalized_item["category"] = normalized_item.get("category") or "update"
        normalized_item["region"] = normalized_item.get("region") or source.get("region", "Central")
        normalized_item["state"] = normalized_item.get("state") or source.get("state", "")
        normalized_item["exam_category"] = normalized_item.get("exam_category") or source.get("exam_category", "")
        normalized_url = normalize_notice_url(url)
        already_indexed = any(
            isinstance(record, dict) and (
                str(record.get("id", "")) == normalized_item["id"]
                or normalize_notice_url(record.get("url") or record.get("official_url") or "") == normalized_url
            )
            for record in results
        )
        if not already_indexed:
            results.append(build_result(normalized_item, normalized_item.get("detected_at") or checked_at))
            published_urls.add(normalized_url)

        website_url = "https://goresulthub.com/notice.html?id=" + quote_plus(normalized_item["id"]) + "&q=" + quote_plus(item_title) + "&utm_source=telegram&utm_medium=channel&utm_campaign=exam_alert"
        message = (
            "🔔 GoResultHub | Exam Update\n\n"
            f"Authority: {item.get('source_name', 'Official authority')}\n"
            f"Type: {str(item.get('category', 'update')).replace('_', ' ').title()}\n"
            f"Exam year: {exam_year_from_title(item.get('title', '')) or 'Not stated in title'}\n"
            f"Notice date: {format_notice_date(item.get('published', '')) or 'Not shown on source listing'}\n\n"
            f"{item.get('title', 'New exam update')}\n\n"
            "Open GoResultHub to view the update and continue to the relevant authority website:\n"
            f"{website_url}"
        )
        keyboard = {"inline_keyboard": [[{"text": "🔎 View on GoResultHub", "url": website_url}]]}

        if not CHANNEL:
            print("TG_CHANNEL is missing; public alert remains pending")
            break

        public_attempts += 1
        if telegram_send(CHANNEL, message, reply_markup=keyboard):
            # Stay comfortably below Telegram's per-chat send rate.
            time.sleep(1.1)
            seen[key] = {
                "first_seen": record.get("detected_at", checked_at),
                "source_id": item.get("source_id", ""),
                "url": item.get("url", ""),
                "telegram_sent_at": now_utc(),
            }
            pending.pop(key, None)
            public_sent += 1
        else:
            record["attempts"] = int(record.get("attempts", 0)) + 1
            record["last_attempt_at"] = now_utc()
            pending[key] = record

    # Process explicitly approved queue items, if configured.
    approved_items = approval.get("pending", []) if isinstance(approval, dict) else []
    remaining_approved = []
    approved_attempts = 0
    max_approved_alerts_per_run = 5

    for approved_index, item in enumerate(approved_items):
        if approved_attempts >= max_approved_alerts_per_run:
            remaining_approved.extend(approved_items[approved_index:])
            print(f"Approved alert attempt limit reached ({max_approved_alerts_per_run}); remaining items stay queued")
            break
        if TG_RATE_LIMITED:
            # Preserve this item and every later item; never lose queued alerts
            # just because Telegram temporarily rate-limited this run.
            remaining_approved.extend(approved_items[approved_index:])
            break
        if not isinstance(item, dict):
            continue
        if is_auxiliary_sbi_attachment(item):
            continue

        if item.get("approved") is not True:
            remaining_approved.append(item)
            continue

        approved_title = str(item.get("title") or "").strip()
        approved_url = str(item.get("url") or item.get("official_url") or "").strip()
        if is_stale_notice(approved_title, item.get("published", ""), approved_url):
            print("Dropped outdated pre-approved Telegram alert: " + approved_title[:140])
            continue

        source = next(
            (s for s in sources if s.get("name") == item.get("source_name")),
            None,
        )
        url = str(item.get("url", "")).strip()

        if not source or not host_allowed(url, source.get("allowed_hosts", [])):
            print("Approved item rejected: URL/source mismatch")
            remaining_approved.append(item)
            continue

        if not CHANNEL:
            remaining_approved.append(item)
            continue

        # Approved-queue alerts must be present in the website feed BEFORE
        # Telegram delivery. The pending-alert path already does this; this
        # approved path previously only updated timestamps on existing records,
        # allowing Telegram-only alerts that the website could not find.
        approved_url = normalize_notice_url(url)
        approved_item = dict(item)
        approved_item["id"] = str(approved_item.get("id") or hashlib.sha256(approved_url.encode("utf-8")).hexdigest()[:24])
        approved_item["title"] = approved_title
        approved_item["url"] = url
        approved_item["source_id"] = source.get("id", "")
        approved_item["source_name"] = source.get("name", approved_item.get("source_name", "Official authority"))
        approved_item["source_url"] = approved_item.get("source_url") or source.get("url", "")
        approved_item["category"] = approved_item.get("category") or classify_source_title(approved_title, source) or "notification"
        approved_item["region"] = approved_item.get("region") or source.get("region", "Central")
        approved_item["state"] = approved_item.get("state") or source.get("state", "")
        approved_item["exam_category"] = approved_item.get("exam_category") or source.get(
            "exam_category",
            infer_exam_category(approved_title, source.get("name", ""), source.get("id", ""), source.get("state", "")),
        )
        indexed_result = next(
            (record for record in results if isinstance(record, dict) and (
                str(record.get("id", "")) == approved_item["id"]
                or normalize_notice_url(record.get("url") or record.get("official_url") or "") == approved_url
            )),
            None,
        )
        if indexed_result is None:
            indexed_result = build_result(approved_item, approved_item.get("detected_at") or now_utc())
            results.append(indexed_result)
            print("Indexed approved Telegram alert on website feed: " + approved_title[:120])

        website_url = "https://goresulthub.com/notice.html?id=" + quote_plus(approved_item["id"]) + "&q=" + quote_plus(approved_title) + "&utm_source=telegram&utm_medium=channel&utm_campaign=exam_alert"
        message = (
            "📢 GoResultHub | Exam Update\n\n"
            f"Authority: {item['source_name']}\n"
            f"Type: {str(item.get('category', 'update')).replace('_', ' ').title()}\n"
            f"Exam year: {exam_year_from_title(item.get('title', '')) or 'Not stated in title'}\n"
            f"Notice date: {format_notice_date(item.get('published', '')) or 'Not shown on source listing'}\n\n"
            f"{item.get('title', '')}\n\n"
            "Open GoResultHub to view the update and continue to the relevant authority website:\n"
            f"{website_url}"
        )
        keyboard = {"inline_keyboard": [[{"text": "🔎 View on GoResultHub", "url": website_url}]]}

        approved_attempts += 1
        if not telegram_send(CHANNEL, message, reply_markup=keyboard):
            remaining_approved.append(item)
        else:
            # Approved-queue alerts also need a delivery timestamp in the public
            # feed; otherwise Chrome can announce them while the homepage keeps
            # sorting them by their older original detection time.
            delivered_at = now_utc()
            sent_url = normalize_notice_url(url)
            if sent_url:
                for result_item in results:
                    if not isinstance(result_item, dict):
                        continue
                    result_url = normalize_notice_url(result_item.get("url") or result_item.get("official_url") or "")
                    if result_url == sent_url:
                        result_item["telegram_sent_at"] = delivered_at
            time.sleep(1.1)

    # Mirror successful Telegram delivery timestamps into the public feed so the
    # website can notify visitors when an older queued alert is actually delivered.
    sent_by_url = {}
    for delivery in seen.values():
        if not isinstance(delivery, dict) or not delivery.get("telegram_sent_at"):
            continue
        delivery_url = normalize_notice_url(delivery.get("url", ""))
        if delivery_url:
            sent_by_url[delivery_url] = delivery["telegram_sent_at"]
    for result_item in results:
        if not isinstance(result_item, dict):
            continue
        result_url = normalize_notice_url(result_item.get("url") or result_item.get("official_url") or "")
        if result_url in sent_by_url:
            result_item["telegram_sent_at"] = sent_by_url[result_url]

    # Backfill the two OSSTET answer-key alerts already sent to Telegram
    # before delivery timestamps were added to approved-queue records. The
    # channel screenshot shows both at 17:11 IST on 2026-10-20 (11:41 UTC).
    osstet_sent_at = "2026-10-20T11:41:00+00:00"
    osstet_backfilled = 0
    for result_item in results:
        if not isinstance(result_item, dict):
            continue
        title_value = str(result_item.get("title") or result_item.get("exam") or "").upper()
        source_value = str(result_item.get("source_name") or result_item.get("authority") or "").upper()
        if "OSSTET" in title_value and "ANSWER KEY" in title_value and "ODISHA" in (source_value + " " + title_value):
            if not result_item.get("telegram_sent_at"):
                result_item["telegram_sent_at"] = osstet_sent_at
                osstet_backfilled += 1
    if osstet_backfilled:
        print(f"Backfilled Telegram delivery time for {osstet_backfilled} existing OSSTET answer-key feed record(s)")

    # Never let a successful-but-empty scrape replace the public exam feed.
    # If no trustworthy records can be recovered or discovered, fail this run
    # before writing results.json so the workflow cannot publish a blank feed.
    if not results:
        raise SystemExit(
            "Refusing to publish an empty exam feed: no existing records, pending "
            "queue records, or new official-source notices were available. "
            "Check source scan logs and checker/state.json before retrying."
        )

    # Save data only after the run's work is complete.
    state.update({
        "last_run": checked_at,
        "last_run_failures": failures,
        "last_run_successful_sources": successful,
        "last_run_new_candidates": len(candidates),
        "last_run_recovered_records": len(recovered_candidates),
        "last_run_public_posts": public_sent,
        "pending_alert_count": len(pending),
        "held_for_review_count": len(held),
        "source_registry_count": len(sources),
    })

    # A final safety pass also covers restored queue entries and candidates.
    results = dedupe_same_title_same_source(deduplicate_published_results(results))
    # A valid pre-dedupe list is not enough: never overwrite the public feed
    # if URL validation/deduplication removes every record.
    if not results:
        raise SystemExit(
            "Refusing to publish an empty exam feed after canonical URL validation. "
            "Existing published data is preserved; inspect candidate URLs and checker logs."
        )
    save_json("checker/state.json", state)
    save_json("checker/approved.json", {"pending": remaining_approved})
    save_json("site/data/results.json", results)
    # Keep the legacy /results.json URL synchronized for older links and
    # integrations. The website itself reads /data/results.json.
    save_json("site/results.json", results)
    failure_types = {}
    for source_health in health.values():
        if source_health.get("status") != "failed":
            continue
        error = str(source_health.get("error", "Unknown"))
        kind = error.split(":", 1)[0] or "Unknown"
        failure_types[kind] = failure_types.get(kind, 0) + 1
    failure_breakdown = ", ".join(
        f"{kind}: {count}"
        for kind, count in sorted(failure_types.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    ) or "none"

    held_reason_counts = {}
    for held_record in held.values():
        reason = str(held_record.get("hold_reason") or "Unspecified hold reason") if isinstance(held_record, dict) else "Invalid held record"
        held_reason_counts[reason] = held_reason_counts.get(reason, 0) + 1
    held_reason_summary = ", ".join(
        f"{reason}: {count}"
        for reason, count in sorted(held_reason_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    ) or "none"

    # Public, non-sensitive health snapshot for the website live status panel.
    save_json("site/data/status.json", {
        "last_checked_at": now_utc(),
        "scan_started_at": checked_at,
        "sources_enabled": len(sources),
        "sources_succeeded": successful,
        "sources_failed": failures,
        "new_candidates": len(candidates),
        "recovered_records": len(recovered_candidates),
        "telegram_posts_sent": public_sent,
        "alerts_pending": len(pending),
        "alerts_held_for_review": len(held),
        "held_alert_reasons": held_reason_counts,
        "status": "healthy" if successful > 0 and failures == 0 else ("partial" if successful > 0 else "unavailable"),
        "failure_types": failure_breakdown,
        # Small, safe diagnostic sample makes recurring source failures actionable
        # without exposing full URLs, response bodies, credentials, or request headers.
        "failed_source_samples": [
            {
                "source_id": sid,
                "error_type": str(source_health.get("error", "Unknown")).split(":", 1)[0][:60],
            }
            for sid, source_health in sorted(health.items())
            if source_health.get("status") == "failed"
        ][:200],
        "note": "Diagnostic list includes up to 200 failed source IDs and error types. Source IDs are safe identifiers; no credentials, response bodies, or request headers are exposed."

    })

    summary = (
        "GoResultHub | CHECKER SUMMARY\n\n"
        f"Checked (UTC): {checked_at}\n"
        f"Official sources enabled: {len(sources)}\n"
        f"Sources scanned successfully: {successful}\n"
        f"Sources not scanned: {failures}\n"
        f"Failure types: {failure_breakdown}\n"
        f"New candidate links: {len(candidates)}\n"
        f"Website records recovered: {len(recovered_candidates)}\n"
        f"Main-channel alerts sent: {public_sent}\n"
        f"Alerts pending delivery: {len(pending)}\n"
        f"Older alerts held for review: {len(held)}\n"
        f"Top hold reasons: {held_reason_summary}\n"
    )

    if failures:
        summary += "\nSome official sites timed out, blocked automated access, or had DNS/TLS issues. See workflow logs for per-source details.\n"

    if ADMIN and not TG_RATE_LIMITED:
        telegram_send(ADMIN, summary)
    elif ADMIN and TG_RATE_LIMITED:
        print('Telegram summary skipped because Telegram rate-limited this run')
    else:
        print("TG_ADMIN missing; private summary not sent")

    print(summary)

    if sources and successful == 0:
        raise SystemExit("No official sources could be checked successfully")


if __name__ == "__main__":
    main()
