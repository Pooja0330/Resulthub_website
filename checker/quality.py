#!/usr/bin/env python3
"""Content quality rules shared by the scanner and the page builders.

is_non_exam_notice(title)  -> the item does not belong on an exam site (company
                              filings, tenders, events, power cuts, website menus).
                              It is never saved, and old ones are removed.
is_vague_title(title)      -> may be a real notice, but the title names no exam or
                              post ("Exam Schedule"). It stays searchable but is
                              not shown on the homepage or the list pages.

Uses only the standard library, because pages.yml builds without pip packages.
"""
import re

# Company and office paperwork. Never an exam notice, whatever else the title says.
BUSINESS_RE = re.compile(
    r"\be-?voting\b|\bvoting results?\b|\bAGM\b|\bshareholders?\b|\bdividends?\b|\btenders?\b|\be-?auction\b|\bstock exchange\b|\btrading window\b|\bfinancial results?\b|\banalyst (?:presentation|meet|call)\b|"
    r"\binvestors? (?:presentation|meet|call|relations page)\b|\bearnings call\b|\bpostal ballot\b|"
    r"\bshareholding pattern\b|\bannual general meeting\b|\bextra-?ordinary general meeting\b|"
    r"\bboard meeting\b|\bfund raising\b|\bshare certificates?\b|\bintimation loss\b|"
    r"\bpre-?bid\b|\bbid (?:corrigendum|number|document)\b|\bgem[_/]20\d\d\b|\brequest for (?:proposal|quotation)\b|"
    r"^corrigendum\s*-?\s*[ivx\d]*\s*-?\s*request for\b|"
    r"\bcomprehensive security services\b|\bpmfme\b|\binvestment promotion area\b",
    re.I)

# Local news and events. Dropped only when the title has no exam or job wording.
EVENT_RE = re.compile(
    r"\bpower (?:shutdown|cut|outage)\b|\bwater supply\b|\bliberation day\b|\bcarol singing\b|"
    r"\bbiennale\b|\bfestival\b|\bcelebrat(?:ed|es|ion|ions)\b|\bcompetitions?\b|\bvvpats?\b|\bevms?\b|"
    r"\bmusu election\b|\bstudent union election\b|\binternet services? will\b|\bavailability of psychologist\b|"
    r"\binviting suggestions\b|\bsubmission of views\b", re.I)
EXAM_WORDS_RE = re.compile(
    r"\bexam(?:s|ination|inations)?\b|\brecruit|\bvacanc|\badmit card|\bhall ticket|\banswer key|\binterview\b|"
    r"\bposts?\b|\bentrance\b|\bmerit list\b|\bcut.?off\b|\badmissions?\b|\btime.?table\b", re.I)

# Website menu labels. Three or more different ones in a title mean the scanner
# picked up a menu, not a notice.
MENU_LABELS = [re.compile(p, re.I) for p in (
    r"\bacademic calendar\b", r"\bhostels?\b", r"\bannual reports?\b", r"\bgallery\b", r"\bfaq", r"\blibrary\b",
    r"\bgrievance", r"\banti-?ragging\b", r"\bfee payment\b", r"\bcareer counselling\b", r"\barchives?\b",
    r"\bcirculars?\b", r"\buseful links\b", r"\bcitizen (?:charter|services)\b", r"\bcurrent openings\b",
    r"\bwhat are we looking for\b", r"\bdownload forms\b", r"\b(?:previous years? )?question papers?\b",
    r"\bview all\b", r"\bstudent welfare\b", r"\bhelpdesk\b", r"\bofficial directory\b", r"\bprospectus\b",
    r"\bsyllabus\b", r"\bcommittees\b", r"\bnews (?:&|and) events\b", r"\buser'?s? manual\b", r"\bold results\b",
    r"\bapply online\b", r"\bgeneral notice\b", r"\bonline provisional marksheet\b", r"\bright to information\b",
    r"\bstaff & activities\b", r"\bcurriculum framework\b", r"\brecruitment results\b", r"\bbreadcrumb\b",
    r"\bwhy (?:join )?s(?:bi|ebi)\b", r"\bjoin sbi\b", r"\bcareer (?:growth|opportunities)\b", r"\bnss cell\b",
    r"\bstudy material\b", r"\bsports department\b", r"\bcandidate corner\b", r"\brecruitment calendar\b",
    r"\btransparency (?:&|and) objectivity\b", r"\balumni\b", r"\biqac\b", r"\bforeign relations\b", r"\bacademic info\b")]

# Portals such as goa.gov.in: "18 DEC 2026 Power cut 18 DEC 2026 Scholarship ...".
CAPS_DATE = r"\d{1,2} (?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC) 20\d\d"
JOINED_RE = re.compile(rf"^\s*{CAPS_DATE}\b.+\b{CAPS_DATE}\s+[A-Z]")

# One research scholar's own PhD result or viva. Not useful to other students, and it names a person.
PHD_RE = re.compile(r"\bph\.?\s?d\b", re.I)
PHD_PERSONAL_RE = re.compile(r"\bviva\b|\bresult notifications?\b|\bnotification (?:of|for the) results?\b|"
                             r"\bph\.?\s?d\.? results? of\b|\bcourse ?work\b", re.I)
PHD_KEEP_RE = re.compile(r"\badmissions?\b|\bentrance\b|\binterview\b|\bexamination\b(?! notification)|\bcbt\b", re.I)

GENERIC_WORDS = set(
    "a and any for in is new of on or our out the to with 1 2 click here view more details download link links pdf "
    "kb mb latest important public notice notices notification notifications online application form forms apply "
    "exam exams examination examinations schedule schedules date dates calendar soon result results admit card cards "
    "hall ticket tickets score scorecard answer key keys duplicate information bulletin corrigendum addendum press "
    "release current recruitment openings vacancy vacancies interview session old written final provisional objection "
    "tracker eligibility criteria certificate admission admissions merit list home page status check your marks "
    "validate published personal screening test download direct".split())


def is_menu_text(title):
    return sum(bool(label.search(title)) for label in MENU_LABELS) >= 3


def is_non_exam_notice(title):
    title = " ".join(str(title or "").split())
    if BUSINESS_RE.search(title) or JOINED_RE.search(title) or is_menu_text(title):
        return True
    return bool(EVENT_RE.search(title)) and not EXAM_WORDS_RE.search(title)


def is_personal_phd_result(title):
    text = str(title or "")
    return bool(PHD_RE.search(text) and PHD_PERSONAL_RE.search(text) and not PHD_KEEP_RE.search(text))


def is_vague_title(title):
    """True when no word says which exam, post or authority the notice is about."""
    words = re.findall(r"[^\W\d_]+", str(title or "").lower())
    return not any(len(w) > 1 and w not in GENERIC_WORDS for w in words)
