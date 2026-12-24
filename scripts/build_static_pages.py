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
<h2>Who runs GoResultHub</h2>
<p>GoResultHub is run by <strong>Pooja Mahant</strong> from India. The notice lists are collected automatically from official websites. The guides are prepared separately from official notices and other published sources, with AI tools used to help write and check them.</p>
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
           ("Login to see scorecard", "Registration/roll number and password or date of birth"), ("PO stages", "Prelims, Mains, Interview"), ("Clerk stages", "Prelims, Mains")],
    body="""<p>IBPS conducts the Common Recruitment Process (CRP) for public sector banks. Understanding the stages makes each result notice easier to read. The exact pattern can change from year to year, so confirm the details in the official notification for your cycle.</p>
<h2>IBPS PO (Probationary Officer) stages</h2>
<ol>
<li><strong>Preliminary exam.</strong> An online test of 100 marks in 60 minutes with English Language, Quantitative Aptitude and Reasoning Ability. It is qualifying in nature: Prelims marks are used to shortlist candidates and are not added to the final score.</li>
<li><strong>Main exam.</strong> An objective test of 200 marks and a descriptive test of 25 marks (letter and essay writing).</li>
<li><strong>Interview.</strong> 100 marks. Candidates who clear the Mains cut-offs are called.</li>
</ol>
<p>The final merit list uses the Mains and Interview scores in a fixed ratio, with the Mains carrying more weight (80:20 in recent cycles). Provisional allotment to banks follows, based on rank, category and preferences.</p>
<h2>IBPS Clerk stages</h2>
<ol>
<li><strong>Preliminary exam.</strong> 100 marks, 60 minutes, English, Numerical Ability and Reasoning.</li>
<li><strong>Main exam.</strong> A longer objective test covering General/Financial Awareness, English, Quantitative Aptitude and Reasoning. The Clerk recruitment has no interview; the Mains score decides the final merit, subject to state-wise vacancies and language proficiency.</li>
</ol>
<h2>Sectional cut-offs</h2>
<p>For most IBPS exams you must clear <strong>both</strong> the overall cut-off and the cut-off in each section. A high total can still fail if one section is below its sectional cut-off, so balance your preparation across sections. There is negative marking for wrong answers in the objective papers (one-fourth of the marks allotted).</p>
<h2>How to check your IBPS result and scorecard</h2>
<ol>
<li>Open <strong>ibps.in</strong> and go to the <strong>CRP</strong> section for your recruitment (PO/MT or Clerk).</li>
<li>Open the <strong>Result</strong> notice for the stage you appeared in, for example "Preliminary Online Exam Result".</li>
<li>Click the result link and log in with your <strong>registration or roll number</strong> and your <strong>password or date of birth</strong>, as the page asks.</li>
<li>View your status and, once released, your scorecard. Download and save it.</li>
</ol>
<p>The result link is usually active only for a limited period, so download the scorecard as soon as it appears.</p>
<h2>After the result</h2>
<ul>
<li>Check the official site for the <strong>Mains call letter</strong> and the exam date after Prelims.</li>
<li>For the Interview, upload or bring the documents listed in the notice. Missing documents can cost you the seat.</li>
<li>Ignore anyone who promises a job for money. IBPS selection is based only on exam marks.</li>
</ul>
<p>If the official website is slow, see <a href="result-website-not-opening.html">what to do when a result website is not opening</a>.</p>""",
    faqs=[("Do Prelims marks count in the final IBPS PO result?", "No. Prelims is qualifying and is used to shortlist candidates for the Mains. The final merit uses Mains and Interview marks."),
          ("Is there an interview for IBPS Clerk?", "No. IBPS Clerk selection is based on the Mains exam score, subject to vacancies and language proficiency."),
          ("What is a sectional cut-off?", "A minimum score you must reach in each section in addition to the overall cut-off. Missing it in any one section can disqualify you."),
          ("Where can I see my IBPS scorecard?", "On the official ibps.in website, through the result link for your stage, after logging in with your registration or roll number and password or date of birth.")])

add(slug="how-to-check-ca-exam-result", title="How to Check CA Foundation, Inter and Final Result on the ICAI Website",
    desc="Step-by-step guide to check your CA Foundation, Intermediate or Final result on the ICAI website, passing marks, what to do if the site is down, and how to apply for verification.",
    h1="How to check the CA Foundation, Inter and Final result", minutes=5,
    official=("ICAI official website", "https://www.icai.org"),
    facts=[("Conducting body", "Institute of Chartered Accountants of India (ICAI)"), ("Result website", "icai.nic.in / icai.org"),
           ("Login details", "Roll number and registration number"), ("Levels", "Foundation, Intermediate, Final")],
    body="""<p>The Institute of Chartered Accountants of India (ICAI) publishes CA results online shortly before the date announced on its website. Results are checked by entering your own details, so no one else can see your marks.</p>
<h2>Step-by-step: check your CA result</h2>
<ol>
<li>Go to the official ICAI results page. Type <strong>icai.nic.in</strong> or open <strong>icai.org</strong> and look for the <strong>Result</strong> link for your level (Foundation, Intermediate or Final).</li>
<li>Select the exam cycle (for example, the month and year of your attempt).</li>
<li>Enter your <strong>roll number</strong> and your <strong>registration number</strong> (or the PIN or code the page asks for) exactly as shown on your admit card or registration letter.</li>
<li>Enter the captcha if shown and submit.</li>
<li>Your marks, result status and group-wise details appear on screen. Take a screenshot and download a copy.</li>
</ol>
<p>ICAI often also sends results by SMS or email to the registered mobile number and email address, but the website is the reference to rely on.</p>
<h2>Passing marks</h2>
<p>The general rule for the CA examinations is that you need <strong>at least 40% in each paper and 50% overall</strong> in the group (or in the whole exam at Foundation level) to pass. The exact scheme can differ between the old and new syllabus, and ICAI may amend it, so confirm it in the latest ICAI exam notification.</p>
<h2>Understanding your result</h2>
<ul>
<li><strong>Passed:</strong> you have qualified in the group or level. Look at the next step, such as registration for the next level or articleship.</li>
<li><strong>Not passed:</strong> you may reattempt in a later cycle. Check whether exemptions in individual papers apply to you under the scheme you follow.</li>
<li><strong>Result withheld or under review:</strong> contact the ICAI examination department using the details on the official website.</li>
</ul>
<h2>Verification of marks and copies of answer scripts</h2>
<p>ICAI offers a facility to apply for <strong>verification of marks</strong> and for a <strong>photocopy of the answer script</strong> within a time limit after the result, with a fee. The steps and last date are given on the official website for each cycle, so apply only through the ICAI portal.</p>
<h2>If the ICAI website is slow or not loading</h2>
<p>Result day traffic is very high. Try again after a short while, use the alternative result link on the official site if one is shown, or read <a href="result-website-not-opening.html">what to do when a result website is not opening</a>. Do not use unofficial "result" websites that ask for extra details or a payment.</p>""",
    faqs=[("What details do I need to check my CA result?", "Your roll number and registration number (or the PIN the page asks for), as shown on your admit card or registration letter."),
          ("What are the passing marks in the CA exam?", "Generally 40% in each paper and 50% overall in the group or exam. Confirm the exact rule for your scheme on the ICAI website."),
          ("Can I get my answer script checked again?", "ICAI allows an application for verification of marks and for a copy of the answer script within a time limit and fee. Apply only on the official portal."),
          ("Is the result also sent by SMS?", "ICAI may send it to the registered mobile number or email, but always confirm on the official website.")])

add(slug="ielts-score-guide", title="IELTS Score Guide: Band Scores, Results Timeline and Validity",
    desc="Understand IELTS band scores, how the overall score is calculated and rounded, when results arrive, how long your Test Report Form is valid and how to send it to universities.",
    h1="IELTS score guide: band scores, results timeline and validity", minutes=5,
    official=("IELTS official website", "https://ielts.org"),
    facts=[("Scale", "Bands 0 to 9, in half-band steps"), ("Sections", "Listening, Reading, Writing, Speaking"),
           ("Results", "About 3 to 5 days (computer) / 13 days (paper)"), ("Validity", "2 years from the test date")],
    body="""<p>IELTS (International English Language Testing System) is accepted by universities, employers and immigration departments in many countries. It reports your English ability on a band scale rather than as a percentage.</p>
<h2>How IELTS scoring works</h2>
<p>You get a band score from 0 to 9 for each of the four skills: Listening, Reading, Writing and Speaking. Your <strong>overall band score</strong> is the average of the four scores, rounded to the nearest half band.</p>
<h3>How rounding works</h3>
<ul>
<li>An average ending in .25 is rounded <strong>up</strong> to the next half band (for example 6.25 becomes 6.5).</li>
<li>An average ending in .75 is rounded <strong>up</strong> to the next whole band (for example 6.75 becomes 7.0).</li>
<li>An average ending in .125 or .625 is rounded <strong>down</strong>.</li>
</ul>
<h2>What the bands mean in general</h2>
<ul>
<li><strong>Band 9</strong>: expert user. <strong>Band 8</strong>: very good user.</li>
<li><strong>Band 7</strong>: good user, with some inaccuracies. <strong>Band 6</strong>: competent user.</li>
<li><strong>Band 5</strong>: modest user. Below 5 shows limited command of English.</li>
</ul>
<p>Each university sets its own minimum. Many programmes ask for an overall band of 6.0 to 7.0 and sometimes a minimum in every section, so check the course page of every institution you apply to.</p>
<h2>When do you get your result?</h2>
<p>Computer-delivered IELTS results usually arrive within <strong>3 to 5 days</strong>. Paper-based results arrive about <strong>13 days</strong> after the test. Your test centre or the IELTS booking site shows the exact date, and the online result is generally available for a limited period, so save it when it appears.</p>
<h2>Test Report Form (TRF) and validity</h2>
<p>Your official Test Report Form is valid for <strong>2 years</strong> from the test date. Universities and immigration offices will not accept an older score, so plan your applications around this window.</p>
<h2>Sending your score to universities</h2>
<ul>
<li>You can send electronic results directly to institutions through your IELTS account or your test centre.</li>
<li>Check how many free score reports your booking includes, and whether each institution wants an electronic or a paper copy.</li>
<li>Always use the <strong>official</strong> IELTS channels. Never share your TRF number or login with agents who ask for them for a fee.</li>
</ul>
<h2>If your score is lower than expected</h2>
<p>You can request an <strong>Enquiry on Results</strong> (a re-mark) within a limited period after the result, for a fee. If the mark changes, the fee is refunded. Compare the cost and the time against retaking the test.</p>
<p>Planning other exams? See our guides for the <a href="gre-score-guide.html">GRE</a> and <a href="gmat-score-guide.html">GMAT</a>.</p>""",
    faqs=[("How long is an IELTS score valid?", "Two years from the test date."),
          ("How is the overall IELTS band calculated?", "It is the average of Listening, Reading, Writing and Speaking, rounded to the nearest half band."),
          ("What is a good IELTS score?", "It depends on the university or country. Many programmes ask for an overall 6.0 to 7.0, and some set minimums for each section."),
          ("Can I get my IELTS result re-checked?", "Yes. You can apply for an Enquiry on Results within the time limit. The fee is refunded if the score changes.")])

add(slug="gre-score-guide", title="GRE Score Guide: Score Range, Results Timeline and Validity",
    desc="Understand GRE scoring: Verbal and Quant 130 to 170, Analytical Writing 0 to 6, when official scores arrive, five-year validity and how to send scores to universities.",
    h1="GRE score guide: scoring, results timeline and validity", minutes=5,
    official=("ETS GRE official page", "https://www.ets.org/gre"),
    facts=[("Verbal / Quant", "130 to 170 (1-point steps)"), ("Analytical Writing", "0 to 6 (half-point steps)"),
           ("Official scores", "Usually about 8 to 10 days"), ("Validity", "5 years")],
    body="""<p>The GRE General Test is used for admission to many graduate and business programmes. It has three scored measures, and each programme decides which ones matter most to it.</p>
<h2>How the GRE is scored</h2>
<ul>
<li><strong>Verbal Reasoning:</strong> 130 to 170, in 1-point increments.</li>
<li><strong>Quantitative Reasoning:</strong> 130 to 170, in 1-point increments.</li>
<li><strong>Analytical Writing:</strong> 0 to 6, in half-point increments, scored on your essay responses.</li>
</ul>
<p>There is no single combined score. Universities look at the two section scores and the writing score separately, and engineering and quantitative programmes often care more about Quant while humanities programmes weigh Verbal and Writing.</p>
<h2>Unofficial and official scores</h2>
<p>At the end of the test you see <strong>unofficial</strong> Verbal and Quantitative scores on screen. Your <strong>official</strong> scores, including the Analytical Writing score, are normally available in your ETS account about <strong>8 to 10 days</strong> after the test, and sometimes a little later when writing responses take longer to score. Universities only use official scores.</p>
<h2>Score validity</h2>
<p>GRE scores are valid for <strong>5 years</strong> from the test date. If you plan to apply in a later cycle, check that your score will still be valid when you submit your application.</p>
<h2>How to send your scores</h2>
<ol>
<li>On test day, you can choose up to <strong>four free score recipients</strong> (universities or programmes) before you see your scores.</li>
<li>After the test you can send additional score reports through your ETS account for a fee.</li>
<li>Choose the right institution and department codes from the ETS list. A wrong code can delay your application.</li>
</ol>
<h2>What is a good GRE score?</h2>
<p>There is no universal answer. Check the admitted-student profile and the minimum requirements of each programme. As a general guide, competitive programmes often look for Quant and Verbal scores well above the midpoint of 150, but requirements vary widely, and some universities have made the GRE optional.</p>
<h2>Retaking the GRE</h2>
<p>You can retake the test after a waiting period set by ETS. Many programmes accept your best score, and ETS offers a ScoreSelect option so you can choose which test dates to send. Confirm the retake limits on the official ETS website.</p>
<p>See also: <a href="gmat-score-guide.html">GMAT score guide</a> and <a href="ielts-score-guide.html">IELTS score guide</a>.</p>""",
    faqs=[("What is the GRE score range?", "Verbal and Quantitative are each scored 130 to 170, and Analytical Writing 0 to 6."),
          ("How long are GRE scores valid?", "Five years from the test date."),
          ("When do I get my official GRE score?", "Usually about 8 to 10 days after the test, in your ETS account."),
          ("How many universities can I send scores to for free?", "Up to four score recipients on test day. Additional reports cost extra.")])

add(slug="gmat-score-guide", title="GMAT Score Guide: Scoring, Results Timeline and Validity",
    desc="Understand GMAT Focus Edition scoring, section scores, when official scores arrive, five-year validity and how to send your score to business schools.",
    h1="GMAT score guide: scoring, results timeline and validity", minutes=4,
    official=("GMAC official website", "https://www.mba.com"),
    facts=[("Total score (Focus Edition)", "205 to 805"), ("Sections", "Quantitative, Verbal, Data Insights (60 to 90 each)"),
           ("Official score", "Usually about a week"), ("Validity", "5 years")],
    body="""<p>The GMAT is the admissions test used by many business schools for MBA and other management programmes. The current <strong>GMAT Focus Edition</strong> reports a total score and three section scores.</p>
<h2>How the GMAT Focus Edition is scored</h2>
<ul>
<li><strong>Total score:</strong> 205 to 805, in 10-point steps.</li>
<li><strong>Section scores:</strong> Quantitative Reasoning, Verbal Reasoning and Data Insights, each scored from 60 to 90.</li>
</ul>
<p>Business schools differ in how they use the sections. A programme that values analytical ability may look closely at Quantitative and Data Insights, so check each school's class profile.</p>
<h2>Unofficial and official scores</h2>
<p>You see an <strong>unofficial score</strong> at the end of the test and can decide whether to keep or cancel it according to the options offered by the test provider. The <strong>official score</strong> is usually available in your account about <strong>a week</strong> after the test. Schools only accept official scores.</p>
<h2>Score validity</h2>
<p>GMAT scores are valid for <strong>5 years</strong> from the test date. Business schools may have their own rules on how recent a score must be, so confirm on the admissions page of each school.</p>
<h2>Sending your score to schools</h2>
<ol>
<li>Your test registration includes a number of <strong>free score recipients</strong>. You can pick schools before or after the test, within the allowed period.</li>
<li>Extra score reports can be bought later through your online account.</li>
<li>Use the exact programme codes from the official list so the score reaches the right programme.</li>
</ol>
<h2>What is a good GMAT score?</h2>
<p>It depends on the school and programme. Look at the middle range of admitted students for your target programmes and compare your practice test results with it. Remember that your essays, work experience and recommendations matter too.</p>
<h2>Retaking the GMAT</h2>
<p>The provider limits how often you can test in a year and in total, and sets waiting periods between attempts. Check the current policy on the official GMAC website before booking again.</p>
<p>See also: <a href="gre-score-guide.html">GRE score guide</a> and <a href="ielts-score-guide.html">IELTS score guide</a>.</p>""",
    faqs=[("What is the GMAT Focus Edition score range?", "The total score ranges from 205 to 805, with Quantitative, Verbal and Data Insights each scored 60 to 90."),
          ("How long is a GMAT score valid?", "Five years from the test date."),
          ("When do I get my official GMAT score?", "Usually about a week after the test, in your online account."),
          ("Do business schools accept the GRE instead?", "Many do, but each school sets its own policy. Check the admissions page of every programme.")])

add(slug="result-website-not-opening", title="Result Website Not Opening? 10 Things to Do on Result Day",
    desc="Official result website down or slow? Practical steps to check your result safely, avoid fake result sites and use alternatives like DigiLocker, UMANG and SMS.",
    h1="Result website not opening? What to do on result day", minutes=4,
    official=("DigiLocker", "https://www.digilocker.gov.in"),
    facts=[("Typical cause", "Very heavy traffic in the first hour"), ("Best time to retry", "Late evening or early morning"),
           ("Official domains", ".gov.in, .nic.in, .ac.in and the authority's own site"), ("Never share", "OTP, password or payment details")],
    body="""<p>On result day, millions of students open the same website at once, and even well-run official sites slow down or show errors. Here is how to get your result without risking your data.</p>
<h2>10 steps to try</h2>
<ol>
<li><strong>Wait a few minutes, then refresh once.</strong> Pressing refresh repeatedly adds to the load and can get your connection blocked by the server.</li>
<li><strong>Retry off-peak.</strong> The first hour after the result is announced is the busiest. Late evening or early morning is usually faster.</li>
<li><strong>Try the alternative links.</strong> Many authorities list several result links or mirror servers on their notice. Use only the ones shown on the official website.</li>
<li><strong>Switch network.</strong> If your broadband is slow, try mobile data, or the reverse.</li>
<li><strong>Use a different browser or a private window,</strong> and clear the cache if the page keeps showing an old error.</li>
<li><strong>Check DigiLocker or UMANG.</strong> Some boards and exams publish marksheets and results on DigiLocker or UMANG. Check whether your exam is available there.</li>
<li><strong>Look for an SMS or IVRS facility.</strong> Some boards offer results by SMS. The official notice gives the exact format and number.</li>
<li><strong>Follow the authority's official social media account</strong> for status updates and any change of link.</li>
<li><strong>Save the result</strong> as a PDF or screenshot as soon as it loads, in case the site goes down again.</li>
<li><strong>Keep your details ready:</strong> roll number, registration number, date of birth and admit card, so you do not waste time when the page opens.</li>
</ol>
<h2>Stay safe from fake result websites</h2>
<p>When an official site is down, fake sites appear that look similar. Protect yourself:</p>
<ul>
<li>Check the address bar. Official sites usually end in <strong>.gov.in, .nic.in</strong> or <strong>.ac.in</strong>, or are the authority's own known domain.</li>
<li><strong>Never</strong> enter an OTP, password, bank detail or payment on a result page. Real result pages do not ask for them.</li>
<li>Be careful with links shared on messaging groups. Type the official address yourself.</li>
<li>Ignore anyone offering a "guaranteed" result, rank change or marksheet for money.</li>
</ul>
<h2>What GoResultHub does</h2>
<p>We list new notices with a link to the issuing authority and post them on our <a href="https://t.me/+syZNzwGOHGc0YTBl" target="_blank" rel="noopener noreferrer">Telegram channel</a>. We never host results or ask for your login details. For stage-by-stage help, read our guides for <a href="how-to-check-upsc-result.html">UPSC</a>, <a href="ibps-po-clerk-selection-process.html">IBPS</a> and <a href="how-to-check-ca-exam-result.html">CA</a> results.</p>""",
    faqs=[("Why does the result site crash on result day?", "Millions of students visit at once, which overloads the servers. It usually improves after the first hour."),
          ("Can I check my result without the official website?", "Some results are available through DigiLocker, UMANG or SMS. Check the official notice for your exam."),
          ("How do I know a result website is real?", "Check that the address belongs to the authority, such as .gov.in, .nic.in or .ac.in, and that it never asks for OTP or payment."),
          ("Does GoResultHub show my result?", "No. We link to the official website. We never collect roll numbers or passwords.")])


add(**{'slug': 'cbse-board-exam-2027', 'title': 'CBSE Date Sheet 2027: Class 10 and 12 Dates and Gaps | GoResultHub', 'desc': 'CBSE 2027 date sheet for Class 10 and 12 from 16 February: main subject dates, free days before each paper, second Class 10 exam rules and result steps.', 'h1': 'CBSE board exams 2027: Class 10 and 12 dates, study gaps and May exam rules', 'minutes': 6, 'facts': [('Exams start', '16 February 2027'), ('Class 10 ends', '9 March 2027'), ('Class 12 ends', '9 April 2027'), ('Second Class 10 exam', 'May 2027 (dates awaited)')], 'body': '<p class="lead">CBSE released the 2027 date sheet on 6 November 2026. <strong>Class 10 and Class 12 exams both start on Tuesday, 16 February 2027.</strong> Below you get the main dates, the free days before each paper, and how the second Class 10 exam in May works.</p>\n<h2>Class 10 date sheet: main subjects</h2>\n<table><thead><tr><th>Date</th><th>Subject</th><th>Free days before it</th></tr></thead><tbody><tr><td>Wed, 17 February</td><td>Mathematics (Standard and Basic)</td><td>–</td></tr><tr><td>Mon, 22 February</td><td>Science</td><td>4</td></tr><tr><td>Wed, 24 February</td><td>Computer Applications / Information Technology</td><td>1</td></tr><tr><td>Fri, 26 February</td><td>English</td><td>1 (3 without the computer paper)</td></tr><tr><td>Mon, 1 March</td><td>Sanskrit</td><td>2</td></tr><tr><td>Wed, 3 March</td><td>Hindi (Course A and B)</td><td>1 (4 without Sanskrit)</td></tr><tr><td>Mon, 8 March</td><td>Social Science</td><td>4</td></tr></tbody></table>\n<p>Papers start at 10:30 am and end at 1:30 pm. The computer paper ends at 12:30 pm. The last Class 10 paper is on 9 March. Maths comes almost at once, on the second day, so it needs to be ready <em>before</em> the exams start.</p>\n<h2>Class 12 date sheet: main subjects</h2>\n<table><thead><tr><th>Date</th><th>Subject</th></tr></thead><tbody><tr><td>Tue, 16 February</td><td>Physics</td></tr><tr><td>Thu, 18 February</td><td>Physical Education</td></tr><tr><td>Tue, 23 February</td><td>Accountancy</td></tr><tr><td>Thu, 25 February</td><td>Geography</td></tr><tr><td>Sat, 27 February</td><td>Chemistry</td></tr><tr><td>Tue, 2 March</td><td>Psychology</td></tr><tr><td>Fri, 5 March</td><td>English Core</td></tr><tr><td>Tue, 9 March</td><td>Mathematics / Applied Mathematics</td></tr><tr><td>Sat, 13 March</td><td>Hindi Core</td></tr><tr><td>Tue, 16 March</td><td>Economics</td></tr><tr><td>Fri, 19 March</td><td>Political Science</td></tr><tr><td>Thu, 25 March</td><td>Biology</td></tr><tr><td>Sat, 27 March</td><td>History</td></tr><tr><td>Tue, 30 March</td><td>Sociology</td></tr><tr><td>Wed, 31 March</td><td>Computer Science / Informatics Practices</td></tr><tr><td>Thu, 1 April</td><td>Business Studies</td></tr></tbody></table>\n<p>These papers start at 10:30 am. The last Class 12 paper is on 9 April. There are many more subjects, so check yours in the <a href="https://www.cbse.gov.in/cbsenew/documents/Datesheet_ClassX%20_XII_2027_Main_06112026.pdf" target="_blank" rel="noopener noreferrer">official CBSE date sheet (PDF)</a>.</p>\n<h2>How much time you really get between papers</h2>\n<table><thead><tr><th>Stream</th><th>Free days before each paper</th></tr></thead><tbody><tr><td>Science with Maths (PCM)</td><td>Physics first, then 10 days before Chemistry, 5 before English, 3 before Maths</td></tr><tr><td>Science with Biology (PCB)</td><td>Physics first, then 10 days before Chemistry, 5 before English, 19 before Biology</td></tr><tr><td>Commerce</td><td>Accountancy first, then 9 days before English, 3 before Maths, 6 before Economics, 15 before Business Studies</td></tr><tr><td>Humanities</td><td>Geography first, then 7 days before English, 13 before Political Science, 7 before History</td></tr></tbody></table>\n<p>We counted only the subjects named in each row. An extra subject such as Hindi or Physical Education will use up some of these days.</p>\n<p><strong>What this means for you:</strong> use January for the papers with the <em>smallest</em> gap. For science students that is Physics, which comes first, and Maths, which has only three free days. Chemistry and Biology have long gaps, so you can finish their final revision during the exams.</p>\n<h2>Taking JEE Main too?</h2>\n<ul>\n<li>JEE Main Session 1 ends on 28 January. That leaves <strong>18 free days</strong> before the Class 12 Physics paper.</li>\n<li>JEE Main Session 2 is planned for 2 to 7 April. If you have Computer Science on 31 March, you get only one free day before it.</li>\n</ul>\n<p>See the <a href="jee-main-2027.html">JEE Main 2027 guide</a> for the city slip, admit card and timings.</p>\n<h2>The second Class 10 board exam in May 2027</h2>\n<p>CBSE now holds two Class 10 exams a year. The February one is compulsory. The May one is optional, and CBSE will announce its dates later.</p>\n<table><thead><tr><th>Your situation after the first exam</th><th>Can you take the May exam?</th></tr></thead><tbody><tr><td>Passed, but want better marks</td><td>Yes, in up to three subjects from Science, Maths, Social Science and languages</td></tr><tr><td>Placed in compartment</td><td>Yes, to clear those subjects</td></tr><tr><td>Missed three or more subjects</td><td><strong>No.</strong> You are placed in "Essential Repeat" and take the exam next year</td></tr></tbody></table>\n<p>So do not skip February papers thinking you will write them in May. That is the most costly mistake a Class 10 student can make this year.</p>\n<h2>Admit card and exam day</h2>\n<ul>\n<li><strong>Regular students</strong> get the admit card from their school. Private candidates download it from the CBSE website.</li>\n<li>Check your name, roll number, subject codes and centre as soon as you get it. Tell your school the same day if a subject code is wrong. Maths Standard is 041 and Basic is 241.</li>\n<li>Do not carry a phone or smartwatch. Read the instructions printed on your admit card for everything else.</li>\n</ul>\n<h2>How to check the result</h2>\n<p>CBSE usually declares results around May. You can check them on <a href="https://results.cbse.nic.in/" target="_blank" rel="noopener noreferrer">results.cbse.nic.in</a>, DigiLocker and the UMANG app with your roll number, school number and admit card ID. Keep your admit card safe until then. New CBSE notices appear on our <a href="exam-cbse-board.html">CBSE notices page</a>.</p>', 'official': ('CBSE date sheet 2027 (PDF)', 'https://www.cbse.gov.in/cbsenew/documents/Datesheet_ClassX%20_XII_2027_Main_06112026.pdf'), 'date': '2026-12-24', 'faqs': [('When do CBSE board exams 2027 start?', 'On Tuesday, 16 February 2027, for both Class 10 and Class 12.'), ('When is the CBSE Class 10 Maths exam in 2027?', 'On Wednesday, 17 February 2027, from 10:30 am to 1:30 pm, for both Standard and Basic.'), ('When is the Class 12 Physics exam?', 'On Tuesday, 16 February 2027. It is on the first day of the exams.'), ('Can I skip February and write only the May exam?', 'No. The first exam is compulsory. If you miss three or more subjects, you cannot take the May exam.'), ('How many subjects can I improve in May?', 'Up to three, from Science, Mathematics, Social Science and languages.')]})


def build_guides():
    out = {}
    for g in GUIDES_DEFS:
        others = [x for x in GUIDES_DEFS if x["slug"] != g["slug"]]
        related = "".join(f'<li><a href="{x["slug"]}.html">{esc(x["h1"])}</a></li>' for x in others[:4])
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faqs"]]}
        art_ld = {"@context": "https://schema.org", "@type": "Article", "headline": g["h1"], "description": g["desc"],
                  "mainEntityOfPage": f'{BASE}/{g["slug"]}.html', "inLanguage": "en-IN",
                  "author": {"@type": "Person", "name": "Pooja Mahant", "url": BASE + "/about.html"},
                  "publisher": {"@type": "Organization", "name": "GoResultHub", "url": BASE + "/"},
                  "datePublished": g.get("date", "2026-12-03"), "dateModified": g.get("date", "2026-12-03")}
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": BASE + "/guides.html"},
            {"@type": "ListItem", "position": 3, "name": g["h1"], "item": f'{BASE}/{g["slug"]}.html'}]}
        name, link = g["official"]
        inner = (f'<p class="byline">By <a href="about.html">Pooja Mahant</a>, GoResultHub &middot; Updated {REVIEWED} &middot; {g["minutes"]} min read</p>'
                 + key_facts(g["facts"])
                 + g["body"]
                 + faq(g["faqs"])
                 + f'<div class="official-box"><strong>Official source:</strong> <a href="{link}" rel="nofollow noopener" target="_blank">{esc(name)} &#8599;</a>'
                   '<br><span class="muted">Rules, dates and fees can change. Always confirm on the official website before you act.</span></div>'
                 + f'<h2>More guides</h2><ul class="related">{related}<li><a href="guides.html">All student guides</a></li></ul>')
        body = (f'<main class="prose-wrap"><article class="prose"><nav class="crumbs"><a href="./">Home</a> / <a href="guides.html">Guides</a></nav>'
                f'<h1>{g["h1"]}</h1>{inner}</article></main>')
        out[g["slug"] + ".html"] = shell(g["slug"] + ".html", g["title"], g["desc"], body, [art_ld, faq_ld, crumbs], "article")

    cards = "".join(
        f'<a class="guide-card" href="{g["slug"]}.html"><h3>{esc(g["h1"])}</h3><p>{esc(g["desc"])}</p>'
        f'<span>{g["minutes"]} min read &rarr;</span></a>' for g in GUIDES_DEFS)
    body = ('<main class="prose-wrap wide"><article class="prose"><p class="eyebrow dark">STUDENT GUIDES</p>'
            '<h1>Exam result and score guides</h1>'
            '<p class="lead">Plain-language, step-by-step guides for students. Each one links to the official source so you can verify every detail.</p>'
            f'<div class="guide-grid">{cards}</div>'
            '<h2>Full exam pages</h2><p>Dates, admit card, exam day and result steps for one exam.</p>'
            '<ul class="related"><li><a href="ca-exam-january-2027.html">CA January 2027</a></li><li><a href="jee-main-2027.html">JEE Main 2027</a></li>'
            '<li><a href="neet-ug-2027.html">NEET UG 2027</a></li><li><a href="cuet-ug-2027.html">CUET UG 2027</a></li><li><a href="gate-2027.html">GATE 2027</a></li>'
            '<li><a href="cat-2026.html">CAT 2026</a></li><li><a href="upsc-cse-2026.html">UPSC Civil Services 2026</a></li><li><a href="ssc-cgl-2026.html">SSC CGL 2026</a></li>'
            '<li><a href="ibps-po-2026.html">IBPS PO 2026</a></li><li><a href="sbi-po-2026.html">SBI PO 2026</a></li><li><a href="rrb-ntpc-2026.html">RRB NTPC 2026</a></li></ul>'
            '<h2>Looking for the latest notices?</h2><p>See the <a href="latest-results.html">latest results</a>, <a href="admit-cards.html">admit cards</a>, '
            '<a href="answer-keys.html">answer keys</a> and <a href="latest-jobs.html">job notifications</a>, or <a href="state.html">browse by state</a>.</p></article></main>')
    out["guides.html"] = shell("guides.html", "Exam Result and Score Guides for Students | GoResultHub",
                               "Step-by-step guides to check UPSC, IBPS and CA results, understand IELTS, GRE and GMAT scores, and stay safe on result day.", body)
    return out


CSS = """
/* ---- Guides and static pages (scripts/build_static_pages.py) ---- */
.prose-wrap{max-width:860px;margin:0 auto;padding:36px 18px 64px}.prose-wrap.wide{max-width:1040px}
.prose{background:#fff;border:1px solid #dce6f2;border-radius:20px;padding:clamp(22px,4vw,46px);box-shadow:0 10px 28px #153b6b0b;line-height:1.75;color:#26364d}
.prose h1{font-size:clamp(1.8rem,4vw,2.6rem);line-height:1.15;color:#17345b;letter-spacing:-.025em;margin:6px 0 14px}
.prose h2{font-size:1.45rem;color:#17345b;margin:34px 0 10px}.prose h3{font-size:1.1rem;color:#1c4a85;margin:22px 0 6px}
.prose p,.prose li{font-size:1.02rem}.prose ul,.prose ol{padding-left:22px}.prose li{margin:6px 0}
.prose a{color:#174f9c;font-weight:650;text-decoration:underline;text-decoration-color:#a9c4ec;text-underline-offset:3px}
.prose table{width:100%;border-collapse:collapse;margin:14px 0;font-size:.95rem}.prose th,.prose td{border:1px solid #dce6f2;padding:9px 12px;text-align:left;vertical-align:top}.prose th{background:#f2f7ff;color:#17345b}
.prose .lead{font-size:1.15rem;color:#3c506b}.prose .muted,.muted{color:#6b7b90;font-size:.9rem}
.byline{color:#6b7b90;font-size:.85rem;margin:0 0 18px}.crumbs{font-size:.85rem;color:#6b7b90;margin-bottom:6px}
.keyfacts{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:18px 0 8px}
.keyfacts div{background:#f2f7ff;border:1px solid #d9e6f8;border-radius:12px;padding:12px 14px}
.keyfacts span{display:block;font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;color:#5279ad;font-weight:800}
.keyfacts strong{display:block;font-size:.95rem;color:#17345b;margin-top:3px;line-height:1.4}
.faq details{border:1px solid #dce6f2;border-radius:12px;padding:4px 16px;margin:10px 0;background:#fafcff}
.faq summary{cursor:pointer;font-weight:750;color:#17345b;padding:12px 0}.faq details p{margin:0 0 14px}
.official-box{margin:30px 0 4px;background:#eef6ee;border:1px solid #cfe5d0;border-radius:12px;padding:14px 16px}
.related{list-style:none;padding:0}.related li{padding:8px 0;border-bottom:1px solid #edf1f7}
.guide-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:16px;margin:24px 0}
.guide-card{display:flex;flex-direction:column;background:#fff;border:1px solid #dce6f2;border-radius:16px;padding:20px;text-decoration:none!important;color:inherit!important;transition:transform .15s,box-shadow .15s}
.guide-card:hover{transform:translateY(-2px);box-shadow:0 10px 24px #153b6b18}
.guide-card h3{margin:0 0 8px;color:#17345b;font-size:1.08rem;line-height:1.35}.guide-card p{margin:0 0 14px;font-size:.88rem;color:#5d6e86;line-height:1.55}
.guide-card span{margin-top:auto;font-size:.82rem;font-weight:800;color:#174f9c}
.info-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:18px 0}
.info-card{background:#f2f7ff;border:1px solid #d9e6f8;border-radius:14px;padding:16px 18px}.info-card h3{margin:0 0 6px}
@media(max-width:580px){.prose{border-radius:14px;padding:20px 16px}.prose-wrap{padding:18px 10px 40px}}
"""


def main():
    pages = {}
    pages.update(trust_pages())
    pages.update(build_guides())
    for name, content in pages.items():
        (SITE / name).write_text(content, encoding="utf-8")
    css_path = SITE / "styles.css"
    css = css_path.read_text(encoding="utf-8")
    marker = "/* ---- Guides and static pages"
    if marker in css:
        css = css[:css.index(marker)].rstrip() + "\n"
    css_path.write_text(css + CSS, encoding="utf-8")
    print("Wrote", len(pages), "pages:", ", ".join(sorted(pages)))


if __name__ == "__main__":
    main()
