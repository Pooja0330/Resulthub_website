"""Build one exam-results page per Indian state / UT, plus a states hub page.

Run after checker/build_seo_pages.py (it adds the pages to site/sitemap.xml):
    python checker/build_state_pages.py

Data used:
  site/state.js          -> STATE_NAMES and STATE_PORTALS (official links)
  site/data/results.json -> live updates, filtered by each item's "state"
"""
import html
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quality import is_non_exam_notice, is_personal_phd_result, is_vague_title  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://goresulthub.com"
TODAY = datetime.now(timezone.utc)
TODAY_TXT = f"{TODAY.day} {TODAY.strftime('%B %Y')}"

CATEGORY_LABEL = {
    "result": "Result", "admit_card": "Admit card", "answer_key": "Answer key",
    "notification": "Notification", "merit_list": "Merit list", "cutoff": "Cut-off",
    "exam_schedule": "Exam schedule",
}
NATIONAL_PAGES = [
    ("upsc-cse-2026.html", "UPSC CSE 2026"), ("ssc-cgl-2026.html", "SSC CGL 2026"),
    ("ibps-po-2026.html", "IBPS PO 2026"), ("sbi-po-2026.html", "SBI PO 2026"),
    ("rrb-ntpc-2026.html", "RRB NTPC 2026"), ("jee-main-2027.html", "JEE Main 2027"),
    ("neet-ug-2027.html", "NEET UG 2027"), ("cuet-ug-2027.html", "CUET UG 2027"),
    ("gate-2027.html", "GATE 2027"), ("cat-2026.html", "CAT 2026"),
    ("ca-exam-january-2027.html", "CA January 2027"),
]

HEAD_STYLE = ('<style>.prose table{width:100%;border-collapse:collapse;margin:14px 0;font-size:.95rem}'
              '.prose th,.prose td{border:1px solid #dce6f2;padding:9px 12px;text-align:left}'
              '.prose th{background:#f2f7ff;color:#17345b}'
              '.hero .pills a{display:inline-block;margin:4px 6px 0 0;padding:6px 12px;border-radius:999px;'
              'background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;'
              'text-decoration:none;font-weight:600;font-size:.88rem}.hero .pills a:hover{background:rgba(255,255,255,.25)}'
              '.state-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px;list-style:none;padding:0}'
              '.state-grid a{display:block;padding:9px 12px;border:1px solid #dce6f2;border-radius:10px;background:#fafcff;'
              'text-decoration:none;font-weight:600;color:#17345b}.state-grid a:hover{background:#eef5ff}'
              '.portal-list{list-style:none;padding:0}.portal-list li{padding:10px 0;border-bottom:1px solid #edf1f7}'
              '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.chips span{background:#f2f7ff;border:1px solid #d9e6f8;'
              'border-radius:999px;padding:5px 12px;font-size:.85rem;font-weight:700;color:#17345b}</style>')
HEADER = ('<header class="top"><a class="brand" href="./"><span class="logo">GR</span><span>GoResultHub<small>'
          'Exam updates with links to official websites</small></span></a><nav><a href="./#updates">Latest updates</a>'
          '<a href="states-exam-results.html">Browse states</a><a href="about.html">About</a>'
          '<a href="disclaimer.html">Disclaimer</a><a href="https://t.me/+syZNzwGOHGc0YTBl" target="_blank" '
          'rel="noopener noreferrer">Join Telegram</a></nav></header>')
FOOTER = ('<footer><div><a class="brand footbrand" href="./"><span class="logo">GR</span><span>GoResultHub<small>'
          'Exam updates with links to official websites</small></span></a><p>An independent guide to Indian and '
          'international exam results, with links to the official websites.</p></div><div class="footlinks">'
          '<a href="states-exam-results.html">Results by state</a><a href="guides.html">Student guides</a>'
          '<a href="about.html">About</a><a href="editorial-policy.html">Editorial policy</a><a href="privacy.html">'
          'Privacy</a><a href="terms.html">Terms</a><a href="disclaimer.html">Disclaimer</a><a href="contact.html">'
          'Contact</a></div><p class="copyright">&copy; 2026 GoResultHub. All rights reserved.</p></footer>')



def esc(v):
    return html.escape(str(v or ""), quote=True)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def page_name(state):
    return f"{slug(state)}-exam-results.html"


def load_states():
    src = (SITE / "state.js").read_text(encoding="utf-8")
    names = json.loads(re.sub(r",\s*\]", "]", re.search(r"const STATE_NAMES\s*=\s*(\[.*?\]);", src, re.S).group(1)))
    portals = {}
    m = re.search(r"const STATE_PORTALS\s*=\s*(\{.*?\n\});", src, re.S)
    if m:
        try:
            portals = json.loads(re.sub(r",\s*([\]}])", r"\1", m.group(1)))
        except ValueError:
            portals = {}
    return names, portals


def load_items():
    try:
        data = json.loads((SITE / "data" / "results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [i for i in data if isinstance(i, dict) and not i.get("archive")
            and not is_non_exam_notice(i.get("title")) and not is_vague_title(i.get("title"))
            and not is_personal_phd_result(i.get("title"))]


def safe_url(u):
    u = str(u or "")
    return u if u.startswith("https://") else ""


def short_date(stamp):
    try:
        d = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return f"{d.day} {d.strftime('%b %Y')}"
    except ValueError:
        return ""


MIN_NOTICES = 6   # a state with fewer recent notices is listed on the hub page instead


def state_notices(state, items):
    """This state's notices, newest first, one per title."""
    mine = sorted((i for i in items if i.get("state") == state),
                  key=lambda i: str(i.get("detected_at") or ""), reverse=True)
    seen, latest = set(), []
    for i in mine:
        k = re.sub(r"[^a-z]+", " ", str(i.get("title") or "").lower()).strip()[:60]
        if k and k not in seen:
            seen.add(k)
            latest.append(i)
    return latest


def state_portals(state, portals):
    out, urls = [], set()
    for name, url in portals.get(state, []):
        if url not in urls and safe_url(url):
            urls.add(url)
            out.append((name, url))
    return out


def portal_kind(name):
    n = name.lower()
    if "psc" in n or "public service" in n:
        return "State Public Service Commission — civil services, prelims, mains and interviews"
    if "police" in n or "constable" in n or "slprb" in n or "uniformed" in n:
        return "Police recruitment — constable, sub-inspector and related posts"
    if "board" in n or "secondary" in n or "school" in n or "council" in n:
        return "School board — Class 10 and 12 exams and results"
    if "university" in n or "vishwavidyalaya" in n or "college" in n:
        return "University — semester exams, results and admissions"
    if "staff selection" in n or "ssb" in n or "subordinate" in n or "vyapam" in n or "esb" in n or "ojas" in n or "recruitment" in n:
        return "State recruitment board — Group B, C and D posts"
    if "health" in n:
        return "Health department recruitment and results"
    return "Official state portal"


def render_state(state, portals, items):
    latest = state_notices(state, items)
    cats = Counter(str(i.get("category") or "") for i in latest)
    bodies = Counter(str(i.get("source_name") or i.get("authority") or "") for i in latest if (i.get("source_name") or i.get("authority")))
    uniq_portals = state_portals(state, portals)

    rows = []
    for i in latest[:15]:
        url = safe_url(i.get("url") or i.get("official_url"))
        inner = (esc(url) + '" target="_blank" rel="nofollow noopener') if url else (('notice.html?id=' + esc(__import__('urllib.parse', fromlist=['quote']).quote(str(i['id']), safe=''))) if i.get('id') else '#')
        tag = CATEGORY_LABEL.get(str(i.get("category") or ""), "Update")
        off = (f'<a class="priority-exam-view-link" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Official link ↗</a>'
               if url else "")
        rows.append(f'<article class="priority-exam-row"><span class="priority-exam-tag">{esc(tag)}</span>'
                    f'<div class="priority-exam-copy"><a class="priority-exam-title-link" href="{inner}">{esc(str(i.get("title") or "")[:160])}</a>'
                    f'<small>{esc(i.get("source_name") or i.get("authority") or "Official source")} · {esc(short_date(i.get("detected_at")))}</small></div>{off}</article>')
    if not rows:
        rows.append('<p class="priority-empty">No new notices from this state have been indexed recently. Use the official portals below, and check back – this list updates automatically.</p>')

    chips = "".join(f"<span>{esc(CATEGORY_LABEL.get(c, 'Updates'))}: {n}</span>" for c, n in cats.most_common() if c)
    top_bodies = [b for b, _ in bodies.most_common(6)]
    bodies_txt = ", ".join(esc(b) for b in top_bodies) if top_bodies else ""
    portal_items = "".join(
        f'<li><a href="{esc(u)}" target="_blank" rel="noopener noreferrer"><strong>{esc(n)}</strong> ↗</a>'
        f'<br><small class="muted">{esc(portal_kind(n))}</small></li>' for n, u in uniq_portals)
    if not portal_items:
        portal_items = "<li>Official portal list coming soon.</li>"

    intro_stats = (f"GoResultHub is currently tracking <strong>{len(latest)}</strong> recent notices from {esc(state)}"
                   + (f", mostly from {bodies_txt}" if bodies_txt else "") + ".") if latest else \
                  f"Our monitoring system checks official {esc(state)} sources regularly and lists new notices here as soon as they appear."
    national = "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for u, t in NATIONAL_PAGES)
    title = f"{state} Exam Results {TODAY.year}, Admit Card &amp; Govt Jobs | GoResultHub"
    if len(html.unescape(title)) > 65:
        title = title.replace(" | GoResultHub", "")
    title_plain = html.unescape(title)
    desc = (f"Latest {state} exam results {TODAY.year}, admit cards, answer keys and govt job notices from the state PSC, "
            f"police, school board and universities, with official links.")
    if len(desc) > 158:
        desc = (f"{state} exam results {TODAY.year}, admit cards and govt job notices from official state "
                f"websites, with direct links.")
    url = f"{BASE}/{page_name(state)}"
    faq = [
        (f"Where can I check {state} exam results?",
         f"On the official website of the body that conducted the exam – for example the state PSC, school board or university listed on this page. GoResultHub lists new {state} notices with direct links to those official sites."),
        (f"How do I know a {state} result link is genuine?",
         "Genuine links end in official domains such as .gov.in, .nic.in or the university's own domain. Never pay money or share passwords on a site that only claims to show results."),
        (f"How often is this {state} page updated?",
         "The latest notices list updates automatically whenever our monitoring system finds a new notice on an official source."),
        ("What if the official result website is not opening?",
         "Result-day traffic often slows official sites. Wait a few minutes, try a different browser or mobile data, and avoid refreshing repeatedly."),
    ]
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    crumbs_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Results by state", "item": BASE + "/states-exam-results.html"},
        {"@type": "ListItem", "position": 3, "name": state, "item": url}]}
    faq_html = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faq)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex,follow"><link rel="canonical" href="{url}">
<meta name="theme-color" content="#123c75">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title_plain)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">{HEAD_STYLE}
<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumbs_ld, ensure_ascii=False)}</script>
</head><body>{HEADER}
<section class="hero"><p class="eyebrow">STATE-WISE EXAM TRACKER · {esc(state.upper())}</p><h1>{esc(state)} exam results.<br><span>Admit cards &amp; jobs.</span></h1><p class="lede">Every new {esc(state)} exam notice in one place – results, admit cards, answer keys and government job notifications – with direct links to the official websites.</p><div class="pills"><a href="#latest">Latest notices</a><a href="#portals">Official websites</a><a href="#how">How to check</a><a href="#states">Other states</a></div></section>
<main class="prose-wrap">
<section id="latest" class="priority-exam-alerts" aria-labelledby="latestTitle" style="max-width:860px;margin:0 auto 24px"><div class="priority-exam-heading"><div><p class="eyebrow">LIVE MONITOR · OFFICIAL {esc(state.upper())} SOURCES</p><h2 id="latestTitle">Latest {esc(state)} notices</h2><p>Picked up automatically from official websites. Tap a title for details, or open the official link to confirm.</p></div><span class="priority-live-pill"><span></span> Auto-updated</span></div><div id="stateLive" class="priority-exam-list" data-state="{esc(state)}">
{"".join(rows)}
</div></section>
<article class="prose">
<nav class="crumbs"><a href="./">Home</a> / <a href="states-exam-results.html">Results by state</a> / {esc(state)}</nav>
<h2 style="font-size:1.6rem">{esc(state)} exam results, admit cards and government job notifications</h2>
<p class="byline">Notice list compiled automatically by GoResultHub &middot; Updated {TODAY_TXT}</p>
<p>This page collects exam and recruitment notices from official {esc(state)} sources: the state public service commission, recruitment and police boards, the school board and universities. {intro_stats} Each notice links to its official source, so you can confirm it before acting on it.</p>
{f'<div class="chips">{chips}</div>' if chips else ''}
<h2 id="portals">Official {esc(state)} exam and recruitment websites</h2>
<p>Bookmark these. Results, admit cards and answer keys are always published here first.</p>
<ul class="portal-list">{portal_items}</ul>
<h2 id="how">How to check a {esc(state)} result or admit card</h2>
<ol>
<li><strong>Find the right body.</strong> State civil services and officer posts are run by the state PSC; constable and SI posts by the police recruitment board; Class 10 and 12 by the school board; degree exams by your university.</li>
<li><strong>Open its official website</strong> from the list above, not from a search ad or a forwarded message.</li>
<li><strong>Go to the Results, Admit Card or Recruitment section</strong> and open the notice for your exam and year.</li>
<li><strong>Log in or search</strong> with your roll number, registration number or date of birth, as the page asks. For PDF lists, press Ctrl + F and search your roll number.</li>
<li><strong>Save a copy</strong> as PDF or screenshot. Links often close after a few weeks.</li>
</ol>
<p>If the site is slow on result day, wait a few minutes and try again. See our guide: <a href="result-website-not-opening.html">result website not opening?</a></p>
<h2>Popular national exams</h2>
<ul class="state-grid">{national}</ul>
<h2 id="faq">Frequently asked questions</h2>
<div class="faq">{faq_html}</div>
<p id="states">Looking for another state? <a href="states-exam-results.html">Browse all states and UTs</a>.</p>
<div class="official-box"><strong>Independent website.</strong> GoResultHub is not connected with the Government of {esc(state)} or any exam body. If anything here differs from an official notice, the official notice is correct. Spotted a mistake? <a href="contact.html">Tell us</a>.</div>
</article></main>
{FOOTER}
<script src="cookie-consent.js" defer></script><script src="monetization.js" defer></script></body></html>
'''


def render_redirect(state):
    """Old address of a state that is now listed on the hub page."""
    target = f"states-exam-results.html#{slug(state)}"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(state)} exam results | GoResultHub</title>'
            f'<meta name="robots" content="noindex,follow"><link rel="canonical" href="{BASE}/states-exam-results.html">'
            f'<meta http-equiv="refresh" content="0;url={target}"></head><body><p><a href="{target}">{esc(state)} exam results</a></p></body></html>')


def notice_href(item):
    for key in ("url", "official_url", "source_url"):
        link = str(item.get(key) or "").strip()
        if link.startswith("https://"):
            return link
    from urllib.parse import quote
    return "notice.html?id=" + quote(str(item.get("id") or ""), safe="")


def notice_rel(item):
    return ' target="_blank" rel="nofollow noopener"' if notice_href(item).startswith("https://") else ""


def render_small_state(state, portals, notices):
    rows = "".join(f'<li><a href="{esc(notice_href(i))}"{notice_rel(i)}>{esc(str(i.get("title") or "")[:140])}</a> '
                   f'<small class="muted">{esc(short_date(i.get("detected_at")))}</small></li>' for i in notices[:5] if i.get("id"))
    links = "".join(f'<li><a href="{esc(u)}" target="_blank" rel="noopener noreferrer"><strong>{esc(n)}</strong> ↗</a></li>'
                    for n, u in state_portals(state, portals))
    return (f'<h3 id="{slug(state)}">{esc(state)}</h3>' + (f"<p>Recent notices</p><ul>{rows}</ul>" if rows else "")
            + (f"<p>Official websites</p><ul>{links}</ul>" if links else ""))


def render_hub(states, items, portals):
    notices = {s: state_notices(s, items) for s in states}
    small = [s for s in states if len(notices[s]) < MIN_NOTICES]
    states = [s for s in states if s not in small]
    counts = {s: len(notices[s]) for s in states}
    small_html = ("<h2>States and UTs with few recent notices</h2><p>These have only a few new notices right now, "
                  "so their notices and official websites are listed here.</p>"
                  + "".join(render_small_state(s, portals, notices[s]) for s in small)) if small else ""
    cards = "".join(f'<li><a href="{page_name(s)}">{esc(s)} <small class="muted">· {counts.get(s, 0)} notices</small></a></li>' for s in states)
    national = "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for u, t in NATIONAL_PAGES)
    url = f"{BASE}/states-exam-results.html"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>State-wise Exam Results {TODAY.year}: All 36 States &amp; UTs | GoResultHub</title>
<meta name="description" content="Exam results, admit cards and government job notifications for all 28 states and 8 union territories of India, with links to official state websites.">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{url}">
<meta name="theme-color" content="#123c75">
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">{HEAD_STYLE}
</head><body>{HEADER}
<section class="hero"><p class="eyebrow">STATE-WISE EXAM TRACKER</p><h1>State-wise exam results.<br><span>Every state, one place.</span></h1><p class="lede">Choose your state or union territory to see the latest exam results, admit cards and government job notices from official websites.</p></section>
<main class="prose-wrap"><article class="prose">
<nav class="crumbs"><a href="./">Home</a> / Results by state</nav>
<h2>All states and union territories</h2>
<ul class="state-grid">{cards}</ul>
{small_html}
<h2>Popular national exams</h2>
<ul class="state-grid">{national}</ul>
<div class="official-box"><strong>Independent website.</strong> GoResultHub lists notices with links to official sources. Always confirm on the official website.</div>
</article></main>
{FOOTER}
<script src="cookie-consent.js" defer></script><script src="monetization.js" defer></script></body></html>
'''


def add_to_sitemap(paths):
    sm = SITE / "sitemap.xml"
    if not sm.exists():
        return
    text = sm.read_text(encoding="utf-8")
    today = TODAY.date().isoformat()
    new = "".join(f"  <url><loc>{BASE}/{p}</loc><lastmod>{today}</lastmod></url>\n"
                  for p in paths if f"{BASE}/{p}<" not in text)
    if new and "</urlset>" in text:
        sm.write_text(text.replace("</urlset>", new + "</urlset>"), encoding="utf-8")


def main():
    states, portals = load_states()
    items = load_items()
    written, count = [], 0
    for s in states:
        if len(state_notices(s, items)) < MIN_NOTICES:
            (SITE / page_name(s)).write_text(render_redirect(s), encoding="utf-8")
            continue
        (SITE / page_name(s)).write_text(render_state(s, portals, items), encoding="utf-8")
        count += 1  # template page: noindex and out of the sitemap
    (SITE / "states-exam-results.html").write_text(render_hub(states, items, portals), encoding="utf-8")
    written.append("states-exam-results.html")
    add_to_sitemap(written)
    print(f"State pages generated: {count} (noindex) + {len(written)} indexed")


if __name__ == "__main__":
    main()
