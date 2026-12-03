#!/usr/bin/env python3
"""Build the hand-written GoResultHub pages (trust pages + student guides).

Run once from the repo root after editing:  python scripts/build_static_pages.py
These pages are NOT touched by the 10-minute scanner, so edits here are permanent.
"""
import html
import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
BASE = "https://goresulthub.com"
EMAIL = "poojamahant0330@gmail.com"
TELEGRAM = "https://t.me/+syZNzwGOHGc0YTBl"
REVIEWED = "December 2026"

HEADER = ('<header class="top"><a class="brand" href="./"><span class="logo">GR</span><span>GoResultHub'
          '<small>Exam updates with links to official websites</small></span></a><nav>'
          '<a href="./#updates">Latest updates</a><a href="guides.html">Guides</a>'
          '<a href="state.html">Browse states</a><a href="about.html">About</a>'
          f'<a href="{TELEGRAM}" target="_blank" rel="noopener noreferrer">Join Telegram</a></nav></header>')
FOOTER = ('<footer><div><a class="brand footbrand" href="./"><span class="logo">GR</span><span>GoResultHub'
          '<small>Exam updates with links to official websites</small></span></a>'
          '<p>An independent guide to Indian and international exam results, with links to the official websites.</p></div>'
          '<div class="footlinks"><a href="guides.html">Student guides</a><a href="about.html">About</a>'
          '<a href="editorial-policy.html">Editorial policy</a><a href="privacy.html">Privacy</a>'
          '<a href="terms.html">Terms</a><a href="disclaimer.html">Disclaimer</a><a href="contact.html">Contact</a></div>'
          '<p class="copyright">&copy; 2026 GoResultHub. All rights reserved.</p></footer>'
          '<script src="cookie-consent.js" defer></script><script src="monetization.js" defer></script>')


def esc(s):
    return html.escape(s, quote=True)


def shell(slug, title, desc, body, schema=None, og_type="website"):
    url = f"{BASE}/{slug}"
    ld = "".join(f'<script type="application/ld+json">{json.dumps(s, ensure_ascii=False)}</script>' for s in (schema or []))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{url}">
<meta name="theme-color" content="#123c75">
<meta property="og:type" content="{og_type}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}/og-image.png">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}">
{ld}<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">
</head><body>{HEADER}
{body}
{FOOTER}</body></html>
"""


def page(slug, title, desc, h1, inner, kicker="GORESULTHUB"):
    body = (f'<main class="prose-wrap"><article class="prose"><p class="eyebrow dark">{kicker}</p>'
            f'<h1>{h1}</h1>{inner}</article></main>')
    return shell(slug, title, desc, body)


# --------------------------------------------------------------------------- trust pages
def trust_pages():
    out = {}
    out["about.html"] = page(
        "about.html", "About GoResultHub | Exam Results, Guides and Official Links",
        "GoResultHub is an independent website that helps students find exam results, admit cards and notices, with plain-language guides and links to official websites.",
        "About GoResultHub",
        f"""<p class="lead">GoResultHub is an independent website built to help students find exam results, admit cards, answer keys and job notices quickly, and to explain what to do with them.</p>
<p>Result days are stressful. Official websites slow down or crash under heavy traffic, notices are buried inside long PDFs, and fake "result" websites appear within minutes. We started GoResultHub to give students one clean place to see what has been announced, open the <strong>official</strong> link, and understand the next step.</p>
<h2>What we do</h2>
<ul>
<li><strong>Monitor official websites.</strong> Our system checks the websites of examination bodies, commissions, boards and universities throughout the day and lists new notices as they appear.</li>
<li><strong>Link to the source.</strong> Every listing points to the issuing authority. We do not host results, marksheets or candidate data.</li>
<li><strong>Explain in plain language.</strong> Our <a href="guides.html">student guides</a> cover how to check a result, how selection stages work, what scores mean, and what to do if an official site is down.</li>
<li><strong>Send alerts.</strong> New notices are also posted on our <a href="{TELEGRAM}" target="_blank" rel="noopener noreferrer">Telegram channel</a>.</li>
</ul>
<h2>What we cover</h2>
<p>Central government exams (UPSC, SSC, railways, banking and insurance), state public service commissions and boards, entrance exams (JEE, NEET, CUET, UGC NET) and international tests (IELTS, GRE, GMAT).</p>
<h2>What we are not</h2>
<p>GoResultHub is not an official website and is not affiliated with any government body, board, university or recruitment authority. We cannot change a result, issue a marksheet or handle re-evaluation requests. For those, contact the exam authority directly. See our <a href="disclaimer.html">disclaimer</a> and <a href="editorial-policy.html">editorial policy</a> for how we verify information and handle corrections.</p>
<h2>How we make money</h2>
<p>The site may show advertisements (for example Google AdSense) after a visitor accepts advertising cookies. Ads are never presented as official notices, and they do not influence which notices we list or how we describe them.</p>
<h2>Contact us</h2>
<p>Found a wrong link or a mistake? Write to <a href="mailto:{EMAIL}">{EMAIL}</a> or visit our <a href="contact.html">contact page</a>. We read every message and correct errors as soon as we can.</p>""")

    out["contact.html"] = page(
        "contact.html", "Contact GoResultHub | Corrections, Feedback and Enquiries",
        "Contact GoResultHub to report a wrong link, suggest an exam to cover, or send feedback. Email and Telegram details.",
        "Contact us",
        f"""<p class="lead">We would like to hear from you. Use the details below for corrections, suggestions, feedback or business enquiries.</p>
<div class="info-grid">
<div class="info-card"><h3>Email</h3><p><a href="mailto:{EMAIL}">{EMAIL}</a></p><p class="muted">We usually reply within 2 to 3 working days.</p></div>
<div class="info-card"><h3>Telegram</h3><p><a href="{TELEGRAM}" target="_blank" rel="noopener noreferrer">Join the ResultHub channel</a></p><p class="muted">Result and notice alerts as they are announced.</p></div>
</div>
<h2>What to include in your message</h2>
<ul><li>For a wrong or broken link: the page address and the exam name.</li><li>For a suggestion: the exam or authority you would like us to cover.</li><li>For a correction: what is wrong and a link to the official source that shows the right information.</li></ul>
<h2>Before you write about your result</h2>
<p>We are not the exam authority, so we cannot give individual marks, change a result, issue duplicate marksheets or process re-evaluation. For those, contact the conducting body using the helpline or email on its official website.</p>""")

    out["disclaimer.html"] = page(
        "disclaimer.html", "Disclaimer | GoResultHub",
        "GoResultHub is an independent information website and is not an official exam authority. Read how to verify information on the official website.",
        "Disclaimer",
        f"""<p class="lead">GoResultHub is an <strong>independent information website</strong>. We are not an official website and are not affiliated with, endorsed by or connected to any government body, exam conducting authority, board, university or institute.</p>
<h2>Accuracy of information</h2>
<p>Notices, result dates, cut-offs and guides on this site are collected from official websites and public sources, and explained in our own words. We work to keep them accurate and current, but we cannot guarantee that every detail is complete, correct or up to date. Dates and rules can change without notice.</p>
<h2>Always verify on the official website</h2>
<p>Before you act on any result date, score, cut-off, application deadline or admission detail, confirm it on the <strong>official website</strong> of the exam conducting body. Never enter your roll number, date of birth, password, OTP or payment details on any website you reached through an unverified link.</p>
<h2>Detection time is not publication time</h2>
<p>When a listing says "detected", that is when our system found it. The authority may have published it earlier.</p>
<h2>External links</h2>
<p>Links to official and third-party websites are provided for convenience. We do not control those websites and are not responsible for their content, availability or privacy practices.</p>
<h2>Limitation of liability</h2>
<p>GoResultHub is not responsible for any loss or damage arising from the use of, or reliance on, information on this site.</p>
<h2>Report an error</h2>
<p>If you notice a mistake, email <a href="mailto:{EMAIL}">{EMAIL}</a> and we will correct it.</p>""")

    out["terms.html"] = page(
        "terms.html", "Terms of Use | GoResultHub",
        "Terms of use for GoResultHub: acceptable use, accuracy of information, external links, advertising and limitation of liability.",
        "Terms of use",
        f"""<p class="muted">Last updated: December 2026</p>
<p class="lead">By using GoResultHub (goresulthub.com) you agree to these terms. If you do not agree, please do not use the site.</p>
<h2>1. Use of content</h2><p>The guides and listings on this site are for general information and education. You may read them and share links. You may not copy, republish or sell our original content without written permission.</p>
<h2>2. Accuracy</h2><p>We work to keep information accurate but do not guarantee it. Always check the official website for final information. See our <a href="disclaimer.html">disclaimer</a>.</p>
<h2>3. No official affiliation</h2><p>GoResultHub is not an exam authority. We cannot change results, provide marksheets or handle re-evaluation requests.</p>
<h2>4. External links</h2><p>We link to websites we do not control and are not responsible for their content or policies.</p>
<h2>5. Advertising</h2><p>The site may display advertisements, including Google AdSense, after you accept advertising cookies. See our <a href="privacy.html">privacy policy</a>.</p>
<h2>6. Prohibited use</h2><p>Do not misuse the site, try to disrupt it, scrape it at a rate that harms it, or use automated tools to create fake traffic or ad clicks.</p>
<h2>7. Limitation of liability</h2><p>The site is provided "as is". We are not liable for any loss or damage from using it or relying on its information.</p>
<h2>8. Changes</h2><p>We may update these terms. Continued use of the site means you accept the updated terms.</p>
<h2>9. Contact</h2><p>Questions about these terms: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")

    out["privacy.html"] = page(
        "privacy.html", "Privacy Policy | GoResultHub",
        "How GoResultHub handles technical data, cookies and Google AdSense advertising, and how to opt out of personalised ads.",
        "Privacy policy",
        f"""<p class="muted">Last updated: December 2026</p>
<p class="lead">GoResultHub is an independent directory of exam notices and guides. You can read everything without creating an account, and we never ask for your roll number, password, OTP or date of birth.</p>
<h2>Information we collect</h2>
<p>We do not collect personal details to let you browse. If you email us, we receive your name, email address and message, and use them only to reply. Our hosting provider may process standard server logs (IP address, browser, device, pages requested and time) to deliver and protect the site.</p>
<h2>Cookies and local storage</h2>
<p>Essential storage lets the site work and remember your cookie choice and display preferences. Optional advertising cookies load only after you accept them through the <strong>Cookie settings</strong> control, which you can reopen at any time.</p>
<h2>Google AdSense and advertising</h2>
<p>If advertising is enabled, Google and its partners may use cookies to serve, limit, measure and personalise ads based on your visits to this and other websites. You can manage or opt out of personalised advertising in <a href="https://adssettings.google.com" target="_blank" rel="noopener noreferrer">Google Ads Settings</a>, or at <a href="https://www.aboutads.info" target="_blank" rel="noopener noreferrer">aboutads.info</a>. Advertisements are always separate from our listings and guides.</p>
<h2>Analytics</h2>
<p>We do not currently load third-party analytics tools. If we add them, this policy and the cookie controls will be updated first.</p>
<h2>External websites</h2>
<p>We link to exam authorities and other sites with their own privacy policies. Read them before submitting any information. GoResultHub does not collect candidate credentials for result checking.</p>
<h2>Children</h2>
<p>The site is intended for students and general readers. We do not knowingly collect personal information from children under 13.</p>
<h2>Changes and contact</h2>
<p>We may update this policy and will change the date above when we do. Questions: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")

    # privacy-policy.html was a duplicate of privacy.html; keep the URL working without duplicate content.
    out["privacy-policy.html"] = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<title>Privacy Policy | GoResultHub</title><meta name="robots" content="noindex,follow">'
        f'<link rel="canonical" href="{BASE}/privacy.html"><meta http-equiv="refresh" content="0;url=privacy.html">'
        '</head><body><p>This page has moved to <a href="privacy.html">the privacy policy</a>.</p></body></html>\n')
    return out


# --------------------------------------------------------------------------- guides
def faq(items):
    rows = "".join(f"<details><summary>{esc(q)}</summary><p>{a}</p></details>" for q, a in items)
    return f'<h2>Frequently asked questions</h2><div class="faq">{rows}</div>'


def key_facts(rows):
    cells = "".join(f"<div><span>{esc(k)}</span><strong>{v}</strong></div>" for k, v in rows)
    return f'<div class="keyfacts">{cells}</div>'


GUIDES_DEFS = []


def add(**kw):
    GUIDES_DEFS.append(kw)


add(slug="how-to-check-upsc-result", title="How to Check UPSC Result: Prelims, Mains and Final (Step by Step)",
    desc="Step-by-step guide to check the UPSC Civil Services result at upsc.gov.in, what the result PDF shows, when marks and cut-offs are released, and what comes next.",
    h1="How to check the UPSC result (Prelims, Mains and Final)", minutes=6,
    official=("UPSC official website", "https://upsc.gov.in"),
    facts=[("Conducting body", "Union Public Service Commission"), ("Where results appear", "upsc.gov.in"),
           ("Login needed?", "No. Results are published as a PDF of roll numbers"), ("Stages", "Prelims, Mains, Personality Test")],
    body="""<p>The Union Public Service Commission (UPSC) does not email individual results or ask you to log in to see them. Each stage result is published as a notice on its official website, and you check your own roll number against the list. This guide shows how to do it and what to expect at each stage.</p>
<h2>Step-by-step: check your result</h2>
<ol>
<li>Open the official website, <strong>upsc.gov.in</strong>, by typing the address yourself rather than clicking a link from social media.</li>
<li>Find the <strong>Examinations</strong> menu and open the <strong>Results</strong> (or "Written Result") section. Recent notices are listed first.</li>
<li>Open the notice for your exam, for example "Civil Services (Preliminary) Examination" with the year.</li>
<li>Download the PDF. It contains the <strong>roll numbers</strong> of qualified candidates, not names.</li>
<li>Press <strong>Ctrl + F</strong> (or use "Find" on your phone) and search for your roll number from the admit card.</li>
<li>If your number is listed, you have qualified for the next stage. Save the PDF and take a screenshot of the page for your records.</li>
</ol>
<h2>What each result means</h2>
<h3>Prelims result</h3>
<p>The Preliminary examination has two papers: General Studies Paper I and the Civil Services Aptitude Test (CSAT). Paper I decides who qualifies. CSAT is a qualifying paper that requires 33% marks. Prelims marks only decide who moves on to the Mains and do not count in the final merit list.</p>
<h3>Mains result</h3>
<p>The Mains is a written exam with nine papers. Two language papers (Paper A and Paper B) are qualifying only. The other seven papers count towards your final score. The Mains result lists the roll numbers invited to the Personality Test, also called the interview.</p>
<h3>Final result</h3>
<p>The final merit list combines your Mains marks and your Personality Test marks. Service and cadre allocation follows your rank, your preferences and the vacancies in each service, such as the IAS, IFS, IPS and other central services.</p>
<h2>When are marks and cut-offs released?</h2>
<p>UPSC publishes the marks, and the cut-off marks for each stage, only <strong>after the final result of the whole examination cycle</strong> is declared. So you will not see your Prelims score on the day the Prelims result comes out. Plan to look for the marks on the official website once the full cycle ends.</p>
<h2>What to do after you qualify</h2>
<ul>
<li>Watch the official website for the <strong>detailed application form</strong> for the next stage and its deadline. Missing it can cancel your candidature.</li>
<li>Keep your documents ready: educational certificates, category certificate if applicable, ID and photographs, as listed in the notice.</li>
<li>Do not share your roll number or OTP with anyone who claims they can improve your rank. UPSC does not use agents.</li>
</ul>
<h2>If the UPSC website is slow on result day</h2>
<p>Heavy traffic is common in the first hour. Wait a few minutes and refresh rather than repeatedly reloading, try again off-peak, and read our guide on <a href="result-website-not-opening.html">what to do when a result website is not opening</a>.</p>""",
    faqs=[("Do I need a login or password to see the UPSC result?", "No. UPSC publishes the result as a PDF listing roll numbers. You only need your roll number from the admit card."),
          ("Why can't I see my Prelims marks?", "UPSC releases marks and cut-offs for all stages only after the final result of the full examination cycle is announced."),
          ("Does the Prelims score count in the final rank?", "No. Prelims only decides who qualifies for the Mains. The final rank is based on Mains and Personality Test marks."),
          ("Is the result sent by email or SMS?", "Candidates may receive a message, but the official notice on upsc.gov.in is the only source to rely on.")])

add(slug="ibps-po-clerk-selection-process", title="IBPS PO and Clerk Selection Process: Stages, Marks and Result Guide",
    desc="Understand the IBPS PO and Clerk selection process: Prelims, Mains and Interview stages, marks, sectional cut-offs, how to check results on ibps.in and what happens after.",
    h1="IBPS PO and Clerk selection process and how to check the result", minutes=6,
    official=("IBPS official website", "https://www.ibps.in"),
    facts=[("Conducting body", "Institute of Banking Personnel Selection"), ("Result website", "ibps.in"),
           ("Login to see scorecard", "Registration/rol
