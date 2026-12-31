#!/usr/bin/env python3
"""Generate crawlable GoResultHub detail pages and an up-to-date XML sitemap.

Only GoResultHub's own feed metadata is rendered. Issuing-authority URLs remain
external links; no third-party article text is copied.
"""
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quality import is_non_exam_notice, is_personal_phd_result, is_vague_title  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://goresulthub.com"
HUB_CATEGORIES = {"result", "merit_list", "cutoff", "admit_card", "answer_key", "notification", "exam_schedule"}
YEAR = datetime.now(timezone.utc).year
HUBS = [
    # slug, categories, H1, title tag, meta description, blurb
    ("latest-results.html", {"result", "merit_list", "cutoff"}, "Latest Exam Results",
     f"Latest Exam Results {YEAR}, Merit Lists & Cut Offs | GoResultHub",
     f"Latest exam results {YEAR} for UPSC, SSC, railway, banking, state PSC and board exams, with merit lists, cut offs and official result links.",
     "Newest results, merit lists and cutoffs detected on official examination websites."),
    ("admit-cards.html", {"admit_card"}, "Latest Admit Cards & Hall Tickets",
     f"Admit Card {YEAR}: Latest Hall Tickets & Call Letters | GoResultHub",
     f"Latest admit cards {YEAR} for government and entrance exams: hall tickets, call letters and city slips, with official download links.",
     "Admit cards, hall tickets and call letters as soon as they appear on official sites."),
    ("answer-keys.html", {"answer_key"}, "Latest Answer Keys & Response Sheets",
     f"Answer Key {YEAR}: Latest Provisional & Final Keys | GoResultHub",
     f"Latest answer keys {YEAR} and response sheets from SSC, UPSC, NTA, railways and state boards, with objection dates and official links.",
     "Provisional and final answer keys with links to the issuing authority."),
    ("latest-jobs.html", {"notification"}, "Latest Government Job Notifications",
     f"Latest Govt Jobs {YEAR}: Recruitment Notifications | GoResultHub",
     f"Latest government job notifications {YEAR} from central and state recruitment boards: vacancies, corrections and last dates, with official links.",
     "Recruitment notifications published by official authorities."),
    ("latest-admissions.html", HUB_CATEGORIES, "Latest Admissions & Counselling",
     f"Admissions {YEAR}: Counselling, Entrance & Merit Lists | GoResultHub",
     f"Admission notices {YEAR} from universities and entrance exams: counselling rounds, merit lists and last dates, with official links.",
     "Admission, counselling and entrance notices from universities and exam bodies."),
    ("latest-exam-dates.html", {"exam_schedule"}, "Latest Exam Dates & Schedules",
     f"Exam Dates {YEAR}: Latest Schedules & Date Sheets | GoResultHub",
     f"Latest exam dates {YEAR}: schedules, date sheets, postponements and interview dates from official exam bodies.",
     "Exam dates, date sheets, changes and interview schedules from official sites."),
]
ADMISSION_RE = re.compile(r"admission|counsel+ing|ph\.?d|entrance", re.I)


def in_hub(hub, item):
    """Which list page an item belongs to. Admission notices stay out of the jobs page."""
    if str(item.get("category") or "") not in hub[1]:
        return False
    admission = bool(ADMISSION_RE.search(str(item.get("title") or "")))
    if hub[0] == "latest-admissions.html":
        return admission
    if hub[0] == "latest-jobs.html":
        return not admission
    return True


# Pages that most students search for, linked from every hub so Google finds them quickly.
POPULAR = [
    ("upsc-cse-2026.html", "UPSC result"), ("ssc-cgl-2026.html", "SSC CGL result"), ("exam-ssc-chsl.html", "SSC CHSL result"),
    ("exam-ssc-gd-constable.html", "SSC GD result"), ("rrb-ntpc-2026.html", "RRB NTPC result"), ("ibps-po-2026.html", "IBPS PO result"),
    ("sbi-po-2026.html", "SBI PO result"), ("exam-ctet.html", "CTET result"), ("exam-ugc-net.html", "UGC NET result"),
    ("exam-cbse-board.html", "CBSE result"), ("ca-exam-january-2027.html", "CA result"), ("states-exam-results.html", "State-wise results"),
]
BASE_SITEMAP = [
    "/", "/latest-results.html", "/admit-cards.html", "/answer-keys.html", "/latest-jobs.html", "/state.html", "/how-to-check-exam-results.html",
    "/percentile-and-normalisation-guide.html", "/document-verification-checklist.html",
    "/about.html", "/contact.html",
    "/editorial-policy.html", "/privacy.html", "/disclaimer.html", "/terms.html",
    "/guides.html", "/how-to-check-upsc-result.html", "/ibps-po-clerk-selection-process.html",
    "/how-to-check-ca-exam-result.html", "/ielts-score-guide.html", "/gre-score-guide.html",
    "/gmat-score-guide.html", "/result-website-not-opening.html", "/ibps-po-2026.html",
    "/ssc-cgl-2026.html", "/upsc-cse-2026.html", "/sbi-po-2026.html", "/rrb-ntpc-2026.html",
    "/jee-main-2027.html", "/neet-ug-2027.html", "/cuet-ug-2027.html", "/gate-2027.html",
    "/cat-2026.html", "/ca-exam-january-2027.html", "/cbse-board-exam-2027.html",
]

def esc(value):
    return html.escape(str(value or "").strip(), quote=True)

def safe_https(value):
    value = str(value or "").strip()
    try:
        parsed = urlparse(value)
        return value if parsed.scheme == "https" and parsed.netloc else ""
    except Exception:
        return ""

def item_href(item):
    """Where a listed notice should open: the official page when the feed has one,
    otherwise GoResultHub's notice viewer. No separate page is made per notice."""
    for key in ("url", "official_url", "application_url", "apply_url", "portal_url", "source_url"):
        link = safe_https(item.get(key))
        if link:
            return link
    return "notice.html?id=" + quote(str(item.get("id") or ""), safe="")

def item_link(item, text, absolute=False):
    href = item_href(item)
    if href.startswith("https://"):
        return f'<a href="{esc(href)}" target="_blank" rel="nofollow noopener">{text}</a>'
    return f'<a href="{esc(href)}">{text}</a>'

def item_abs_url(item):
    href = item_href(item)
    return href if href.startswith("https://") else f"{BASE}/{href}"

ADSENSE_CLIENT = "ca-pub-1349514866763498"
AD_MARK = "google-adsense-account"
AD_HEAD = ('<meta name="google-adsense-account" content="' + ADSENSE_CLIENT + '">'
           '<script>(function(){var p=null;try{p=JSON.parse(localStorage.getItem("grh_cookie_preferences")||"null")}catch(e){}'
           'window.adsbygoogle=window.adsbygoogle||[];if(!(p&&p.ads===true)){window.adsbygoogle.requestNonPersonalizedAds=1}})();</script>'
           '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + ADSENSE_CLIENT +
           '" crossorigin="anonymous" data-grh-adsense="true"></script>')
AD_SKIP = {"admin.html", "go.html", "privacy-policy.html", "404.html"}

def add_ad_code_text(text):
    if AD_MARK in text or "</head>" not in text:
        return text
    if re.search(r'<meta name="robots" content="noindex', text):
        return text
    return text.replace("</head>", AD_HEAD + "</head>", 1)

def add_ad_code():
    """Put the AdSense tag in the head of every public page so Google can find it."""
    changed = 0
    for path in SITE.rglob("*.html"):
        if path.name in AD_SKIP or "updates" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        new = add_ad_code_text(text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"AdSense tag added to {changed} pages")

def safe_json(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))

def date_value(value):
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).date().isoformat()
    except (TypeError, ValueError):
        return ""

BOILERPLATE = "potential update detected"
NAV_RE = re.compile(r"accreditations?|mandatory disclosure|syllabus|time table|prospectus|scholarships?|about us|contact us|\bfaq\b|\bhome\b|\bnba\b|iso certificate", re.I)
NOISE_RE = re.compile(r"open_in_new|\bhome\b.*\babout us\b|\bcontact us\b.*\bfaq\b", re.I)

JUNK_TITLE_RE = re.compile(r"organization name|registration starts from ends on|^\s*s\.?\s*no\b|^\W*\d+\W*$", re.I)

def is_boilerplate(item):
    return BOILERPLATE in str(item.get("description") or "").lower()

def age_days(item):
    stamp = date_value(item.get("detected_at") or item.get("published"))
    if not stamp:
        return 9999
    try:
        return (datetime.now(timezone.utc).date() - datetime.fromisoformat(stamp).date()).days
    except ValueError:
        return 9999

def is_indexable(item):
    """Auto-detected update pages stay visible to visitors,
    but are kept out of Google's index and the sitemap."""
    return False

def is_live_item(item):
    title = str(item.get("title") or item.get("exam") or "").strip()
    ident = str(item.get("id") or "")
    if item.get("archive") or item.get("reported_only") or ident.startswith("pib-"):
        return False
    if str(item.get("category") or "") not in HUB_CATEGORIES:
        return False
    if is_non_exam_notice(title) or is_vague_title(title) or is_personal_phd_result(title):
        return False
    nav_hits = len(NAV_RE.findall(title))
    return 8 <= len(title) <= 200 and not NOISE_RE.search(title) and nav_hits < 3

def dedupe_by_title(items):
    """Keep the newest item per normalised title (input must be newest-first)."""
    seen, out = set(), []
    for it in items:
        key = re.sub(r"[^a-z0-9]+", " ", str(it.get("title") or it.get("exam") or "").lower()).strip()
        if key and key not in seen:
            seen.add(key)
            out.append(it)
    return out

def sort_key(item):
    return str(item.get("detected_at") or item.get("published") or "")

def title_words(value, limit=60):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(value) <= limit:
        return value
    cut = value[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut

def short(value, limit):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value if len(value) <= limit else value[:limit - 1].rstrip() + "…"

GUIDANCE = {
    "Result": ("What to do with a result notice", [
        "Open the official link and look for your roll number, registration number or name, depending on how the authority lists results.",
        "Download and save the result or scorecard. Links can expire or be replaced.",
        "Check the notice for the next step: counselling, document verification, interview or application for the next stage.",
        "Note the last dates mentioned. Missing a deadline after a result is the most common reason candidates lose a seat."],
        [("Do I need to log in to see this result?", "It depends on the authority. Some publish a PDF of roll numbers, others need your roll number and date of birth on their portal."),
         ("Where can I find cut-off marks?", "Cut-offs are usually in the result notice or published later on the authority's website.")],
        "how-to-check-upsc-result.html", "How to check the UPSC result"),
    "Merit List": ("What to do with a merit list", [
        "Search for your name or roll number in the official list and note your rank or category position.",
        "Read the notice for the next stage and the documents you must bring.",
        "Keep a copy of the list and any call letter link.",
        "Follow only the official website for counselling or interview dates."],
        [("Is a place on the merit list a final selection?", "Not always. Many lists are provisional and are followed by document verification or an interview."),
         ("Who can I contact about errors in the list?", "Use the helpdesk or grievance details on the official website.")],
        "result-website-not-opening.html", "Result website not opening? What to do"),
    "Admit Card": ("What to do with an admit card", [
        "Download it only from the official link and check your name, photograph, exam date, time and centre.",
        "Print it clearly. Carry a valid photo ID as required by the notice.",
        "Read the exam-day instructions: reporting time, items not allowed and dress code.",
        "If any detail is wrong, contact the authority's helpdesk well before the exam."],
        [("What should I carry on exam day?", "Your printed admit card and a valid photo ID, plus anything the notice lists. Check the instructions on the official website."),
         ("What if the admit card link is not opening?", "Try again later, use an alternative link on the official notice, and avoid unofficial sites.")],
        "result-website-not-opening.html", "Result website not opening? What to do"),
    "Answer Key": ("What to do with an answer key", [
        "Compare your marked responses with the key and calculate your likely score using the official marking scheme.",
        "Check whether it is a provisional or a final key.",
        "If you plan to raise an objection, note the last date and fee, if any, on the official notice.",
        "Keep your question paper and response sheet ready."],
        [("Is the answer key final?", "Provisional keys can change after objections. The notice says whether a key is provisional or final."),
         ("How do I challenge an answer?", "Follow the objection process and deadline given on the official website.")],
        "how-to-check-exam-results.html", "How to check exam results"),
    "Notification": ("What to do with a notification", [
        "Read the full official notice for eligibility, age limit, vacancies, fees and dates.",
        "Note the last date to apply and any date for correction of the form.",
        "Keep your documents, photograph and signature ready in the required format.",
        "Apply only on the official website and never pay anyone to apply for you."],
        [("How do I know I am eligible?", "Eligibility, age limits and qualifications are listed in the official notification. Read it fully before applying."),
         ("Can I apply through another website?", "No. Apply only through the portal named in the official notice.")],
        "ibps-po-clerk-selection-process.html", "IBPS selection process guide"),
    "Exam Schedule": ("What to do with an exam schedule", [
        "Note your exam date, shift and subject, and check whether the schedule is tentative.",
        "Watch the official site for the admit card, usually released a few days before the exam.",
        "Plan travel to the exam city early if the notice says city slips are released first.",
        "Follow only the official website for changes."],
        [("Can the exam date change?", "Yes. Authorities sometimes revise dates. Check the official website for the latest notice."),
         ("When will the admit card come out?", "Usually a few days before the exam, as announced by the authority.")],
        "how-to-check-exam-results.html", "How to check exam results"),
}
GUIDANCE["Cutoff"] = GUIDANCE["Result"]


def guidance_html(category):
    title, steps, faqs, link, label = GUIDANCE.get(category, GUIDANCE["Notification"])
    lis = "".join(f"<li>{esc(x)}</li>" for x in steps)
    qa = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faqs)
    return (f"<h2>{esc(title)}</h2><ul>{lis}</ul><h2>Quick answers</h2><div class=\"faq\">{qa}</div>"
            f'<p>Related guide: <a href="../{link}">{esc(label)}</a> &middot; <a href="../guides.html">All student guides</a></p>')


def render_detail(item, related=None):
    ident = str(item.get("id") or "").strip()
    title = str(item.get("title") or item.get("exam") or "Exam update").strip()
    if not ident or not re.fullmatch(r"[A-Za-z0-9_-]{6,80}", ident):
        return ""
    canonical = f"{BASE}/updates/{ident}.html"
    authority = str(item.get("source_name") or item.get("authority") or "Issuing authority").strip()
    category = str(item.get("category") or "notification").replace("_", " ").title()
    state = str(item.get("state") or item.get("region") or "All India").strip()
    detected = str(item.get("detected_at") or "").strip()
    published = str(item.get("published") or "").strip()
    official = safe_https(item.get("url") or item.get("official_url"))
    portal = safe_https(item.get("source_url"))
    application = safe_https(item.get("application_url") or item.get("apply_url") or item.get("registration_url") or item.get("portal_url"))
    is_pdf = lambda value: bool(value and re.search(r"\.pdf(?:$|[?#])", value, re.I))
    pdf_notice = official if is_pdf(official) else ""
    # Prefer an official application/HTML page over a PDF as the primary action.
    primary = application or (portal if is_pdf(official) and portal and not is_pdf(portal) else official) or portal
    secondary_portal = portal if portal and portal != primary else ""
    description = str(item.get("description") or "").strip()
    if not description or BOILERPLATE in description.lower():
        when = date_value(detected) or "recently"
        description = (f"{authority} has listed \u201c{short(title, 140)}\u201d in its {category.lower()} section. "
                       f"GoResultHub detected this listing on {when}. Open the official link to read the full notice "
                       f"and confirm dates, eligibility and instructions.")
    description = short(re.sub(r"\s+", " ", description), 155)
    published_date = date_value(published) or date_value(detected)
    robots = "index,follow,max-image-preview:large" if is_indexable(item) else "noindex,follow"
    schema = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": short(title, 110),
        "description": description,
        "mainEntityOfPage": canonical,
        "url": canonical,
        "inLanguage": "en-IN",
        "articleSection": category,
        "isPartOf": {"@type": "WebSite", "name": "GoResultHub", "url": BASE + "/"},
        "datePublished": published_date or None,
        "dateModified": date_value(detected) or published_date or None,
        "author": {"@type": "Organization", "name": "GoResultHub", "url": BASE + "/"},
        "publisher": {"@type": "Organization", "name": "GoResultHub", "url": BASE + "/"},
    }
    schema_text = safe_json({k: v for k, v in schema.items() if v is not None})
    crumbs_text = safe_json({
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": category, "item": canonical},
        ]})
    related_html = ""
    if related:
        rows = "".join(f'<li><a href="{esc(str(r.get("id")))}.html">{esc(short(r.get("title") or r.get("exam"), 120))}</a></li>'
                       for r in related)
        related_html = f'<h2>More recent exam updates</h2><ul class="seo-related">{rows}</ul>'
    title_tag = title_words(title, 62)
    official_link = (f'<a class="seo-primary" href="{esc(primary)}" rel="nofollow noopener">'
                     + ("Open official application / webpage ↗" if application or (primary and primary != official) else "Open official notice / result ↗") + "</a>" if primary else "")
    pdf_link = (f'<a class="seo-secondary" href="{esc(pdf_notice)}" rel="nofollow noopener">Download official PDF notice ↗</a>'
                if pdf_notice and pdf_notice != primary else "")
    portal_link = (f'<a class="seo-secondary" href="{esc(secondary_portal)}" rel="nofollow noopener">Visit authority website ↗</a>'
                   if secondary_portal else "")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title_tag)} | GoResultHub</title><meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}"><link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image"><meta property="og:image" content="{BASE}/og-image.png"><meta name="twitter:image" content="{BASE}/og-image.png"><meta name="twitter:title" content="{esc(title)}">
<script type="application/ld+json">{schema_text}</script>
<script type="application/ld+json">{crumbs_text}</script>
<link rel="icon" type="image/svg+xml" href="../favicon.svg"><link rel="stylesheet" href="../styles.css">
<style>
.seo-wrap{{max-width:960px;margin:32px auto 56px;padding:0 18px}}
.seo-card{{background:#fff;border:1px solid #dce6f2;border-radius:19px;padding:clamp(22px,4vw,42px);box-shadow:0 10px 28px #153b6b0b}}
.seo-kicker{{color:#2c67a9;font-size:.75rem;font-weight:900;letter-spacing:.12em}}
.seo-card h1{{font-size:clamp(1.8rem,4vw,2.7rem);line-height:1.15;color:#17345b;margin:12px 0}}
.seo-summary{{font-size:1.04rem;line-height:1.75;color:#536780}}
.seo-meta{{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0}}
.seo-chip{{background:#f2f7ff;border:1px solid #dce7f5;border-radius:999px;padding:7px 11px;font-size:.8rem;color:#214e87;font-weight:750}}
.seo-actions{{display:flex;flex-wrap:wrap;gap:10px;margin:22px 0}}
.seo-actions a{{display:inline-flex;padding:13px 16px;border-radius:11px;font-weight:850;text-decoration:none}}
.seo-primary{{background:#174f9c;color:#fff!important}} .seo-secondary{{background:#edf4ff;color:#174f9c;border:1px solid #d6e5fb}}
.seo-note{{background:#f5f8fc;border:1px solid #e0e8f2;border-radius:12px;padding:14px;color:#4d617a;line-height:1.7}}
.seo-related{{line-height:1.9;padding-left:20px}}.seo-related a{{color:#174f9c;font-weight:700}}
.seo-muted{{font-size:.86rem;line-height:1.65;color:#6b7b90;margin-top:24px}}
</style></head><body>
<header class="top"><a class="brand" href="../"><span class="logo">GR</span><span>GoResultHub<small>Exam updates with links to official websites</small></span></a><nav><a href="../#updates">Latest updates</a><a href="../guides.html">Guides</a><a href="../state.html">Browse states</a><a href="../about.html">About</a></nav></header>
<main class="seo-wrap"><p class="seo-kicker">GORESULTHUB · {esc(category.upper())}</p>
<article class="seo-card"><p><a href="../">Home</a> / <a href="../#updates">Latest updates</a> / {esc(category)}</p>
<h1>{esc(title)}</h1><p class="seo-summary">{esc(description)}</p>
<div class="seo-meta"><span class="seo-chip">{esc(category)}</span><span class="seo-chip">{esc(authority)}</span><span class="seo-chip">{esc(state)}</span></div>
<div class="seo-note"><b>Detected by GoResultHub:</b> {esc(detected or "Date not recorded")}<br>
<b>Publication date:</b> {esc(published or "Not separately shown by the issuing authority")}<br><b>Source:</b> {esc(authority)}</div>
<div class="seo-actions">{official_link}{pdf_link}{portal_link}<a class="seo-secondary" href="../#updates">More exam updates</a></div>
{guidance_html(category)}
{related_html}
<p class="seo-muted">GoResultHub is an independent information directory and is not affiliated with any government, board, university or recruitment authority. Detection time means when GoResultHub indexed this listing, not necessarily when the authority published it. Always verify details on the issuing authority's website.</p>
</article></main>
<footer><div><a class="brand footbrand" href="../"><span class="logo">GR</span><span>GoResultHub<small>Exam updates with links to official websites</small></span></a><p>Exam updates and links to issuing authorities.</p></div><div class="footlinks"><a href="../privacy.html">Privacy</a><a href="../terms.html">Terms</a><a href="../disclaimer.html">Disclaimer</a></div><p class="copyright">© GoResultHub</p></footer>
<script src="../cookie-consent.js" defer></script><script src="../monetization.js" defer></script>
</body></html>
"""

def hub_nav(prefix=""):
    links = "".join(f'<a href="{prefix}{slug}">{esc(h1)}</a>' for slug, _c, h1, *_r in HUBS)
    return f'<nav class="seo-hubnav" aria-label="Browse by type">{links}</nav>'

HUB_INTRO = {
    "latest-results.html": "A result notice is the official announcement that an exam result, merit list or cut-off has been published. Most authorities publish a PDF of roll numbers or a login page where you enter your roll number and date of birth. Open the official link, save your result, and read the notice for the next step such as counselling, document verification or interview. New to this? Start with our guides on how to check the <a href=\"how-to-check-upsc-result.html\">UPSC</a>, <a href=\"ibps-po-clerk-selection-process.html\">IBPS</a> and <a href=\"how-to-check-ca-exam-result.html\">CA</a> results.",
    "admit-cards.html": "An admit card (hall ticket) is your entry pass for the exam. Download it only from the official link, check your name, photograph, date, time and centre, and carry a printed copy with a valid photo ID. If any detail is wrong, contact the authority helpdesk early. If the site is slow, see our guide on <a href=\"result-website-not-opening.html\">what to do when a website is not opening</a>.",
    "answer-keys.html": "Answer keys let you estimate your score after an exam. A provisional key can change after candidates raise objections, while a final key is used for the result. Compare your responses with the key, apply the official marking scheme, and note the objection deadline and fee if you plan to challenge an answer.",
    "latest-jobs.html": "Recruitment notifications explain who can apply, the vacancies, the age limit, the fee and the last date. Read the full official notice before you apply, keep your documents ready, and apply only on the official website named in the notice. Never pay an agent to submit an application. For selection stages, see our <a href=\"ibps-po-clerk-selection-process.html\">IBPS selection process guide</a>.",
    "latest-admissions.html": "Admission notices cover application windows, merit lists, counselling rounds and document checks. Before each round, confirm three things in the official notice: the last date, the fee, and the documents you must bring or upload. Missing the reporting date usually means losing the seat, even if your name is on the list.",
    "latest-exam-dates.html": "Exam dates can change after they are announced, so check the official notice again a few days before you travel. A schedule normally gives the date and shift, while your centre and reporting time come later on the city slip or <a href=\"admit-cards.html\">admit card</a>.",
}


def popular_links():
    links = "".join(f'<a href="{u}">{esc(t)}</a>' for u, t in POPULAR if (SITE / u).exists() or u.startswith(("exam-", "states-")))
    return f'<h2 style="font-size:1.1rem;margin:22px 0 6px">Popular result pages</h2><nav class="seo-hubnav" aria-label="Popular exams">{links}</nav>'


def hub_intro(slug):
    text = HUB_INTRO.get(slug, "")
    return f'<p class="seo-intro">{text}</p>' if text else ""


def render_hub(hub, items):
    slug, _cats, h1, title_tag, meta, blurb = hub
    canonical = f"{BASE}/{slug}"
    rows = []
    for it in items:
        when = date_value(it.get("detected_at") or it.get("published"))
        auth = it.get("source_name") or it.get("authority") or "Official source"
        rows.append('<li>' + item_link(it, esc(short(clean_title(it.get("title") or it.get("exam")) or it.get("title"), 150))) +
                    f'<small>{esc(short(auth, 60))}' + (f" · {esc(when)}" if when else "") + "</small></li>")
    item_list = safe_json({
        "@context": "https://schema.org", "@type": "ItemList", "name": h1, "url": canonical,
        "itemListElement": [{"@type": "ListItem", "position": i + 1,
                             "url": item_abs_url(it),
                             "name": short(it.get("title") or it.get("exam"), 110)}
                            for i, it in enumerate(items[:25])]})
    today = datetime.now(timezone.utc).strftime("%d %B %Y")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title_tag)}</title><meta name="description" content="{esc(meta)}">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title_tag)}"><meta property="og:description" content="{esc(meta)}"><meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image"><meta property="og:image" content="{BASE}/og-image.png"><meta name="twitter:image" content="{BASE}/og-image.png"><script type="application/ld+json">{item_list}</script>
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">
<style>.seo-wrap{{max-width:960px;margin:32px auto 56px;padding:0 18px}}.seo-card{{background:#fff;border:1px solid #dce6f2;border-radius:19px;padding:clamp(22px,4vw,42px)}}
.seo-card h1{{font-size:clamp(1.7rem,4vw,2.5rem);color:#17345b;margin:8px 0}}.seo-intro{{background:#f5f8fc;border:1px solid #e0e8f2;border-radius:12px;padding:14px 16px;line-height:1.7;color:#3c506b}}.seo-intro a{{font-weight:700}}.seo-hubnav{{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}}
.seo-hubnav a{{background:#edf4ff;border:1px solid #d6e5fb;border-radius:999px;padding:7px 12px;font-weight:750;font-size:.85rem;color:#174f9c;text-decoration:none}}
.seo-list{{list-style:none;padding:0;margin:18px 0}}.seo-list li{{padding:12px 0;border-bottom:1px solid #e6edf6}}
.seo-list a{{font-weight:800;color:#174f9c;text-decoration:none;line-height:1.5}}.seo-list small{{display:block;color:#6b7b90;margin-top:3px}}</style></head><body>
<header class="top"><a class="brand" href="./"><span class="logo">GR</span><span>GoResultHub<small>Exam updates with links to official websites</small></span></a><nav><a href="./#updates">Latest updates</a><a href="guides.html">Guides</a><a href="state.html">Browse states</a><a href="about.html">About</a></nav></header>
<main class="seo-wrap"><article class="seo-card"><p><a href="./">Home</a> / {esc(h1)}</p><h1>{esc(h1)}</h1>
<p>{esc(blurb)} Updated {esc(today)}. GoResultHub links every item to the issuing authority \u2014 always confirm details there.</p>
{hub_intro(slug)}{hub_nav()}<ol class="seo-list">{"".join(rows) or "<li>No updates indexed yet. Please check back shortly.</li>"}</ol>{popular_links()}</article></main>
<footer><div><a class="brand footbrand" href="./"><span class="logo">GR</span><span>GoResultHub<small>Exam updates with links to official websites</small></span></a></div><div class="footlinks"><a href="privacy.html">Privacy</a><a href="terms.html">Terms</a><a href="disclaimer.html">Disclaimer</a><a href="contact.html">Contact</a></div><p class="copyright">\u00a9 GoResultHub</p></footer>
<script src="cookie-consent.js" defer></script><script src="monetization.js" defer></script>
</body></html>
"""

START, END = "<!--SEO-LATEST-START-->", "<!--SEO-LATEST-END-->"

def inject_homepage(items):
    """Put the newest listings into index.html as plain HTML so crawlers, social
    previews and slow phones see real content before app.js runs. app.js replaces it."""
    path = SITE / "index.html"
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    rows = "".join(
        '<li>' + item_link(it, esc(short(clean_title(it.get("title") or it.get("exam")) or it.get("title"), 140))) + ' '
        f'<small>{esc(short(it.get("source_name") or it.get("authority") or "Official source", 50))}</small></li>'
        for it in items[:HOME_LATEST])
    block = (f'{START}<div class="seo-static-latest"><ul style="list-style:none;padding:0;margin:0;line-height:1.9">{rows}</ul>'
             f'{hub_nav()}</div>{END}')
    if START in text and END in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: block, text, flags=re.S)
    else:
        marker = '<div class="empty">Loading updates\u2026</div>'
        if marker not in text:
            return
        text = text.replace(marker, block + marker, 1)
    text = fill_placeholders(text, items)
    path.write_text(text, encoding="utf-8")


ALERT_START, ALERT_END = "<!--ALERTS-START-->", "<!--ALERTS-END-->"


def fill_placeholders(text, items):
    """Replace "Loading..." text with real notices, so visitors and reviewers without
    JavaScript never see an empty section. app.js replaces these rows when it runs."""
    rows = "".join(
        '<article class="priority-exam-row"><span class="priority-exam-tag">'
        + esc(str(it.get("category") or "update").replace("_", " ").title())
        + '</span><div class="priority-exam-copy">'
        + item_link(it, esc(short(clean_title(it.get("title") or it.get("exam")) or it.get("title"), 140)))
        + f'<small>{esc(short(it.get("source_name") or it.get("authority") or "Official source", 60))}</small></div></article>'
        for it in items[:8])
    if rows:
        block = ALERT_START + rows + ALERT_END
        if ALERT_START in text and ALERT_END in text:
            text = re.sub(re.escape(ALERT_START) + r".*?" + re.escape(ALERT_END), lambda _m: block, text, flags=re.S)
        else:
            text = text.replace('<p class="priority-empty">Loading the latest exam alerts\u2026</p>', block, 1)
    text = text.replace("Loading latest scan status\u2026", "Official exam websites are checked through the day.")
    return text.replace(END + '<div class="empty">Loading updates\u2026</div>', END, 1)


# ---------------------------------------------------------------------------
# Sarkari-style homepage grid: plain-HTML boxes (Results, Admit Cards, Jobs...)
# that load instantly, before any JavaScript runs.
# ---------------------------------------------------------------------------
GRID_START, GRID_END = "<!--HOME-GRID-START-->", "<!--HOME-GRID-END-->"
_CLEAN_PATTERNS = [
    r"\bcl\w{1,3}k\s+here\s+(?:to|for)\s+(?:view/?\s*)?(?:down\w*|view|check|see|apply)?\s*(?:the\s+)?",
    r"\bcl\w{1,3}k\s+here\b", r"format:\s*pdf.*$", r"\bpdf\s*\(\s*[\d.]+\s*[km]b\s*\)", r"\(\s*[\d.]+\s*[km]b\s*\)",
    r"\barrow_right_alt\b", r"^\s*20\d\d\s+\d{1,2}\s+(?:st|nd|rd|th)\s+[a-z]{3}\b", r"\bposted on [a-z]{3} \d{1,2}, 20\d\d$",
    r"\s*-?\s*\bpdf size\b.*$", r"\s*-?\s*(?:\bregarding\b)?\s*,?\s*\bpdf,?\s*[\d.]+\s*[km]b\b.*$", r"\s*-\s*regarding\b(?=\W*(?:new!?)?\W*$)", r"\bnew\s+picture_.*$", r"\bnew\s+\d.*$", r"\bview\s*$", r"^\s*\d{1,2}\s+[a-z]{3}\s+(?=[a-z])",
    r"open in your browser.*$", r"\bread\s+more\b", r"\bview\s+details?\b", r"\bnew!?$", r"\bnew!",
    r"^\s*(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{1,2}\s+\d{1,2}\s+\w{3}\s+\d{4}|\d{1,2}\s+\w{3,9},?\s+\d{4})\s*[-:|–]?\s*",
    r"^\s*\d{1,3}\s+(?=[A-Za-z])", r"^\s*\d{1,3}[.)]\s*",
]
LOW_VALUE_RE = re.compile(r"ph\.?\s?d|semester|course\s*work|m\.?\s?phil|session\s+20\d\d|notification of result\s*[–-]|"
                          r"vacancies view all|press release of|scholarship", re.I)
IMPORTANT_SRC_RE = re.compile(r"commission|board|recruitment|selection|service|ibps|\bssc\b|upsc|\bnta\b|national testing|"
                              r"railway|\brrb\b|\brrc\b|police|bank|\bsbi\b|\brbi\b|exam|vyapam|council|nbems|icai|"
                              r"armed|army|navy|air force|high court|testing|cbse|nios", re.I)

def clean_title(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    for pat in _CLEAN_PATTERNS:
        text = re.sub(pat, " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" -:|.,")
    letters = [c for c in text if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8 and len(text) > 25:
        small = {"of", "for", "and", "the", "in", "to", "on", "a", "an", "by", "with"}
        out = []
        for w in text.split():
            core = re.sub(r"[^A-Za-z]", "", w)
            if (len(core) <= 4 or re.search(r"[&/_]", w)) and core.upper() not in {x.upper() for x in small}:
                out.append(w)  # keep acronyms such as PCS, SSC, UPSC
            elif core.lower() in small and out:
                out.append(w.lower())
            else:
                out.append(w[:1] + w[1:].lower())
        text = " ".join(out)
    return text[:1].upper() + text[1:] if text else ""

GRID_BOXES = [
    ("Latest Results", "latest-results.html", lambda i: i.get("category") in ("result", "merit_list", "cutoff")),
    ("Admit Cards", "admit-cards.html", lambda i: i.get("category") == "admit_card"),
    ("Latest Jobs", "latest-jobs.html", lambda i: i.get("category") == "notification" and not re.search(r"admission|ph\.?d|semester|scholarship", str(i.get("title") or ""), re.I)),
    ("Answer Keys", "answer-keys.html", lambda i: i.get("category") == "answer_key"),
    ("Admissions", "latest-admissions.html", lambda i: bool(ADMISSION_RE.search(str(i.get("title") or "")))),
    ("Exam Dates & Schedules", "latest-exam-dates.html", lambda i: i.get("category") == "exam_schedule"),
]

GRID_CSS = ("<style>.rh-grid{max-width:1180px;margin:22px auto 8px;padding:0 16px;display:grid;"
            "grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}"
            ".rh-box{background:#fff;border:1px solid #d6e2f2;border-radius:14px;overflow:hidden;box-shadow:0 6px 18px #153b6b0d}"
            ".rh-box h2{margin:0;padding:11px 14px;background:#174f9c;color:#fff;font-size:1.02rem;letter-spacing:.01em}"
            ".rh-box ul{list-style:none;margin:0;padding:4px 0;max-height:430px;overflow:auto}"
            ".rh-box li{padding:8px 14px;border-bottom:1px solid #eef2f8;line-height:1.4}"
            ".rh-box li a{color:#123c75;font-weight:650;text-decoration:none;font-size:.93rem}"
            ".rh-box li a:hover{text-decoration:underline}"
            ".rh-box small{display:block;color:#6b7b90;font-size:.76rem;margin-top:2px}"
            ".rh-new{display:inline-block;background:#e11d48;color:#fff;border-radius:4px;font-size:.66rem;font-weight:800;padding:1px 5px;margin-left:6px;vertical-align:middle}"
            ".rh-more{display:block;text-align:center;padding:10px;font-weight:800;color:#174f9c;text-decoration:none;background:#f4f8ff}"
            ".rh-grid-head{max-width:1180px;margin:18px auto 0;padding:0 16px}.rh-grid-head h2{margin:0;color:#17345b}"
            ".rh-grid-head p{margin:4px 0 0;color:#5b6d84}"
            ".rh-search{max-width:1148px;margin:20px auto 0;display:flex;gap:6px;background:#fff;border:2px solid #174f9c;"
            "border-radius:14px;padding:6px;box-shadow:0 8px 24px #153b6b1a}"
            ".rh-search-wrap{padding:0 16px}.rh-search input{flex:1;min-width:0;border:0;outline:0;padding:13px 14px;"
            "font:inherit;font-size:1rem;border-radius:10px}.rh-search button{border:0;border-radius:10px;background:#174f9c;"
            "color:#fff;font-weight:800;padding:0 22px;cursor:pointer;font-size:.95rem}"
            ".rh-guides{max-width:1180px;margin:26px auto 8px;padding:0 16px}.rh-guides h2{margin:0;color:#17345b}"
            ".rh-guides p{margin:4px 0 12px;color:#5b6d84}"
            ".rh-guide-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}"
            ".rh-guide-list a{display:block;background:#fff;border:1px solid #d6e2f2;border-radius:12px;padding:13px 15px;text-decoration:none;color:#123c75}"
            ".rh-guide-list a:hover{border-color:#174f9c}.rh-guide-list span{display:block;margin-top:3px;color:#5b6d84;font-size:.86rem;line-height:1.45}"
            "@media(max-width:580px){.rh-search button{padding:0 14px}}</style>")
GRID_SEARCH = ('<div class="rh-search-wrap"><form class="rh-search" id="rhSearch" action="./#updates" method="get" role="search">'
               '<label class="sr" for="rhSearchInput">Search exams, results and jobs</label>'
               '<input id="rhSearchInput" name="q" type="search" autocomplete="off" '
               'placeholder="Search any exam, result, admit card or job \u2014 e.g. SSC CGL, UPSC, Bihar">'
               '<button type="submit">Search</button></form></div>'
               '<script>(function(){var f=document.getElementById("rhSearch");if(!f)return;'
               'f.addEventListener("submit",function(e){var v=document.getElementById("rhSearchInput").value.trim();'
               'var box=document.getElementById("latestSearchInput"),form=document.getElementById("latestSearchForm");'
               'if(!v||!box||!form)return;e.preventDefault();box.value=v;'
               'if(form.requestSubmit)form.requestSubmit();else form.dispatchEvent(new Event("submit",{cancelable:true}));});})();</script>')


def grid_rank(item):
    src = f'{item.get("source_name") or ""} {item.get("authority") or ""}'
    return (1 if IMPORTANT_SRC_RE.search(src) or IMPORTANT_SRC_RE.search(str(item.get("title") or "")) else 0,
            sort_key(item))


# Guides and full exam pages shown first on the homepage, above the notice boxes.
HOME_GUIDES = [
    ("ca-exam-january-2027.html", "CA January 2027", "Admit card is out: paper dates, timings and passing marks"),
    ("rrb-ntpc-2026.html", "RRB NTPC 2026", "Undergraduate admit card is out for 2 January, plus city slips and CBT 1 dates"),
    ("jee-main-2027.html", "JEE Main 2027", "City slip is out; admit card on 13 January, timings and percentile"),
    ("sbi-po-2026.html", "SBI PO 2026", "Final result is out: how to check it and what comes next"),
    ("cat-2026.html", "CAT 2026 result", "Result is out: scorecard, percentile and next steps"),
    ("gate-2027.html", "GATE 2027", "Paper-wise schedule is out, with a study plan"),
    ("cbse-board-exam-2027.html", "CBSE board exams 2027", "Class 10 and 12 dates, with free days before each paper"),
    ("ssc-cgl-2026.html", "SSC CGL 2026", "Tier 1 result status and what comes next"),
    ("ibps-po-2026.html", "IBPS PO 2026", "Vacancies raised to 8,302; final result expected in January"),
    ("upsc-cse-2026.html", "UPSC Civil Services 2026", "Interviews resume on 4 January: dates and next steps"),
    ("neet-ug-2027.html", "NEET UG 2027", "What is announced so far, and what is not"),
    ("percentile-and-normalisation-guide.html", "Percentile and normalisation", "Worked examples: what your score really means"),
    ("document-verification-checklist.html", "Document verification", "Checklist and the mistakes that cost candidates a place"),
    ("result-website-not-opening.html", "Result website not opening?", "Safe things to try on result day"),
]
HOME_ROWS = 6   # notices per box on the homepage
HOME_LATEST = 10  # rows in the plain list lower down


def render_guides():
    cards = "".join(f'<a href="{u}"><strong>{esc(t)}</strong><span>{esc(d)}</span></a>'
                    for u, t, d in HOME_GUIDES if (SITE / u).exists())
    if not cards:
        return ""
    return ('<section class="rh-guides" aria-labelledby="rhGuidesTitle"><h2 id="rhGuidesTitle">Student guides and exam pages</h2>'
            '<p>Dates, stages and result steps for the exams students ask about most. '
            '<a href="guides.html">See all guides</a></p>'
            f'<div class="rh-guide-list">{cards}</div></section>')


def render_grid(live):
    now = datetime.now(timezone.utc)
    recent = [i for i in live if age_days(i) <= 21]
    pool = sorted(recent or live, key=grid_rank, reverse=True)
    boxes, used = [], set()  # used: a notice appears in one box only
    for title, more, test in GRID_BOXES:
        rows, seen, per_source = [], set(), {}
        for it in pool:
            if title != "Admissions" and LOW_VALUE_RE.search(str(it.get("title") or "")):
                continue
            if not test(it):
                continue
            name = clean_title(it.get("title") or it.get("exam"))
            key = name.lower()[:70]
            if len(name) < 18 or key in seen or key in used:
                continue
            source_key = str(it.get("source_name") or it.get("authority") or "")
            if per_source.get(source_key, 0) >= 2:  # keep a mix of authorities
                continue
            per_source[source_key] = per_source.get(source_key, 0) + 1
            seen.add(key)
            used.add(key)
            when = str(it.get("detected_at") or "")
            fresh = False
            try:
                fresh = (now - datetime.fromisoformat(when.replace("Z", "+00:00"))).total_seconds() < 48 * 3600
            except ValueError:
                pass
            src = short(it.get("source_name") or it.get("authority") or "Official source", 48)
            rows.append('<li>' + item_link(it, esc(short(name, 120)))
                        + ('<span class="rh-new">NEW</span>' if fresh else "")
                        + f'<small>{esc(src)}</small></li>')
            if len(rows) >= HOME_ROWS:
                break
        if rows:
            boxes.append(f'<section class="rh-box"><h2>{esc(title)}</h2><ul>{"".join(rows)}</ul>'
                         f'<a class="rh-more" href="{more}">View more {esc(title.lower())} →</a></section>')
    links = ('<p><a href="all-exams.html">All exams</a> · <a href="states-exam-results.html">Results by state</a> · '
             '<a href="https://t.me/+syZNzwGOHGc0YTBl" target="_blank" rel="noopener noreferrer">Join Telegram for instant alerts</a></p>')
    return (f'{GRID_START}{GRID_CSS}{GRID_SEARCH}{render_guides()}{TG_BANNER}<div class="rh-grid-head"><h2>Latest updates at a glance</h2>{links}</div>'
            f'<div class="rh-grid">{"".join(boxes)}</div>{GRID_END}')


def inject_grid(live):
    path = SITE / "index.html"
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    block = render_grid(live)
    if GRID_START in text and GRID_END in text:
        text = re.sub(re.escape(GRID_START) + r".*?" + re.escape(GRID_END), lambda _m: block, text, flags=re.S)
    else:
        anchor = '<div class="state-layout">'
        if anchor not in text:
            return
        text = text.replace(anchor, block + "\n" + anchor, 1)
    path.write_text(text, encoding="utf-8")


def load_feed(path):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


# ---------------------------------------------------------------------------
# Telegram call-to-action: a floating "Join Telegram" button on every page and
# an "instant alerts" banner near the top of the homepage, hubs and notice pages.
# ---------------------------------------------------------------------------
TG_LINK = "https://t.me/+syZNzwGOHGc0YTBl"
TG_MARK = "<!--TG-CTA-->"
TG_STYLE = ("<style>.tg-float{position:fixed;right:16px;bottom:16px;z-index:9999;display:flex;align-items:center;gap:8px;"
            "background:#229ED9;color:#fff!important;font:800 15px/1 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
            "padding:13px 18px;border-radius:999px;box-shadow:0 8px 24px rgba(0,0,0,.25);text-decoration:none!important;"
            "animation:tgPulse 2.4s ease-in-out 3}.tg-float:hover{background:#1b8bc0}"
            "@keyframes tgPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.07)}}"
            "@media(prefers-reduced-motion:reduce){.tg-float{animation:none}}"
            "@media(max-width:600px){.tg-float{padding:12px 15px;font-size:14px;right:12px;bottom:12px}.tg-float .tg-long{display:none}}"
            "@media print{.tg-float{display:none}}"
            ".tg-banner{max-width:1148px;margin:14px auto 4px;background:linear-gradient(90deg,#e6f5fd,#f5fbff);"
            "border:1px solid #b9e0f4;border-radius:14px;padding:13px 16px;display:flex;align-items:center;"
            "justify-content:space-between;gap:12px;flex-wrap:wrap;box-sizing:border-box}"
            ".tg-banner p{margin:0;color:#14385f;font-weight:650;line-height:1.45}.tg-banner p small{display:block;color:#4f6580;font-weight:500}"
            ".tg-banner a{background:#229ED9;color:#fff!important;text-decoration:none!important;font-weight:800;padding:10px 18px;"
            "border-radius:10px;white-space:nowrap}.tg-banner a:hover{background:#1b8bc0}"
            ".tg-banner-wrap{padding:0 16px}</style>")
TG_FLOAT = (f'{TG_MARK}{TG_STYLE}<a class="tg-float" href="{TG_LINK}" target="_blank" rel="noopener noreferrer" '
            'aria-label="Join the GoResultHub Telegram channel for instant exam alerts">'
            '<span aria-hidden="true">🔔</span> Join Telegram<span class="tg-long">&nbsp;for instant alerts</span></a>')
TG_BANNER = (TG_STYLE + '<div class="tg-banner-wrap"><div class="tg-banner"><p>🔔 Never miss a result, admit card or job notice'
             '<small>Get free instant alerts on our Telegram channel “ResultHub – Exam Result”.</small></p>'
             f'<a href="{TG_LINK}" target="_blank" rel="noopener noreferrer">Join Telegram — Free</a></div></div>')


def _tg_inject(text, banner_anchor=None, banner_after=True, floating=True):
    """Add the floating button (once) and, if an anchor is given, the banner (once)."""
    if banner_anchor and "tg-banner-wrap" not in text and banner_anchor in text:
        replacement = banner_anchor + TG_BANNER if banner_after else TG_BANNER + banner_anchor
        text = text.replace(banner_anchor, replacement, 1)
    if floating and TG_MARK not in text and "</body>" in text:
        idx = text.rfind("</body>")
        text = text[:idx] + TG_FLOAT + text[idx:]
    return text


def add_telegram_cta():
    """Apply the Telegram button/banner to pages this build owns. Hand-written pages that are
    tracked in git are left alone so the scanners never leave uncommitted changes behind."""
    import subprocess
    try:
        out = subprocess.run(["git", "ls-files", "site"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        tracked = set(out.stdout.split()) if out.returncode == 0 else None
    except Exception:
        tracked = None
    # The homepage already has the "Live updates" button in that corner, so it gets the
    # banner (inside the homepage grid) but no floating button.
    jobs = [(SITE / hub[0], "</h1>") for hub in HUBS]
    if tracked is not None:  # generated state / exam pages (not stored in git)
        for p in SITE.glob("*.html"):
            rel = p.relative_to(ROOT).as_posix()
            if rel not in tracked and (p.name.startswith("exam-") or p.name.endswith("-exam-results.html")
                                       or p.name == "all-exams.html"):
                jobs.append((p, "</h1>"))
    changed = 0
    for path, anchor in jobs:
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        new = _tg_inject(text, anchor)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"Telegram button added/kept on {changed} updated pages")


def build():
    updates_dir = SITE / "updates"
    updates_dir.mkdir(parents=True, exist_ok=True)
    feeds = load_feed(SITE / "data" / "results.json") + load_feed(SITE / "data" / "pib-news.json")
    unique = {}
    for item in feeds:
        if isinstance(item, dict):
            ident = str(item.get("id") or "").strip()
            if ident and ident not in unique and not is_non_exam_notice(item.get("title")):
                unique[ident] = item
    urls = {BASE + path: "" for path in BASE_SITEMAP}
    live = dedupe_by_title(sorted((i for i in unique.values() if is_live_item(i)), key=sort_key, reverse=True))
    by_cat = {}
    for it in live:
        by_cat.setdefault(str(it.get("category") or ""), []).append(it)
    today_iso = datetime.now(timezone.utc).date().isoformat()
    for hub in HUBS:
        items = [i for i in live if in_hub(hub, i)][:100]
        (SITE / hub[0]).write_text(render_hub(hub, items), encoding="utf-8")
        urls[f"{BASE}/{hub[0]}"] = today_iso
    inject_homepage(live)
    try:
        inject_grid(live)
    except Exception as error:
        print("Homepage grid skipped:", error)
    urls[f"{BASE}/"] = today_iso
    # Notices are no longer turned into one thin page each (AdSense "low value content").
    # Lists link to the official notice; old /updates/ links are sent to notice.html by 404.html.
    written = 0
    for path in updates_dir.glob("*.html"):
        path.unlink()
    rows = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, modified in sorted(urls.items()):
        rows.append("  <url><loc>" + html.escape(url) + "</loc>" +
                    ("<lastmod>" + modified + "</lastmod>" if modified else "") + "</url>")
    rows.append("</urlset>")
    (SITE / "sitemap.xml").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"SEO pages generated: {written}; sitemap URLs: {len(urls)}")
    return written

if __name__ == "__main__":
    build()
    try:
        import build_state_pages
        build_state_pages.main()
    except Exception as error:
        print("State pages skipped:", error)
    try:
        import build_exam_pages
        build_exam_pages.main()
    except Exception as error:
        print("Exam pages skipped:", error)
    try:
        add_telegram_cta()
    except Exception as error:
        print("Telegram button skipped:", error)
    try:
        add_ad_code()
    except Exception as error:
        print("AdSense tag skipped:", error)
