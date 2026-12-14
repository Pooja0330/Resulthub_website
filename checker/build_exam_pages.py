"""Build one page per exam (central, state, banking, railways, defence, teaching,
entrance, school boards, professional, private-sector and international), plus
an "All exams" hub. Each page shows live notices from site/data/results.json.

Run after checker/build_seo_pages.py:
    python checker/build_exam_pages.py
"""
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://goresulthub.com"
TODAY = datetime.now(timezone.utc)
TODAY_TXT = f"{TODAY.day} {TODAY.strftime('%B %Y')}"

# Hand-written exam pages that already exist on the site.
FEATURED = [
    ("upsc-cse-2026.html", "UPSC Civil Services (IAS/IPS/IFS)", "Central government"),
    ("ssc-cgl-2026.html", "SSC CGL", "Central government"),
    ("rrb-ntpc-2026.html", "RRB NTPC", "Railways"),
    ("ibps-po-2026.html", "IBPS PO", "Banking"),
    ("sbi-po-2026.html", "SBI PO", "Banking"),
    ("jee-main-2027.html", "JEE Main", "Engineering, medical and university entrance"),
    ("neet-ug-2027.html", "NEET UG", "Engineering, medical and university entrance"),
    ("cuet-ug-2027.html", "CUET UG", "Engineering, medical and university entrance"),
    ("gate-2027.html", "GATE", "Engineering, medical and university entrance"),
    ("cat-2026.html", "CAT", "Management, law and design entrance"),
    ("ca-exam-january-2027.html", "CA (ICAI)", "Professional courses"),
]

GROUP_ORDER = ["Central government", "Defence", "Railways", "Banking", "Teaching and research",
               "Engineering, medical and university entrance", "Management, law and design entrance",
               "State entrance exams", "School boards", "Professional courses", "Private-sector hiring tests",
               "International tests"]

# slug, name, group, body, url, match regex, exclude regex, about, stages
EXAMS = [
    # ---------- Central government ----------
    ("ssc-chsl", "SSC CHSL", "Central government", "Staff Selection Commission", "https://ssc.gov.in/",
     r"\bCHSL\b|Combined Higher Secondary", "",
     "SSC CHSL (Combined Higher Secondary Level) recruits Class 12 pass candidates for central government posts such as Lower Division Clerk, Junior Secretariat Assistant, Postal and Sorting Assistant and Data Entry Operator.",
     ["Tier 1: an objective computer-based test of English, reasoning, quantitative aptitude and general awareness.",
      "Tier 2: a computer-based exam with a skill or typing test, depending on the post.",
      "Document verification before final allocation of posts."]),
    ("ssc-mts", "SSC MTS and Havaldar", "Central government", "Staff Selection Commission", "https://ssc.gov.in/",
     r"SSC.{0,30}(MTS|Multi[- ]Tasking|Havaldar)|(MTS|Multi[- ]Tasking|Havaldar).{0,30}SSC", "",
     "SSC MTS recruits Class 10 pass candidates as Multi-Tasking (Non-Technical) Staff in central government offices, and as Havaldar in CBIC and CBN.",
     ["A computer-based examination.", "Physical efficiency and standard tests, for Havaldar posts only.",
      "Document verification."]),
    ("ssc-gd-constable", "SSC GD Constable", "Central government", "Staff Selection Commission", "https://ssc.gov.in/",
     r"SSC.{0,20}GD|GD.{0,20}Constable", "",
     "SSC GD recruits Constables (General Duty) in the central armed police forces such as BSF, CISF, CRPF, ITBP and SSB, and Riflemen in Assam Rifles, among others.",
     ["A computer-based examination.", "Physical efficiency test (PET) and physical standard test (PST).",
      "Detailed medical examination and document verification."]),
    ("ssc-cpo", "SSC CPO (Delhi Police SI and CAPF SI)", "Central government", "Staff Selection Commission", "https://ssc.gov.in/",
     r"\bCPO\b|Sub[- ]Inspector.*(Delhi Police|CAPF)", "",
     "SSC CPO recruits Sub-Inspectors in Delhi Police and the central armed police forces.",
     ["Paper 1: a computer-based exam.", "Physical standard and endurance tests.",
      "Paper 2: English language and comprehension.", "Medical examination and document verification."]),
    ("upsc-nda", "UPSC NDA and NA", "Defence", "Union Public Service Commission", "https://www.upsc.gov.in/",
     r"\bNDA\b|National Defence Academy|Naval Academy", r"\bCDS\b",
     "The NDA and NA exam, held by UPSC twice a year, selects candidates for the Army, Navy and Air Force wings of the National Defence Academy and the Indian Naval Academy course.",
     ["A written exam with Mathematics and a General Ability Test.", "SSB interview conducted by the services.",
      "Medical examination, then a merit list by UPSC."]),
    ("upsc-cds", "UPSC CDS", "Defence", "Union Public Service Commission", "https://www.upsc.gov.in/",
     r"\bCDS\b|Combined Defence Services", "",
     "The Combined Defence Services exam, held by UPSC twice a year, selects graduates for the Indian Military Academy, Naval Academy, Air Force Academy and Officers' Training Academy.",
     ["A written exam: English, General Knowledge and Elementary Mathematics (the OTA course has no Mathematics paper).",
      "SSB interview conducted by the services.", "Medical examination, then the final merit list."]),
    ("upsc-capf", "UPSC CAPF Assistant Commandant", "Central government", "Union Public Service Commission", "https://www.upsc.gov.in/",
     r"\bCAPF\b|Assistant Commandant", "",
     "UPSC's CAPF exam recruits Assistant Commandants (Group A officers) in BSF, CRPF, CISF, ITBP and SSB.",
     ["Written papers: general ability and intelligence, and general studies, essay and comprehension.",
      "Physical standards and efficiency tests, and medical standards tests.", "Interview / personality test."]),
    ("afcat", "AFCAT (Indian Air Force)", "Defence", "Indian Air Force", "https://afcat.edcil.co.in/",
     r"\bAFCAT\b|Air Force Common Admission", "",
     "AFCAT is the Indian Air Force's online test for commissioned officer entry in the flying, ground duty (technical) and ground duty (non-technical) branches.",
     ["Online AFCAT exam (plus EKT for technical branches).", "Testing at an Air Force Selection Board (AFSB).",
      "Medical examination and final merit."]),
    # ---------- Railways ----------
    ("rrb-alp", "RRB ALP (Assistant Loco Pilot)", "Railways", "Railway Recruitment Boards", "https://indianrailways.gov.in/",
     r"\bALP\b|Assistant Loco Pilot", "",
     "RRB ALP recruits Assistant Loco Pilots for Indian Railways through the Railway Recruitment Boards.",
     ["CBT 1: a screening computer-based test.", "CBT 2: a computer-based test in two parts.",
      "Computer-based aptitude test (CBAT).", "Document verification and medical examination."]),
    ("rrb-group-d", "RRB Group D (Level 1)", "Railways", "Railway Recruitment Boards", "https://indianrailways.gov.in/",
     r"(RRB|RRC|Railway).{0,40}(Group[- ]?D|Level[- ]?1)|(Group[- ]?D|Level[- ]?1).{0,40}(RRB|RRC|Railway)", "",
     "RRB Group D (Level 1) recruits track maintainers, helpers, assistants and other Level 1 posts across Indian Railways.",
     ["A computer-based test.", "Physical efficiency test (PET).", "Document verification and medical examination."]),
    # ---------- Banking ----------
    ("ibps-clerk", "IBPS Clerk", "Banking", "Institute of Banking Personnel Selection", "https://www.ibps.in/",
     r"CRP[- ]?(CSA|Clerk)|IBPS\s*Clerk|Customer Service Associate", "",
     "IBPS Clerk (Customer Service Associate) recruits clerical staff for participating public sector banks. Vacancies are state-wise.",
     ["Preliminary exam: English, numerical ability and reasoning.",
      "Main exam: general/financial awareness, English, reasoning and quantitative aptitude.",
      "Provisional allotment based on the main exam; there is no interview. Knowledge of the state's official language is required."]),
    ("ibps-rrb", "IBPS RRB (Office Assistant and Officers)", "Banking", "Institute of Banking Personnel Selection", "https://www.ibps.in/",
     r"CRP[- ]?RRB|IBPS\s*RRB|Office Assistant|Officer Scale", "",
     "IBPS RRB recruits Office Assistants (Multipurpose) and Officers (Scale I, II and III) for Regional Rural Banks.",
     ["Office Assistant: preliminary and main exams.", "Officer Scale I: preliminary exam, main exam and interview.",
      "Officer Scale II and III: a single exam and an interview."]),
    ("ibps-so", "IBPS SO (Specialist Officer)", "Banking", "Institute of Banking Personnel Selection", "https://www.ibps.in/",
     r"CRP[- ]?SPL|IBPS\s*SO\b|IBPS.*Specialist Officer", r"Common Recruitment Process \(CRP\) CRP",
     "IBPS SO recruits specialist officers such as IT Officer, Agricultural Field Officer, Law Officer, HR/Personnel Officer and Marketing Officer for public sector banks.",
     ["Preliminary exam.", "Main exam with a professional knowledge test.", "Interview and provisional allotment."]),
    ("sbi-clerk", "SBI Clerk (Junior Associate)", "Banking", "State Bank of India", "https://sbi.co.in/web/careers",
     r"SBI\s*Clerk|Junior Associate", "",
     "SBI Clerk recruits Junior Associates (Customer Support and Sales) for the State Bank of India.",
     ["Preliminary exam.", "Main exam.", "Test of the specified local language, where required."]),
    ("rbi-grade-b-assistant", "RBI Grade B and RBI Assistant", "Banking", "Reserve Bank of India", "https://opportunities.rbi.org.in/",
     r"\bRBI\b", "",
     "The Reserve Bank of India recruits Grade B officers and Assistants through its own exams, published on the RBI Opportunities website.",
     ["Grade B: Phase I, Phase II and interview.", "Assistant: preliminary exam, main exam and a language proficiency test."]),
    # ---------- Teaching and research ----------
    ("ctet", "CTET", "Teaching and research", "Central Board of Secondary Education", "https://ctet.nic.in/",
     r"\bCTET\b|Central Teacher Eligibility", "",
     "CTET is the Central Teacher Eligibility Test conducted by CBSE. It is an eligibility test for teaching posts, not a recruitment by itself.",
     ["Paper I: for teachers of Classes 1 to 5.", "Paper II: for teachers of Classes 6 to 8.",
      "Candidates who qualify get a CTET certificate, which schools and governments accept as an eligibility condition."]),
    ("ugc-net", "UGC NET", "Teaching and research", "National Testing Agency", "https://ugcnet.nta.ac.in/",
     r"UGC[- ]?NET", r"CSIR",
     "UGC NET, conducted by NTA, decides eligibility for Junior Research Fellowship, Assistant Professor, and PhD admission in humanities, social sciences and related subjects.",
     ["A computer-based test with Paper 1 (teaching and research aptitude) and Paper 2 (your subject).",
      "Results are declared in categories: JRF and Assistant Professor, Assistant Professor and PhD, or PhD only."]),
    ("csir-net", "CSIR UGC NET", "Teaching and research", "National Testing Agency", "https://csirnet.nta.ac.in/",
     r"CSIR", "",
     "CSIR UGC NET, conducted by NTA, decides eligibility for Junior Research Fellowship, Assistant Professor and PhD admission in science subjects.",
     ["A single computer-based paper in your science subject, with parts A, B and C.",
      "Results declared for JRF, Lectureship/Assistant Professor and PhD eligibility."]),
    # ---------- Engineering / medical / university entrance ----------
    ("jee-advanced", "JEE Advanced", "Engineering, medical and university entrance", "Joint Admission Board (IITs)", "https://jeeadv.ac.in/",
     r"JEE\s*\(?Adv", "",
     "JEE Advanced is the entrance exam for the IITs. Only top-ranked JEE Main candidates can take it, and it is conducted by one of the IITs in rotation.",
     ["Two compulsory papers (Paper 1 and Paper 2) on the same day, covering Physics, Chemistry and Mathematics.",
      "Rank list, then seat allocation through JoSAA counselling.", "Architecture Aptitude Test (AAT) for B.Arch aspirants."]),
    ("cuet-pg", "CUET PG", "Engineering, medical and university entrance", "National Testing Agency", "https://exams.nta.ac.in/CUET-PG/",
     r"CUET\s*\(?PG", "",
     "CUET PG is NTA's entrance test for postgraduate admissions in central universities and other participating universities.",
     ["A computer-based test in the subject(s) you choose.", "Scores are used by each university for its own PG admission process."]),
    ("neet-pg-ini-cet", "NEET PG and INI-CET", "Engineering, medical and university entrance", "NBEMS / AIIMS", "https://natboard.edu.in/",
     r"NEET[- ]?PG|INI[- ]?CET|NBEMS", "",
     "NEET PG (by NBEMS) is the entrance for MD, MS and PG diploma courses. INI-CET (by AIIMS New Delhi) covers AIIMS, JIPMER, PGIMER and NIMHANS.",
     ["A computer-based exam.", "Rank or score card.", "Counselling by MCC or the institute concerned."]),
    ("aiims-exams", "AIIMS exams (nursing and paramedical)", "Engineering, medical and university entrance", "AIIMS New Delhi", "https://www.aiimsexams.ac.in/",
     r"\bAIIMS\b", r"INI[- ]?CET",
     "AIIMS New Delhi conducts entrance exams for nursing, paramedical and other courses, and some recruitment exams, on its exams portal.",
     ["Online registration and entrance exam, depending on the course.", "Results and counselling notices on the AIIMS exams portal."]),
    # ---------- Management, law and design ----------
    ("clat", "CLAT", "Management, law and design entrance", "Consortium of National Law Universities", "https://consortiumofnlus.ac.in/",
     r"\bCLAT\b|Common Law Admission", "",
     "CLAT is the entrance test for UG and PG law programmes at the National Law Universities and many other law schools.",
     ["A pen-and-paper test for UG (five-year LLB) and PG (LLM) programmes.",
      "Provisional answer key and objections.", "Results, then counselling by the Consortium."]),
    ("xat", "XAT", "Management, law and design entrance", "XLRI Jamshedpur", "https://xatonline.in/",
     r"\bXAT\b|Xavier Aptitude", "",
     "XAT is conducted by XLRI for admission to its management programmes; its scores are also accepted by many other business schools.",
     ["A computer-based test.", "Scorecard and percentile.", "Each institute's own shortlist, written ability test and interview."]),
    ("nift", "NIFT Admissions", "Management, law and design entrance", "National Institute of Fashion Technology", "https://www.nift.ac.in/",
     r"\bNIFT\b", "",
     "NIFT admits students to its design, fashion technology and management programmes across its campuses.",
     ["Written entrance tests (such as GAT and, for design, CAT).", "Situation test or interview, depending on the programme.",
      "Final merit and counselling."]),
    ("nata", "NATA", "Management, law and design entrance", "Council of Architecture", "https://www.nata.in/",
     r"\bNATA\b|Aptitude in Architecture", "",
     "NATA, conducted by the Council of Architecture, tests aptitude for the five-year B.Arch programme.",
     ["An aptitude test, which may be taken more than once in a cycle.", "A valid NATA score is required for B.Arch admissions."]),
    ("uceed-ceed", "UCEED and CEED", "Management, law and design entrance", "IIT Bombay", "https://www.uceed.iitb.ac.in/",
     r"UCEED|\bCEED\b", "",
     "UCEED is the entrance for B.Des at IIT Bombay, IIT Delhi, IIT Guwahati, IIT Hyderabad and other institutes; CEED is for M.Des and PhD in design.",
     ["A test with Part A and Part B.", "Rank list.", "Each institute's own admission process."]),
    # ---------- State entrance exams ----------
    ("mht-cet", "MHT CET", "State entrance exams", "State CET Cell, Maharashtra", "https://cetcell.mahacet.org/",
     r"MHT[- ]?CET|CET Cell", "",
     "MHT CET is Maharashtra's entrance for engineering, pharmacy and agriculture courses, run by the State CET Cell.",
     ["A computer-based test in the PCM or PCB group.", "Result with percentile.", "Centralised admission process (CAP)."]),
    ("kcet", "KCET (Karnataka)", "State entrance exams", "Karnataka Examinations Authority", "https://cetonline.karnataka.gov.in/kea/",
     r"\bKCET\b|\bUGCET\b", "",
     "KCET, run by the Karnataka Examinations Authority, is the entrance for professional courses such as engineering, farm science and pharmacy in Karnataka.",
     ["The entrance exam.", "Rank based on KCET marks and Class 12 marks.", "Document verification and seat allotment."]),
    ("wbjee", "WBJEE", "State entrance exams", "West Bengal Joint Entrance Examinations Board", "https://wbjeeb.nic.in/",
     r"WBJEE", "",
     "WBJEE is West Bengal's entrance for engineering, technology, pharmacy and architecture courses in the state.",
     ["The entrance exam.", "Rank card.", "Counselling and seat allotment."]),
    ("ap-eapcet", "AP EAPCET", "State entrance exams", "APSCHE", "https://cets.apsche.ap.gov.in/",
     r"AP\s*EAPCET|AP\s*EAMCET|APSCHE", "",
     "AP EAPCET is Andhra Pradesh's entrance for engineering, agriculture and pharmacy courses, held on behalf of APSCHE.",
     ["A computer-based test.", "Rank based on the test and Class 12 marks.", "Web counselling."]),
    ("tg-eapcet", "TG EAPCET (Telangana)", "State entrance exams", "TGCHE", "https://eapcet.tgche.ac.in/",
     r"(TS|TG)\s*EAPCET|(TS|TG)\s*EAMCET|TGCHE", "",
     "TG EAPCET (formerly TS EAMCET) is Telangana's entrance for engineering, agriculture and pharmacy courses, held on behalf of TGCHE.",
     ["A computer-based test.", "Rank card.", "Web counselling."]),
    # ---------- School boards ----------
    ("cbse-board", "CBSE Class 10 and 12", "School boards", "Central Board of Secondary Education", "https://www.cbse.gov.in/",
     r"\bCBSE\b", r"CTET|Scholarship|SCHOLARSHIP",
     "CBSE conducts the Class 10 and Class 12 board exams for its affiliated schools across India and abroad.",
     ["Board exams, usually in February and March.", "Results, usually around May, on the CBSE results website, DigiLocker and UMANG.",
      "Re-evaluation and supplementary (compartment) exams after the results."]),
    ("cisce-board", "CISCE ICSE and ISC", "School boards", "Council for the Indian School Certificate Examinations", "https://cisce.org/",
     r"CISCE|\bICSE\b|\bISC\b", "",
     "CISCE conducts the ICSE (Class 10) and ISC (Class 12) exams.",
     ["Board exams, usually in February and March.", "Results on the CISCE website and DigiLocker.", "Re-checking and improvement exams."]),
    ("nios", "NIOS", "School boards", "National Institute of Open Schooling", "https://results.nios.ac.in/",
     r"\bNIOS\b", "",
     "NIOS is India's national open school, with secondary and senior secondary exams held more than once a year.",
     ["Theory and practical exams in each session.", "Results on the NIOS results website."]),
    ("up-board", "UP Board (UPMSP)", "School boards", "Uttar Pradesh Madhyamik Shiksha Parishad", "https://upmsp.edu.in/",
     r"UPMSP|UP Board", "",
     "UPMSP conducts the High School (Class 10) and Intermediate (Class 12) exams in Uttar Pradesh, one of the largest boards in the world.",
     ["Board exams, usually in February and March.", "Results announced by the board.", "Scrutiny and compartment exams."]),
    ("bihar-board", "Bihar Board (BSEB)", "School boards", "Bihar School Examination Board", "https://secondary.biharboardonline.com/",
     r"\bBSEB\b|Bihar (School|Board)", "",
     "BSEB conducts the Matric (Class 10) and Intermediate (Class 12) exams in Bihar.",
     ["Board exams, usually in February.", "Results announced by the board.", "Scrutiny and compartment-cum-special exams."]),
    ("maharashtra-board", "Maharashtra Board (SSC and HSC)", "School boards", "Maharashtra State Board of Secondary and Higher Secondary Education", "https://mahahsscboard.in/",
     r"Maharashtra (State )?Board|\bMSBSHSE\b|mahahsscboard", "",
     "The Maharashtra State Board conducts the SSC (Class 10) and HSC (Class 12) exams.",
     ["Board exams, usually in February and March.", "Results announced by the board.", "Verification of marks and supplementary exams."]),
    ("rajasthan-board", "Rajasthan Board (RBSE)", "School boards", "Board of Secondary Education, Rajasthan", "https://rajeduboard.rajasthan.gov.in/",
     r"\bRBSE\b|Rajasthan Board|\bBSER\b", "",
     "RBSE conducts the Class 10 and Class 12 exams in Rajasthan.",
     ["Board exams, usually in March.", "Results announced by the board.", "Re-evaluation and supplementary exams."]),
    ("mp-board", "MP Board (MPBSE)", "School boards", "Madhya Pradesh Board of Secondary Education", "https://mpbse.nic.in/",
     r"\bMPBSE\b|MP Board", "",
     "MPBSE conducts the Class 10 and Class 12 exams in Madhya Pradesh.",
     ["Board exams, usually in February and March.", "Results announced by the board.", "Re-totalling and supplementary exams."]),
    ("cg-board", "Chhattisgarh Board (CGBSE)", "School boards", "Chhattisgarh Board of Secondary Education", "https://cgbse.nic.in/",
     r"\bCGBSE\b|Chhattisgarh Board", "",
     "CGBSE conducts the Class 10 and Class 12 exams in Chhattisgarh.",
     ["Board exams, usually in March.", "Results announced by the board.", "Revaluation and supplementary exams."]),
    ("tamil-nadu-board", "Tamil Nadu Board (DGE)", "School boards", "Directorate of Government Examinations, Tamil Nadu", "https://dge.tn.gov.in/",
     r"\bDGE\b|Tamil Nadu (Board|Directorate)|TN (SSLC|HSE)", "",
     "Tamil Nadu's Directorate of Government Examinations conducts the SSLC (Class 10) and HSE (+1 and +2) exams.",
     ["Board exams, usually in March and April.", "Results announced by the directorate.", "Re-totalling and supplementary exams."]),
    ("karnataka-board", "Karnataka Board (KSEAB)", "School boards", "Karnataka School Examination and Assessment Board", "https://kseab.karnataka.gov.in/",
     r"KSEAB|Karnataka (School|SSLC|PUC)", "",
     "KSEAB conducts the SSLC (Class 10) and II PUC (Class 12) exams in Karnataka.",
     ["Board exams, usually in March and April.", "Results announced by the board.", "Revaluation and supplementary exams."]),
    ("kerala-board", "Kerala Board (Pareeksha Bhavan)", "School boards", "Kerala Pareeksha Bhavan", "https://pareekshabhavan.kerala.gov.in/",
     r"Pareeksha Bhavan|Kerala (SSLC|Board)", "",
     "Kerala Pareeksha Bhavan conducts the SSLC exam and other state school examinations.",
     ["Board exams, usually in March.", "Results announced by the board.", "Revaluation and SAY (Save A Year) exams."]),
    ("ap-inter-board", "AP Board of Intermediate Education", "School boards", "Board of Intermediate Education, Andhra Pradesh", "https://bie.ap.gov.in/",
     r"BIE\s*AP|AP (Inter|Intermediate)", "",
     "BIEAP conducts the first-year and second-year Intermediate exams in Andhra Pradesh.",
     ["Exams, usually in March.", "Results announced by the board.", "Re-verification and supplementary exams."]),
    ("telangana-inter-board", "Telangana Board of Intermediate Education", "School boards", "Telangana Board of Intermediate Education", "https://tgbie.cgg.gov.in/",
     r"TGBIE|TSBIE|Telangana (Inter|Intermediate)", "",
     "TGBIE conducts the first-year and second-year Intermediate exams in Telangana.",
     ["Exams, usually in March.", "Results announced by the board.", "Re-verification and supplementary exams."]),
    # ---------- Professional ----------
    ("cs-icsi", "CS (ICSI)", "Professional courses", "Institute of Company Secretaries of India", "https://www.icsi.edu/",
     r"\bICSI\b|Company Secretar|CSEET", "",
     "ICSI conducts the Company Secretary course: CSEET (entry test), Executive and Professional programmes.",
     ["CSEET entry test.", "Executive programme exams.", "Professional programme exams, then practical training."]),
    ("cma-icmai", "CMA (ICMAI)", "Professional courses", "Institute of Cost Accountants of India", "https://icmai.in/",
     r"\bICMAI\b|\bCMA\b|Cost Accountant", "",
     "ICMAI conducts the Cost and Management Accountancy course at Foundation, Intermediate and Final levels.",
     ["Foundation exam.", "Intermediate exams (two groups).", "Final exams (two groups), then practical training."]),
    # ---------- Private-sector hiring ----------
    ("tcs-nqt", "TCS NQT (National Qualifier Test)", "Private-sector hiring tests", "TCS iON", "https://www.tcsion.com/",
     r"\bNQT\b|National Qualifier", "",
     "TCS NQT is a test by TCS iON that freshers can take to get a score used in hiring by TCS and other companies that accept it.",
     ["Online registration on TCS iON.", "Cognitive and skills tests.", "Scorecard, then each employer's own hiring process."]),
    # ---------- International ----------
    ("gre", "GRE", "International tests", "ETS", "https://www.ets.org/gre/test-takers/general-test/scores/get-scores.html",
     r"\bGRE\b", "",
     "The GRE General Test by ETS is used for admission to master's and doctoral programmes, mainly abroad.",
     ["Verbal reasoning, quantitative reasoning and analytical writing.", "Scores are sent to universities you choose and are valid for five years."]),
    ("gmat", "GMAT", "International tests", "GMAC", "https://www.mba.com/exams/gmat",
     r"\bGMAT\b", "",
     "The GMAT, by GMAC, is used for MBA and other business-school admissions worldwide.",
     ["Quantitative reasoning, verbal reasoning and data insights sections.", "Scores are valid for five years."]),
    ("toefl", "TOEFL", "International tests", "ETS", "https://www.ets.org/toefl.html",
     r"\bTOEFL\b", "",
     "TOEFL by ETS tests English for study abroad, visas and some jobs.",
     ["Reading, listening, speaking and writing.", "Scores are generally valid for two years."]),
    ("ielts", "IELTS", "International tests", "IELTS partners", "https://ielts.org/",
     r"\bIELTS\b", "",
     "IELTS tests English for study, work and migration, in Academic and General Training versions.",
     ["Listening, reading, writing and speaking.", "Band scores from 0 to 9; most institutions accept results up to two years old."]),
    ("sat", "SAT", "International tests", "College Board", "https://satsuite.collegeboard.org/sat/scores",
     r"\bSAT\b", "",
     "The SAT by College Board is used for undergraduate admissions, mainly in the United States.",
     ["Reading and writing, and mathematics.", "Total score on a 400–1600 scale."]),
    ("act", "ACT", "International tests", "ACT", "https://www.act.org/",
     r"\bACT\b", "",
     "The ACT is used for undergraduate admissions, mainly in the United States.",
     ["English, mathematics and reading, with optional science and writing.", "A composite score on a 1–36 scale."]),
    ("pte", "PTE Academic", "International tests", "Pearson", "https://www.pearsonpte.com/",
     r"\bPTE\b", "",
     "PTE Academic by Pearson is a computer-based English test accepted for study and migration in many countries.",
     ["Speaking and writing, reading, and listening.", "Scores on a 10–90 scale."]),
    ("usmle", "USMLE", "International tests", "USMLE", "https://www.usmle.org/",
     r"\bUSMLE\b", "",
     "USMLE is the licensing exam for medical practice in the United States, taken in steps.",
     ["Step 1.", "Step 2 Clinical Knowledge (CK).", "Step 3."]),
    ("nclex", "NCLEX", "International tests", "NCSBN", "https://www.nclex.com/",
     r"\bNCLEX\b", "",
     "NCLEX, by NCSBN, is the licensing exam for nurses in the United States, also used in Canada.",
     ["A computer-adaptive exam.", "Results are shared through the nursing regulatory body."]),
]

# Optional: also match notices by their source name (for bodies whose notice titles
# rarely repeat the exam name).
SOURCE_MATCH = {
    "cbse-board": r"Central Board of Secondary Education|\bCBSE\b",
    "cisce-board": r"CISCE|Council for the Indian School",
    "nios": r"\bNIOS\b|National Institute of Open Schooling",
}

HEAD_STYLE = ('<style>.hero .pills a{display:inline-block;margin:4px 6px 0 0;padding:6px 12px;border-radius:999px;'
              'background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;'
              'text-decoration:none;font-weight:600;font-size:.88rem}.hero .pills a:hover{background:rgba(255,255,255,.25)}'
              '.state-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;list-style:none;padding:0}'
              '.state-grid a{display:block;padding:9px 12px;border:1px solid #dce6f2;border-radius:10px;background:#fafcff;'
              'text-decoration:none;font-weight:600;color:#17345b}.state-grid a:hover{background:#eef5ff}'
              '.official-cta{display:inline-block;margin:6px 0 14px;padding:12px 16px;border-radius:11px;background:#174f9c;'
              'color:#fff!important;font-weight:800;text-decoration:none}</style>')
HEADER = ('<header class="top"><a class="brand" href="./"><span class="logo">GR</span><span>GoResultHub<small>'
          'Exam updates with links to official websites</small></span></a><nav><a href="./#updates">Latest updates</a>'
          '<a href="all-exams.html">All exams</a><a href="states-exam-results.html">Browse states</a>'
          '<a href="about.html">About</a><a href="https://t.me/+syZNzwGOHGc0YTBl" target="_blank" '
          'rel="noopener noreferrer">Join Telegram</a></nav></header>')
FOOTER = ('<footer><div><a class="brand footbrand" href="./"><span class="logo">GR</span><span>GoResultHub<small>'
          'Exam updates with links to official websites</small></span></a><p>An independent guide to Indian and '
          'international exam results, with links to the official websites.</p></div><div class="footlinks">'
          '<a href="all-exams.html">All exams</a><a href="states-exam-results.html">Results by state</a>'
          '<a href="guides.html">Student guides</a><a href="about.html">About</a><a href="editorial-policy.html">'
          'Editorial policy</a><a href="privacy.html">Privacy</a><a href="terms.html">Terms</a>'
          '<a href="disclaimer.html">Disclaimer</a><a href="contact.html">Contact</a></div>'
          '<p class="copyright">&copy; 2026 GoResultHub. All rights reserved.</p></footer>')

LIVE_JS = r'''<script>
(async()=>{
 const list=document.getElementById("examLive");if(!list)return;
 const match=new RegExp(list.dataset.match,"i"),exclude=list.dataset.exclude?new RegExp(list.dataset.exclude,"i"):null,src=list.dataset.source?new RegExp(list.dataset.source,"i"):null;
 try{
  const res=await fetch("data/results.json?t="+Date.now(),{cache:"no-store"});
  if(!res.ok)return;
  const data=await res.json();
  const norm=t=>(t||"").toLowerCase().replace(/[^a-z]+/g," ").trim().slice(0,60);
  const items=(Array.isArray(data)?data:[]).filter(i=>{const t=i.title||"";return !i.archive&&(match.test(t)||(src&&src.test(i.source_name||"")))&&!(exclude&&exclude.test(t));})
   .sort((a,b)=>String(b.detected_at||"").localeCompare(String(a.detected_at||"")));
  const seen=new Set(),rows=[];
  for(const i of items){
   const k=norm(i.title);if(!k||seen.has(k))continue;seen.add(k);
   let url="";try{const u=new URL(i.url||i.official_url||"");if(u.protocol==="https:")url=u.href;}catch(e){}
   const d=i.detected_at?new Date(i.detected_at).toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric"}):"";
   const row=document.createElement("article");row.className="priority-exam-row";
   const tag=document.createElement("span");tag.className="priority-exam-tag";tag.textContent=(i.category||"update").replace(/_/g," ");
   const copy=document.createElement("div");copy.className="priority-exam-copy";
   const a=document.createElement("a");a.className="priority-exam-title-link";a.href=i.id?"updates/"+encodeURIComponent(i.id)+".html":(url||"#");a.textContent=(i.title||"").slice(0,160);
   const sm=document.createElement("small");sm.textContent=(i.source_name||i.authority||"Official source")+" · "+d;
   copy.append(a,sm);row.append(tag,copy);
   if(url){const v=document.createElement("a");v.className="priority-exam-view-link";v.href=url;v.target="_blank";v.rel="noopener noreferrer";v.textContent="Official link ↗";row.append(v);}
   rows.push(row);if(rows.length>=12)break;
  }
  if(rows.length)list.replaceChildren(...rows);
 }catch(e){}
})();
</script>'''

CATEGORY_LABEL = {"result": "Result", "admit_card": "Admit card", "answer_key": "Answer key",
                  "notification": "Notification", "merit_list": "Merit list", "cutoff": "Cut-off",
                  "exam_schedule": "Exam schedule"}


def esc(v):
    return html.escape(str(v or ""), quote=True)


def page_name(slug):
    return f"exam-{slug}.html"


def short_date(stamp):
    try:
        d = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return f"{d.day} {d.strftime('%b %Y')}"
    except ValueError:
        return ""


def load_items():
    try:
        data = json.loads((SITE / "data" / "results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [i for i in data if isinstance(i, dict) and not i.get("archive")]


def matching(items, match, exclude, source=""):
    m = re.compile(match, re.I)
    x = re.compile(exclude, re.I) if exclude else None
    src = re.compile(source, re.I) if source else None
    out, seen = [], set()
    for i in sorted(items, key=lambda i: str(i.get("detected_at") or ""), reverse=True):
        title = str(i.get("title") or "")
        hit = m.search(title) or (src and src.search(str(i.get("source_name") or "")))
        if not hit or (x and x.search(title)):
            continue
        key = re.sub(r"[^a-z]+", " ", str(i.get("title") or "").lower()).strip()[:60]
        if key and key not in seen:
            seen.add(key)
            out.append(i)
    return out


def fit_title(candidates, limit=60):
    """Return the first title (plain text) that fits Google's ~60-character display, HTML-escaped."""
    for c in candidates:
        if len(c) <= limit:
            return html.escape(c, quote=False)
    return html.escape(candidates[-1], quote=False)


def seo_name(name):
    """Short exam name for the title tag: drop long bracketed notes such as
    "(Delhi Police SI and CAPF SI)" but keep short codes such as "(BSEB)"."""
    return re.sub(r"\s*\([^)]*\s[^)]*\)", "", str(name)).strip() or str(name)


def meta_trim(text, limit=158):
    """Keep meta descriptions short enough that Google shows them whole."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-") + "."


def check_steps(group, name, url):
    site = re.sub(r"^https://(www\.)?", "", url).split("/")[0]
    if group == "School boards":
        return [f"Open the official website, <strong>{esc(site)}</strong>, or the board's result page when results are announced.",
                "Choose your class and exam year.", "Enter your roll number (and roll code or date of birth, if asked).",
                "Download the online marksheet. The original marksheet comes later through your school."]
    if group == "International tests":
        return [f"Sign in to your account on the official website, <strong>{esc(site)}</strong>.",
                "Open your score report when it is released.", "Send or share scores with institutions through the official system."]
    return [f"Open the official website, <strong>{esc(site)}</strong>.",
            f"Go to the Results, Admit Card or Notices section for {esc(name)}.",
            "Open the notice for your exam and year. Log in with your registration or roll number and password or date of birth, or press Ctrl + F in the PDF to find your roll number.",
            "Save a copy of your result, admit card or scorecard. Links often close after some time."]


def render_exam(e, items, related):
    slug, name, group, body, url, match, exclude, about, stages = e
    source = SOURCE_MATCH.get(slug, "")
    found = matching(items, match, exclude, source)
    rows = []
    for i in found[:12]:
        u = str(i.get("url") or "")
        u = u if u.startswith("https://") else ""
        inner = f'updates/{esc(i["id"])}.html' if i.get("id") else (esc(u) or "#")
        off = (f'<a class="priority-exam-view-link" href="{esc(u)}" target="_blank" rel="noopener noreferrer">Official link ↗</a>' if u else "")
        rows.append(f'<article class="priority-exam-row"><span class="priority-exam-tag">{esc(CATEGORY_LABEL.get(str(i.get("category") or ""), "Update"))}</span>'
                    f'<div class="priority-exam-copy"><a class="priority-exam-title-link" href="{inner}">{esc(str(i.get("title") or "")[:160])}</a>'
                    f'<small>{esc(i.get("source_name") or i.get("authority") or "Official source")} · {esc(short_date(i.get("detected_at")))}</small></div>{off}</article>')
    if not rows:
        rows.append(f'<p class="priority-empty">No new {esc(name)} notices indexed right now. This list fills in automatically when one is published. Meanwhile, use the official website below.</p>')
    stage_html = "".join(f"<li>{esc(s)}</li>" for s in stages)
    steps = "".join(f"<li>{s}</li>" for s in check_steps(group, name, url))
    rel = "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for u, t in related)
    site = re.sub(r"^https://(www\.)?", "", url).split("/")[0]
    year = TODAY.year
    short_name = seo_name(name)
    if group == "International tests":
        n = html.unescape(short_name)
        title = fit_title([f"{n} {year}: Scores, Test Dates & Official Updates | GoResultHub",
                           f"{n} {year}: Scores, Test Dates & Official Updates",
                           f"{n} {year}: Scores & Test Dates", f"{n} {year} Scores"])
        desc = (f"{html.unescape(short_name)} {year} scores, test dates and official notices from {html.unescape(body)}, "
                "with the official website and how to get your score report.")
        hero = f"{esc(name)} {year}.<br><span>Scores, dates &amp; notices.</span>"
    else:
        n = html.unescape(short_name)
        title = fit_title([f"{n} Result {year}, Admit Card & Notification | GoResultHub",
                           f"{n} Result {year}, Admit Card & Notification",
                           f"{n} Result {year} & Admit Card", f"{n} Result {year}"])
        desc = (f"{html.unescape(short_name)} result {year}, admit card, answer key and notification links from "
                f"{html.unescape(body)}, with the official website and how to check.")
        hero = f"{esc(name)} Result {year}.<br><span>Admit cards &amp; notices.</span>"
    desc = meta_trim(desc)
    canon = f"{BASE}/{page_name(slug)}"
    faq = [
        (f"What is the official website for {html.unescape(name)}?", f"The official website is {site}. Always confirm results, admit cards and notices there."),
        (f"Who conducts {html.unescape(name)}?", f"{html.unescape(name)} is conducted by {html.unescape(body)}."),
        (f"How do I check the {html.unescape(name)} result?", "Open the official website, go to the results section for your exam and year, and log in or search with your roll or registration number."),
        ("How often is this page updated?", "The latest notices list on this page updates automatically when our monitoring system finds a new official notice."),
        ("Is GoResultHub an official website?", "No. GoResultHub is an independent guide that links to official sources. If anything differs, the official notice is correct."),
    ]
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    crumbs_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": "All exams", "item": BASE + "/all-exams.html"},
        {"@type": "ListItem", "position": 3, "name": html.unescape(name), "item": canon}]}
    faq_html = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faq)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{canon}">
<meta name="theme-color" content="#123c75">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(html.unescape(title))}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{canon}"><meta property="og:image" content="{BASE}/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">{HEAD_STYLE}
<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(crumbs_ld, ensure_ascii=False)}</script>
</head><body>{HEADER}
<section class="hero"><p class="eyebrow">{esc(group.upper())} · {esc(name.upper())}</p><h1>{hero}</h1><p class="lede">Every new {esc(name)} notice in one place, with the official link, what each stage means and how to check your result.</p><div class="pills"><a href="#latest">Latest notices</a><a href="#about">About the exam</a><a href="#check">How to check</a><a href="#faq">FAQs</a></div></section>
<main class="prose-wrap">
<section id="latest" class="priority-exam-alerts" aria-labelledby="latestTitle" style="max-width:860px;margin:0 auto 24px"><div class="priority-exam-heading"><div><p class="eyebrow">LIVE MONITOR · OFFICIAL SOURCES</p><h2 id="latestTitle">Latest {esc(name)} notices</h2><p>Picked up automatically from official websites. Tap a title for details, or open the official link to confirm.</p></div><span class="priority-live-pill"><span></span> Auto-updated</span></div><div id="examLive" class="priority-exam-list" data-match="{esc(match)}" data-exclude="{esc(exclude)}" data-source="{esc(source)}">
{"".join(rows)}
</div></section>
<article class="prose">
<nav class="crumbs"><a href="./">Home</a> / <a href="all-exams.html">All exams</a> / {esc(name)}</nav>
<h2 style="font-size:1.6rem">{esc(name)}: results, admit cards, notifications and how to check</h2>
<p class="byline">By GoResultHub Editorial Team &middot; Updated {TODAY_TXT}</p>
<a class="official-cta" href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open the official {esc(name)} website ↗</a>
<h2 id="about">About {esc(name)}</h2>
<p>{esc(about)} It is conducted by <strong>{esc(body)}</strong>, and every official notice is published on <strong>{esc(site)}</strong>.</p>
<h2>Stages of the exam</h2>
<ol>{stage_html}</ol>
<p>Exact papers, marks and dates change between years, so read the official notification for your year before you apply or prepare.</p>
<h2 id="check">How to check the {esc(name)} result or admit card</h2>
<ol>{steps}</ol>
<p>If the official site is slow on result day, wait a few minutes and try again. See: <a href="result-website-not-opening.html">result website not opening?</a></p>
<h2>Stay safe</h2>
<ul><li>Use only the official website above. Do not trust forwarded links or look-alike sites.</li>
<li>No genuine exam body asks for money to show a result or "confirm selection".</li>
<li>Never share OTPs or passwords with anyone who calls about your result.</li></ul>
<h2 id="faq">Frequently asked questions</h2>
<div class="faq">{faq_html}</div>
<h2>Related exams</h2>
<ul class="state-grid">{rel}</ul>
<p>Looking for state exams? <a href="states-exam-results.html">Browse results by state</a> &middot; <a href="all-exams.html">See all exams</a></p>
<div class="official-box"><strong>Independent website.</strong> GoResultHub is not connected with {esc(body)}. If anything here differs from an official notice, the official notice is correct. Spotted a mistake? <a href="contact.html">Tell us</a>.</div>
</article></main>
{FOOTER}
{LIVE_JS}
<script src="cookie-consent.js" defer></script><script src="monetization.js" defer></script></body></html>
'''


def render_hub():
    groups = {g: [] for g in GROUP_ORDER}
    for u, t, g in FEATURED:
        groups.setdefault(g, []).append((u, t))
    for e in EXAMS:
        groups.setdefault(e[2], []).append((page_name(e[0]), e[1]))
    sections = "".join(
        f'<h2>{esc(g)}</h2><ul class="state-grid">' + "".join(f'<li><a href="{u}">{esc(t)}</a></li>' for u, t in sorted(v, key=lambda x: x[1])) + "</ul>"
        for g, v in groups.items() if v)
    url = f"{BASE}/all-exams.html"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>All Exam Results {TODAY.year} &amp; Admit Cards | GoResultHub</title>
<meta name="description" content="Results, admit cards and notices for every major exam: central and state govt jobs, banking, railways, defence, entrance exams, school boards and more.">
<meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{url}">
<meta name="theme-color" content="#123c75">
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="stylesheet" href="styles.css">{HEAD_STYLE}
</head><body>{HEADER}
<section class="hero"><p class="eyebrow">EXAM DIRECTORY</p><h1>All exam results.<br><span>Every exam, one place.</span></h1><p class="lede">Pick your exam to see the latest results, admit cards and notices, with the official link and a simple guide.</p><div class="pills"><a href="states-exam-results.html">Results by state</a><a href="latest-results.html">Latest results</a><a href="admit-cards.html">Admit cards</a><a href="latest-jobs.html">Latest jobs</a></div></section>
<main class="prose-wrap"><article class="prose">
<nav class="crumbs"><a href="./">Home</a> / All exams</nav>
{sections}
<h2>State exams</h2><p>State PSC, police, recruitment boards and universities: <a href="states-exam-results.html">browse all 36 states and UTs</a>.</p>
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
    items = load_items()
    by_group = {}
    for e in EXAMS:
        by_group.setdefault(e[2], []).append((page_name(e[0]), e[1]))
    for u, t, g in FEATURED:
        by_group.setdefault(g, []).append((u, t))
    written = []
    for e in EXAMS:
        related = [x for x in by_group.get(e[2], []) if x[0] != page_name(e[0])][:8]
        (SITE / page_name(e[0])).write_text(render_exam(e, items, related), encoding="utf-8")
        written.append(page_name(e[0]))
    (SITE / "all-exams.html").write_text(render_hub(), encoding="utf-8")
    written.append("all-exams.html")
    add_to_sitemap(written)
    print(f"Exam pages generated: {len(written)}")


if __name__ == "__main__":
    main()
