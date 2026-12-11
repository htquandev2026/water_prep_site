"""Builds the static marketing site for passwateroperator.com.

Questions, concept cards and the formula sheet are read straight from the app
(../water_prep/assets/data), so the site always matches what ships. Only
questions from the app's FREE set are published, never paid content.

    python build.py            # writes ./public
    python -m http.server -d public 8000    # preview at http://localhost:8000

No dependencies except Pillow (icons and the share image).
"""
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT.parent / 'water_prep'
DATA = APP / 'assets' / 'data'
OUT = ROOT / 'public'

# ----------------------------------------------------------------- settings
DOMAIN = 'https://passwateroperator.com'
BRAND = 'Water Operator Prep'
CONTACT = 'htquandev2026@gmail.com'
# Set once the app is live, e.g. 'https://apps.apple.com/app/water-operator-exam-prep/id...'
APP_STORE = 'https://apps.apple.com/us/app/pass-water-operator/id6840890128'
GOOGLE_PLAY = None
PRICE_ONE = '$49.99'
PRICE_BOTH = '$79.99'
SITE_UPDATED = '2026-12-11'
# Google Search Console HTML-tag token, only if you verify with the meta tag
# instead of DNS (DNS is easier on Cloudflare).
GSC_VERIFY = None
FREE_PER_TRACK = 100       # must match freeQuestionIds(count:) in the app

TRACKS = {
    'treatment': {
        'key': 'Water Treatment I', 'short': 'Treatment I',
        'slug': 'water-treatment-operator-exam',
        'name': 'Water Treatment Operator Exam (Class I)',
    },
    'distribution': {
        'key': 'Water Distribution I', 'short': 'Distribution I',
        'slug': 'water-distribution-operator-exam',
        'name': 'Water Distribution Operator Exam (Class I)',
    },
}

# Same order, keys and weights as `Domain` in lib/data/models/question.dart.
DOMAINS = [
    dict(id='wtProcess', track='treatment', key='Treatment Process', short='Treatment process',
         weight=31, slug='treatment-process',
         intro='The biggest part of the Treatment I exam. Expect questions on coagulation, '
               'flocculation, sedimentation, filtration, disinfection and CT, corrosion control, '
               'fluoridation and the chemistry that ties them together.'),
    dict(id='wtEquipment', track='treatment', key='Equipment Operation and Maintenance',
         short='Equipment operation & maintenance', weight=26, slug='equipment-operation-maintenance',
         intro='Pumps, motors, valves, chemical feeders, chlorinators and filters: how they work, '
               'how to keep them running and what to check when they do not.'),
    dict(id='wtLab', track='treatment', key='Laboratory Analysis', short='Laboratory analysis',
         weight=16, slug='laboratory-analysis',
         intro='Sampling, turbidity, chlorine residual, pH, alkalinity, hardness, jar tests and '
               'coliform testing, plus the quality-control habits that keep results valid.'),
    dict(id='wtSource', track='treatment', key='Source Water Characteristics',
         short='Source water characteristics', weight=15, slug='source-water',
         intro='Surface water and groundwater, seasonal turnover, algae, taste and odor, iron and '
               'manganese, and how raw water quality changes the way you treat it.'),
    dict(id='wtSafety', track='treatment', key='Security, Safety, and Administrative Procedures',
         short='Safety, security & administration', weight=12, slug='safety-administration',
         intro='Chlorine safety, confined spaces, lockout/tagout, PPE, records, reporting and the '
               'federal rules every operator is expected to know.'),
    dict(id='wdComponents', track='distribution', key='Distribution System Components',
         short='Distribution system components', weight=35, slug='distribution-system-components',
         intro='The largest Distribution I content area: pipe materials, valves, hydrants, meters, '
               'storage tanks, pumps, services and cross-connection control.'),
    dict(id='wdEquipment', track='distribution',
         key='Equipment Installation, Operation, Maintenance, and Repair',
         short='Installation, operation & repair', weight=30, slug='equipment-installation-repair',
         intro='Laying and testing new main, disinfection (AWWA C651), flushing, main breaks, valve '
               'exercising, hydrant maintenance, leak detection and pump operation.'),
    dict(id='wdQuality', track='distribution',
         key='Water Quality Monitoring, Evaluation, and Laboratory Analysis',
         short='Water quality monitoring', weight=15, slug='water-quality-monitoring',
         intro='Chlorine residual in the system, coliform sampling under the RTCR, lead and copper, '
               'disinfection byproducts, nitrification and water-age problems.'),
    dict(id='wdSafety', track='distribution',
         key='Security, Safety, Administrative Procedures, and Public Interactions',
         short='Safety & public interaction', weight=20, slug='safety-public-interaction',
         intro='Trenching and shoring, traffic control, confined spaces, public notification, '
               'customer complaints, records and system security.'),
]

# Worked math examples (numbers checked; constants are the WPI formula-sheet ones).
MATH = [
    dict(id='gpm-mgd', title='Converting gpm to MGD',
         q='A well pump runs at 1,250 gpm all day. What is the flow in MGD?',
         formula='MGD = gpm × 1,440 ÷ 1,000,000',
         steps=['1,250 gpm × 1,440 min/day = 1,800,000 gal/day',
                '1,800,000 ÷ 1,000,000 = 1.8 MGD'],
         ans='1.8 MGD',
         trap='Putting gpm straight into an MGD formula is the most common unit mistake on the exam.'),
    dict(id='pounds', title='The pounds formula (chlorine feed)',
         q='A plant treats 2.5 MGD and needs a chlorine dose of 3.0 mg/L. How many pounds of chlorine per day?',
         formula='lb/day = Flow (MGD) × Dose (mg/L) × 8.34',
         steps=['2.5 × 3.0 × 8.34 = 62.55'],
         ans='62.6 lb/day',
         trap='8.34 is pounds per gallon. Do not swap it with 7.48, which is gallons per cubic foot.'),
    dict(id='hypochlorite', title='Pounds formula with % strength (HTH)',
         q='The same 62.55 lb/day of chlorine is fed as 65% calcium hypochlorite (HTH). How many pounds of HTH per day?',
         formula='lb of product = lb of pure chemical ÷ (% strength ÷ 100)',
         steps=['65% → 0.65', '62.55 ÷ 0.65 = 96.2'],
         ans='96.2 lb/day of HTH',
         trap='Divide by the strength. Multiplying gives a smaller number, which is always wrong: weaker product means you need more of it.'),
    dict(id='demand', title='Dose = demand + residual',
         q='Chlorine demand is 2.2 mg/L and you want a 0.8 mg/L residual. What dose should you feed?',
         formula='Dose = Demand + Residual',
         steps=['2.2 + 0.8 = 3.0 mg/L'],
         ans='3.0 mg/L',
         trap=None),
    dict(id='detention', title='Detention time',
         q='A basin is 60 ft long, 20 ft wide and 12 ft deep. Flow is 1.5 MGD. What is the detention time in minutes?',
         formula='Detention time = Volume (gal) ÷ Flow (gal/min)',
         steps=['Volume: 60 × 20 × 12 = 14,400 ft³',
                '14,400 ft³ × 7.48 = 107,712 gal',
                'Flow: 1,500,000 gal/day ÷ 1,440 = 1,041.7 gpm',
                '107,712 ÷ 1,041.7 = 103.4 min'],
         ans='about 103 minutes',
         trap='Volume and flow must use the same units. Skipping the ÷ 1,440 (or ÷ 24) step gives an answer in days.'),
    dict(id='round-tank', title='Round tank volume',
         q='A storage tank is 40 ft across and holds water 25 ft deep. How many gallons?',
         formula='Volume (ft³) = 0.785 × D² × H; gallons = ft³ × 7.48',
         steps=['0.785 × 40² = 0.785 × 1,600 = 1,256 ft²',
                '1,256 × 25 = 31,400 ft³',
                '31,400 × 7.48 = 234,872 gal'],
         ans='234,872 gallons',
         trap='Square the diameter, not the radius, when you use 0.785.'),
    dict(id='filtration', title='Filtration rate',
         q='A filter is 20 ft by 25 ft and receives 1,000 gpm. What is the filtration rate?',
         formula='Filtration rate = Flow (gpm) ÷ Area (ft²)',
         steps=['Area: 20 × 25 = 500 ft²', '1,000 ÷ 500 = 2.0 gpm/ft²'],
         ans='2.0 gpm/ft²',
         trap=None),
    dict(id='sor', title='Surface overflow rate',
         q='A 60-ft diameter clarifier receives 2.0 MGD. What is the surface overflow rate?',
         formula='SOR = Flow (gpd) ÷ Surface area (ft²)',
         steps=['Area: 0.785 × 60² = 2,826 ft²', '2,000,000 ÷ 2,826 = 707.7 gpd/ft²'],
         ans='about 708 gpd/ft²',
         trap='SOR uses gallons per day, not gpm.'),
    dict(id='ct', title='CT and required residual',
         q='T10 through the clearwell is 30 minutes and the free chlorine residual is 1.2 mg/L. '
           'What is the CT? If the required CT is 45, what residual do you need?',
         formula='CT = Residual (mg/L) × T10 (min)',
         steps=['1.2 × 30 = 36 mg·min/L', 'Required residual = 45 ÷ 30 = 1.5 mg/L'],
         ans='CT = 36; you need 1.5 mg/L',
         trap='Use T10 (the time 10% of the water takes to pass through), not the theoretical detention time.'),
    dict(id='main', title='Disinfecting a new main',
         q='1,000 ft of new 8-inch main is to be disinfected at 25 mg/L using 65% HTH. How many pounds of HTH?',
         formula='Gallons = 0.785 × D² × L × 7.48; lb = MG × mg/L × 8.34 ÷ strength',
         steps=['8 in ÷ 12 = 0.667 ft',
                '0.785 × 0.667² × 1,000 = 348.9 ft³',
                '348.9 × 7.48 = 2,610 gal = 0.00261 MG',
                '0.00261 × 25 × 8.34 = 0.544 lb of chlorine',
                '0.544 ÷ 0.65 = 0.84 lb of HTH'],
         ans='about 0.84 lb of HTH',
         trap='Convert inches to feet first. 8² instead of 0.667² makes the answer 144 times too big.'),
    dict(id='psi-ft', title='psi and feet of head',
         q='A gauge reads 60 psi. How many feet of head is that? And how many psi is 100 ft of water?',
         formula='ft = psi × 2.31; psi = ft × 0.433',
         steps=['60 × 2.31 = 138.6 ft', '100 × 0.433 = 43.3 psi'],
         ans='138.6 ft; 43.3 psi',
         trap=None),
    dict(id='qav', title='Flow in a pipe (Q = A × V)',
         q='Water moves at 3 ft/s through a 12-inch pipe. What is the flow in gpm?',
         formula='Q (cfs) = Area (ft²) × Velocity (ft/s); gpm = cfs × 448.8',
         steps=['12 in = 1 ft; area = 0.785 × 1² = 0.785 ft²',
                '0.785 × 3 = 2.355 cfs', '2.355 × 448.8 = 1,057 gpm'],
         ans='about 1,057 gpm',
         trap=None),
    dict(id='horsepower', title='Water and brake horsepower',
         q='A pump delivers 500 gpm against 150 ft of total dynamic head at 75% efficiency. Find WHP and BHP.',
         formula='WHP = gpm × head (ft) ÷ 3,960; BHP = WHP ÷ pump efficiency',
         steps=['500 × 150 ÷ 3,960 = 18.9 WHP', '18.9 ÷ 0.75 = 25.3 BHP'],
         ans='18.9 WHP; 25.3 BHP',
         trap='Brake horsepower is always larger than water horsepower. If yours is smaller, you multiplied by the efficiency.'),
    dict(id='removal', title='Percent removal',
         q='Raw water turbidity is 12 NTU and filtered water is 0.3 NTU. What is the percent removal?',
         formula='% removal = (In − Out) ÷ In × 100',
         steps=['12 − 0.3 = 11.7', '11.7 ÷ 12 × 100 = 97.5%'],
         ans='97.5%',
         trap=None),
]

FAQ_HOME = [
    ('Is this the official WPI or ABC exam?',
     'No. Water Operator Prep is an independent study aid. Every question is an original practice '
     'question written to the published Need-to-Know Criteria. It is not affiliated with Water '
     'Professionals International (formerly ABC) or any state certification board.'),
    ('Which exams does it cover?',
     'The two entry-level exams: Water Treatment I and Water Distribution I. Most states use the '
     'WPI standardized exams or closely follow them. California, Texas and Louisiana write their '
     'own exams; the topics overlap a lot, but get your state guide too.'),
    ('How much does it cost?',
     f'Free to start: 100 questions per exam, three math problem types, every concept card, the '
     f'formula sheet and the calculators. One exam is a one-time {PRICE_ONE}; both exams are '
     f'{PRICE_BOTH}. No subscription.'),
    ('Does it work offline?',
     'Yes. All questions, cards and math problems are inside the app. You can study at the plant, '
     'in the truck or anywhere without signal.'),
    ('What phones does it run on?',
     'iPhone and iPad. An Android version is planned.'),
    ('What does the app do with my data?',
     'Nothing leaves your device. There are no accounts, no ads and no tracking. '
     'See the privacy policy.'),
]

# ------------------------------------------------------------- data loading


def load(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


QUESTIONS = load('question_bank.json')
CARDS = load('concept_cards.json')
REFERENCE = load('reference.json')

TRACK_BY_KEY = {t['key']: k for k, t in TRACKS.items()}
DOMAIN_BY_KEY = {(TRACKS[d['track']]['key'], d['key']): d for d in DOMAINS}


def qnum(q):
    return int(q['id'].split('-')[1])


def apportion(sizes, total):
    """Largest-remainder split, same as `apportion` in study_logic.dart."""
    s = sum(sizes.values())
    exact = {k: v * total / s for k, v in sizes.items()}
    out = {k: int(x) for k, x in exact.items()}
    left = total - sum(out.values())
    order = sorted(sizes, key=lambda k: -(exact[k] - out[k]))
    for k in order[:left]:
        out[k] += 1
    return out


def free_by_domain():
    """Domain id → the app's free questions in that domain, lowest number first."""
    result = {}
    for tk, t in TRACKS.items():
        by = {}
        for q in QUESTIONS:
            if q['exam'] == t['key']:
                by.setdefault(DOMAIN_BY_KEY[(q['exam'], q['domain'])]['id'], []).append(q)
        quota = apportion({k: len(v) for k, v in by.items()}, FREE_PER_TRACK)
        for k, v in by.items():
            result[k] = sorted(v, key=qnum)[:quota[k]]
    return result


FREE = free_by_domain()
COUNT = {tk: sum(1 for q in QUESTIONS if q['exam'] == t['key']) for tk, t in TRACKS.items()}
TOTAL_Q = len(QUESTIONS)
N_CARDS = len(CARDS)
N_MATH = 28

# Hand out free questions so no question appears on two pages.
PER_DOMAIN_PAGE = 10
DOMAIN_QS = {d['id']: FREE[d['id']][:PER_DOMAIN_PAGE] for d in DOMAINS}
_rest = {d['id']: FREE[d['id']][PER_DOMAIN_PAGE:] for d in DOMAINS}


def take_mixed(track, n):
    """Round-robin n leftover free questions across the track's domains."""
    ids = [d['id'] for d in DOMAINS if d['track'] == track]
    out = []
    while len(out) < n and any(_rest[i] for i in ids):
        for i in ids:
            if _rest[i] and len(out) < n:
                out.append(_rest[i].pop(0))
    return out


EXAM_QS = {tk: take_mixed(tk, 10) for tk in TRACKS}
TEST_QS = {tk: take_mixed(tk, 10) for tk in TRACKS}

# ------------------------------------------------------------------ helpers
e = html.escape


def url(path):
    return f'{DOMAIN}/{path}'


def fmt(n):
    return f'{n:,}'


APPLE_SVG = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="M16.37 12.6c-.02-2.2 '
             '1.8-3.26 1.88-3.31-1.03-1.5-2.62-1.7-3.19-1.73-1.36-.14-2.65.8-3.34.8-.69 0-1.75-.78-2.88-.76-1.48.02'
             '-2.85.86-3.61 2.19-1.54 2.67-.39 6.62 1.11 8.79.73 1.06 1.6 2.25 2.75 2.2 1.1-.04 1.52-.71 2.85-.71 '
             '1.33 0 1.71.71 2.88.69 1.19-.02 1.94-1.08 2.66-2.15.84-1.23 1.19-2.42 1.21-2.48-.03-.01-2.32-.89-2.34'
             '-3.53zM14.18 6.13c.61-.74 1.02-1.76.91-2.78-.88.04-1.94.59-2.57 1.32-.56.65-1.06 1.69-.93 2.69.98.08 '
             '1.98-.5 2.59-1.23z"/></svg>')


def store_button(light=False):
    cls = 'btn btn-light' if light else 'btn btn-primary'
    if APP_STORE:
        return f'<a class="{cls}" href="{APP_STORE}">{APPLE_SVG}Download on the App Store</a>'
    return f'<span class="{cls}" aria-disabled="true">{APPLE_SVG}Coming soon to the App Store</span>'


NAV = [
    (TRACKS['treatment']['slug'] + '/', 'Treatment exam'),
    (TRACKS['distribution']['slug'] + '/', 'Distribution exam'),
    ('water-operator-math/', 'Operator math'),
    ('water-operator-formula-sheet/', 'Formula sheet'),
    ('water-operator-practice-test/', 'Free practice test'),
]


def header(path):
    links = ''.join(
        f'<a href="/{p}"{" aria-current=\"page\"" if p == path else ""}>{e(t)}</a>' for p, t in NAV)
    return (f'<a class="skip" href="#main">Skip to content</a>'
            f'<header class="top"><div class="wrap">'
            f'<a class="brand" href="/"><img src="/icon-192.png" alt="" width="34" height="34">{BRAND}</a>'
            f'<nav class="nav" aria-label="Main">{links}</nav></div></header>')


def footer():
    tr = ''.join(f'<li><a href="/{TRACKS["treatment"]["slug"]}/{d["slug"]}/">{e(d["short"])}</a></li>'
                 for d in DOMAINS if d['track'] == 'treatment')
    di = ''.join(f'<li><a href="/{TRACKS["distribution"]["slug"]}/{d["slug"]}/">{e(d["short"])}</a></li>'
                 for d in DOMAINS if d['track'] == 'distribution')
    return f'''<footer><div class="wrap">
<div class="foot-grid">
  <div><h4>{BRAND}</h4><ul>
    <li><a href="/">Home</a></li>
    <li><a href="/water-operator-practice-test/">Free practice test</a></li>
    <li><a href="/water-operator-math/">Operator math</a></li>
    <li><a href="/water-operator-formula-sheet/">Formula sheet</a></li>
    <li><a href="/support/">Support</a></li>
    <li><a href="/privacy/">Privacy policy</a></li>
  </ul></div>
  <div><h4><a href="/{TRACKS["treatment"]["slug"]}/">Water Treatment I</a></h4><ul>{tr}</ul></div>
  <div><h4><a href="/{TRACKS["distribution"]["slug"]}/">Water Distribution I</a></h4><ul>{di}</ul></div>
</div>
<p class="disclaimer">{BRAND} is an independent study aid. It is not affiliated with, endorsed by or
sponsored by Water Professionals International (WPI, formerly ABC), the EPA or any state certification
board. All questions are original practice questions. Exam rules, fees and passing scores are set by your
state program; confirm them with your certifying authority. © 2026 {BRAND} ·
<a href="mailto:{CONTACT}">{CONTACT}</a></p>
</div></footer>'''


def jsonld(obj):
    return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'


def breadcrumbs(crumbs):
    """crumbs: [(name, path)] from home to the current page."""
    items = [('Home', '')] + crumbs
    vis = ''.join(
        f'<li>{"<a href=\"/" + p + "\">" + e(n) + "</a>" if i < len(items) - 1 else e(n)}</li>'
        for i, (n, p) in enumerate(items))
    data = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': url(p)} for i, (n, p) in enumerate(items)]}
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{vis}</ol></nav>', jsonld(data)


PAGES = []   # (path, priority) for the sitemap


def page(path, title, desc, body, *, ld=(), quiz=False, priority='0.7', index=True):
    canon = url(path)
    verify = f'<meta name="google-site-verification" content="{GSC_VERIFY}">' if GSC_VERIFY else ''
    robots = '' if index else '<meta name="robots" content="noindex">'
    m = re.search(r'/id(\d+)', APP_STORE or '')
    banner = f'<meta name="apple-itunes-app" content="app-id={m.group(1)}">' if m else ''
    out = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
{robots}{verify}{banner}
<meta property="og:type" content="website">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{DOMAIN}/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0B5CAD">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/icon-192.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css">
{''.join(ld)}
</head>
<body>
{header(path)}
<main id="main">
{body}
</main>
{footer()}
{'<script src="/quiz.js" defer></script>' if quiz else ''}
</body>
</html>
'''
    dest = OUT / path / 'index.html' if not path.endswith('.html') else OUT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out, encoding='utf-8')
    if index:
        PAGES.append((path, priority))


def question_html(q, n, show_domain=True):
    d = DOMAIN_BY_KEY[(q['exam'], q['domain'])]
    meta = f'{TRACKS[d["track"]]["short"]} · {d["short"]}' if show_domain else ''
    meta += f'{" · " if meta else ""}{q["difficulty"].capitalize()}'
    opts = ''.join(f'<li><button type="button">{e(o)}</button></li>' for o in q['options'])
    letter = 'ABCD'[q['answer_index']]
    return (f'<div class="q" data-answer="{q["answer_index"]}">'
            f'<p class="q-meta">{e(meta)}</p>'
            f'<p class="q-text">{n}. {e(q["question"])}</p>'
            f'<ol class="opts">{opts}</ol>'
            f'<details class="why"><summary>Show answer</summary>'
            f'<p><span class="verdict"></span><strong>Answer: {letter}. {e(q["options"][q["answer_index"]])}</strong></p>'
            f'<p>{e(q["explanation"])}</p></details></div>')


def quiz_block(qs, heading, show_domain=True, h='h2'):
    items = ''.join(question_html(q, i + 1, show_domain) for i, q in enumerate(qs))
    return (f'<div class="quiz-head"><{h}>{e(heading)}</{h}><span class="score">{len(qs)} questions</span></div>'
            f'<p class="muted small">Tap an answer to check it. Each question comes with a worked explanation.</p>'
            f'{items}')


def card_html(c):
    paras, items = [], []

    def flush():
        if items:
            paras.append('<ul>' + ''.join(f'<li>{e(x)}</li>' for x in items) + '</ul>')
            items.clear()
    for line in c['body']:
        if line.startswith('- '):
            items.append(line[2:])
        else:
            flush()
            paras.append(f'<p>{e(line)}</p>')
    flush()
    plant = (f'<p class="plant"><b>Exam answer vs your plant:</b> {e(c["examVsPlant"])}</p>'
             if c.get('examVsPlant') else '')
    return (f'<article class="concept" id="{e(c["id"])}"><h3>{e(c["title"])}</h3>{"".join(paras)}'
            f'<p class="take">Key takeaway: {e(c["takeaway"])}</p>{plant}</article>')


def app_band(title='Practice the full exam on your phone',
             text=None):
    text = text or (f'{fmt(TOTAL_Q)} original questions, {N_MATH} step-by-step math problem types, '
                    f'a timed 100-question exam simulator and a daily study plan paced to your exam date. '
                    f'Free to start, works offline.')
    return (f'<section class="band"><h2>{e(title)}</h2><p>{e(text)}</p>'
            f'<div class="cta-row">{store_button(light=True)}'
            f'<a class="btn btn-outline-light" href="/water-operator-practice-test/">Try the free practice test</a>'
            f'</div></section>')


def weights_list(track, link=True):
    rows = []
    for d in DOMAINS:
        if d['track'] != track:
            continue
        name = (f'<a href="/{TRACKS[track]["slug"]}/{d["slug"]}/">{e(d["short"])}</a>' if link
                else e(d['short']))
        rows.append(f'<li><div class="row"><span>{name}</span><b>{d["weight"]}%</b></div>'
                    f'<div class="bar"><i style="width:{d["weight"] / 35 * 100:.0f}%"></i></div></li>')
    return f'<ul class="weights">{"".join(rows)}</ul>'


def faq_html(items):
    body = ''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in items)
    data = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in items]}
    return f'<div class="faq">{body}</div>', jsonld(data)


APP_LD = {
    '@context': 'https://schema.org', '@type': 'MobileApplication',
    'name': BRAND, 'operatingSystem': 'iOS', 'applicationCategory': 'EducationalApplication',
    'description': 'Exam prep for the Water Treatment I and Water Distribution I operator certification exams.',
    'url': DOMAIN + '/',
    'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
    **({'downloadUrl': APP_STORE} if APP_STORE else {}),
}
SITE_LD = {
    '@context': 'https://schema.org', '@type': 'WebSite', 'name': BRAND, 'url': DOMAIN + '/',
}
ORG_LD = {
    '@context': 'https://schema.org', '@type': 'Organization', 'name': BRAND, 'url': DOMAIN + '/',
    'logo': DOMAIN + '/icon-512.png', 'email': CONTACT,
}

# -------------------------------------------------------------------- pages


def build_home():
    sample = DOMAIN_QS['wtProcess'][0]
    ok = sample['answer_index']
    phone_opts = ''.join(f'<div class="op{" ok" if i == ok else ""}">{e(o)}</div>'
                         for i, o in enumerate(sample['options']))
    exam_cards = ''
    for tk, t in TRACKS.items():
        exam_cards += (f'<div class="card"><h3><a href="/{t["slug"]}/">{e(t["key"])}</a></h3>'
                       f'<p class="muted">{fmt(COUNT[tk])} practice questions across '
                       f'{sum(1 for d in DOMAINS if d["track"] == tk)} content areas, weighted like the real exam.</p>'
                       f'{weights_list(tk)}'
                       f'<p><a class="more" href="/{t["slug"]}/">{e(t["short"])} exam guide and sample questions →</a></p></div>')
    feats = [
        ('📝', f'{fmt(TOTAL_Q)} practice questions', 'Original questions for both exams, every one with a worked explanation. Missed questions come back on a spaced-review schedule.'),
        ('⏱️', 'Real exam simulator', '100 questions split by the official content weights, a 3-hour timer, the formula sheet at hand and a domain-by-domain report.'),
        ('🧮', 'Step-by-step operator math', f'{N_MATH} problem types with new numbers every time. It catches the classic traps: 7.48 vs 8.34, a missing ÷ 1,440, inches left as feet.'),
        ('🗓️', 'A plan for today', 'Review what you missed, read one card in your weakest area and hit a question goal paced to your exam date.'),
        ('📖', f'{N_CARDS} concept cards', 'Short lessons for every content area, with an "exam answer vs your plant" note where the textbook and real life differ.'),
        ('📈', 'Know when you are ready', 'Mastery per content area, a pass-readiness score from your simulator results and a study calendar.'),
    ]
    feat_html = ''.join(f'<div class="card"><span class="ico" aria-hidden="true">{i}</span><h3>{e(t)}</h3><p>{e(x)}</p></div>'
                        for i, t, x in feats)
    faq, faq_ld = faq_html(FAQ_HOME)
    body = f'''
<section class="hero"><div class="wrap">
  <div>
    <h1>Pass your water operator exam.</h1>
    <p class="lead">Study for the Water Treatment I and Water Distribution I certification exams with
    {fmt(TOTAL_Q)} original practice questions, step-by-step operator math and a timed exam simulator.</p>
    <div class="cta-row">{store_button(light=True)}
      <a class="btn btn-outline-light" href="/water-operator-practice-test/">Free practice test</a></div>
    <p class="small">Free to start · One-time purchase, no subscription · Works offline</p>
  </div>
  <div class="phone" aria-hidden="true"><div class="screen">
    <span class="tag">Treatment process</span>
    <div class="qq">{e(sample["question"])}</div>
    {phone_opts}
    <div class="ex"><b>Correct.</b> {e(sample["explanation"][:120])}…</div>
  </div></div>
</div></section>

<div class="wrap">
  <div class="stats">
    <div class="stat"><b>{fmt(TOTAL_Q)}</b><span>practice questions</span></div>
    <div class="stat"><b>{N_MATH}</b><span>math problem types</span></div>
    <div class="stat"><b>{N_CARDS}</b><span>concept cards</span></div>
    <div class="stat"><b>100</b><span>question simulator</span></div>
  </div>

  <h2>Pick your exam</h2>
  <div class="grid-2">{exam_cards}</div>

  <h2>Everything you need to pass</h2>
  <div class="grid">{feat_html}</div>

  <h2>Math is where most people lose points</h2>
  <div class="grid-2">
    <div class="card"><p>Operator math is a big share of both exams, and most misses are unit mistakes, not hard
    algebra. The app walks you through each problem one step at a time and tells you exactly which trap you fell into.</p>
    <p><a class="more" href="/water-operator-math/">See {len(MATH)} worked examples →</a></p></div>
    <div class="card"><h3>The formula sheet, explained</h3><p>Constants, the pounds formula, detention time, CT,
    filtration, pumps and hydraulics, all on one page with notes on what each number is for.</p>
    <p><a class="more" href="/water-operator-formula-sheet/">Open the formula sheet →</a></p></div>
  </div>

  <h2>Simple pricing</h2>
  <div class="grid">
    <div class="card price"><h3>Free</h3><span class="amt">$0</span>
      <ul><li>100 questions per exam</li><li>3 math problem types</li><li>All {N_CARDS} concept cards</li>
      <li>Formula sheet and calculators</li></ul></div>
    <div class="card price"><h3>One exam</h3><span class="amt">{PRICE_ONE}</span>
      <ul><li>Every question for Treatment I <em>or</em> Distribution I</li><li>The full math trainer</li>
      <li>Unlimited exam simulators</li><li>Readiness score</li></ul></div>
    <div class="card price best"><h3>Both exams</h3><span class="amt">{PRICE_BOTH}</span>
      <ul><li>Everything, for both exams</li><li>Best value if you are going for both</li>
      <li>One-time purchase, yours to keep</li></ul></div>
  </div>

  <h2>Questions</h2>
  {faq}
  {app_band()}
</div>'''
    page('', 'Water Operator Exam Prep: Free Practice Tests & Math',
         f'Pass the Water Treatment I and Water Distribution I operator exams. {fmt(TOTAL_Q)} original practice '
         f'questions, step-by-step operator math, a timed exam simulator. Free to start.',
         body, ld=[jsonld(SITE_LD), jsonld(ORG_LD), jsonld(APP_LD), faq_ld], priority='1.0')


EXAM_COPY = {
    'treatment': dict(
        title='Water Treatment Operator Exam Practice Test (Class I)',
        desc='Free Water Treatment I practice questions with explanations, the exam content areas and '
             'their weights, and how to prepare for the water treatment operator certification exam.',
        lead='Everything on the entry-level water treatment certification exam: what it covers, how it is '
             'weighted, and free practice questions with explanations.',
        who='Operators-in-training and new operators at surface-water and groundwater treatment plants who '
            'are taking their first treatment certification exam (often called Class I, Grade 1 or Level 1).',
        tips=['Spend the most time on treatment process: it is close to a third of the exam.',
              'Learn the conventional treatment train in order and what each step is for.',
              'Practice the pounds formula, detention time, CT and filtration rate until they are automatic.',
              'Know the key numbers in federal rules: turbidity limits, CT log removal, disinfectant residuals.',
              'Answer with the textbook method, even if your plant does it differently.']),
    'distribution': dict(
        title='Water Distribution Operator Exam Practice Test (Class I)',
        desc='Free Water Distribution I practice questions with explanations, the exam content areas and '
             'their weights, and how to prepare for the water distribution operator certification exam.',
        lead='Everything on the entry-level water distribution certification exam: what it covers, how it is '
             'weighted, and free practice questions with explanations.',
        who='Crew members, utility workers and new operators who maintain mains, valves, hydrants, meters and '
            'storage and are taking their first distribution certification exam (Class I, Grade 1 or Level 1).',
        tips=['System components and installation/repair together are about two thirds of the exam.',
              'Know pipe materials, valve types, hydrant parts and backflow devices by name and purpose.',
              'Practice pipe volume, disinfecting a new main, psi ↔ feet of head and Q = A × V.',
              'Know coliform sampling (RTCR), lead and copper basics and public notification tiers.',
              'Review trench safety: when shoring is required and where spoil must be placed.']),
}


def build_exam(tk):
    t, c = TRACKS[tk], EXAM_COPY[tk]
    crumbs, crumb_ld = breadcrumbs([(t['key'], t['slug'] + '/')])
    domains = ''.join(
        f'<a class="card" href="/{t["slug"]}/{d["slug"]}/"><h3>{e(d["short"])} · {d["weight"]}%</h3>'
        f'<p class="muted">{e(d["intro"])}</p><span class="more">Practice questions & key concepts →</span></a>'
        for d in DOMAINS if d['track'] == tk)
    tips = ''.join(f'<li>{e(x)}</li>' for x in c['tips'])
    other = 'distribution' if tk == 'treatment' else 'treatment'
    body = f'''
<section class="hero page-hero"><div class="wrap">
  {crumbs}
  <h1>{e(c["title"])}</h1>
  <p class="lead">{e(c["lead"])}</p>
  <div class="cta-row">{store_button(light=True)}<a class="btn btn-outline-light" href="#sample">Start the sample questions</a></div>
</div></section>
<div class="wrap">
  <div class="grid-2" style="margin-top:32px">
    <div class="card"><h2 style="margin-top:0">What the exam covers</h2>
      <p class="muted">Share of exam questions by content area (Need-to-Know Criteria).</p>{weights_list(tk)}</div>
    <div class="card"><h2 style="margin-top:0">Exam format</h2>
      <ul>
        <li>Multiple choice, four options per question.</li>
        <li>The standardized Class I exam has 100 scored questions, plus a few unscored pretest items.</li>
        <li>Plan for about 3 hours. A formula sheet is provided and a basic calculator is allowed.</li>
        <li>Most programs require 70% to pass.</li>
      </ul>
      <p class="small muted">Your state program sets the final rules, fees, eligibility and passing score.
      Always confirm with your certifying authority.</p></div>
  </div>

  <div class="prose">
    <h2>Who takes it</h2><p>{e(c["who"])}</p>
    <h2>How to prepare</h2><ol>{tips}</ol>
  </div>

  <h2>Content areas</h2>
  <div class="grid">{domains}</div>

  <section id="sample" class="narrow">
  {quiz_block(EXAM_QS[tk], f"Free {t['short']} sample questions")}
  </section>
  <p>More questions for every content area are on the topic pages above, and there is a
  <a href="/water-operator-practice-test/">mixed practice test</a> covering both exams. Also preparing for
  {TRACKS[other]["key"]}? See the <a href="/{TRACKS[other]["slug"]}/">{TRACKS[other]["short"]} exam guide</a>.</p>
  {app_band(f"All {fmt(COUNT[tk])} {t['short']} questions in the app")}
</div>'''
    page(t['slug'] + '/', c['title'], c['desc'], body,
         ld=[crumb_ld], quiz=True, priority='0.9')


def build_domain(d):
    t = TRACKS[d['track']]
    path = f'{t["slug"]}/{d["slug"]}/'
    crumbs, crumb_ld = breadcrumbs([(t['key'], t['slug'] + '/'), (d['short'], path)])
    cards = [c for c in CARDS if c['domain'] == d['id']]
    n_bank = sum(1 for q in QUESTIONS if q['exam'] == t['key'] and q['domain'] == d['key'])
    toc = ''.join(f'<li><a href="#{e(c["id"])}">{e(c["title"])}</a></li>' for c in cards)
    siblings = ''.join(
        f'<li><a href="/{t["slug"]}/{x["slug"]}/">{e(x["short"])}</a> ({x["weight"]}%)</li>'
        for x in DOMAINS if x['track'] == d['track'] and x['id'] != d['id'])
    title = f'{d["short"].title().replace("&", "and")} Questions: {t["short"]} Exam'
    body = f'''
<section class="hero page-hero"><div class="wrap">
  {crumbs}
  <h1>{e(d["short"])} practice questions</h1>
  <p class="lead">{e(d["intro"])} This area is about <strong>{d["weight"]}%</strong> of the {e(t["key"])} exam.</p>
</div></section>
<div class="wrap">
  <section class="narrow">
  {quiz_block(DOMAIN_QS[d["id"]], f"{len(DOMAIN_QS[d['id']])} free {d['short'].lower()} questions", show_domain=False)}
  <p class="callout"><strong>Want more?</strong> The app has {fmt(n_bank)} {e(d["short"].lower())} questions for
  {e(t["short"])}, with missed questions brought back for review until you get them right.</p>
  </section>

  <section class="narrow">
  <h2>Key concepts</h2>
  <p class="muted">The same short lessons as the app's concept cards for this content area.</p>
  <ul class="toc">{toc}</ul>
  {''.join(card_html(c) for c in cards)}
  </section>

  <div class="prose">
  <h2>Other {e(t["short"])} content areas</h2><ul>{siblings}</ul>
  <p>Back to the <a href="/{t["slug"]}/">{e(t["key"])} exam guide</a> ·
  <a href="/water-operator-formula-sheet/">Formula sheet</a> ·
  <a href="/water-operator-math/">Operator math examples</a></p>
  </div>
  {app_band()}
</div>'''
    page(path, title,
         f'Free {t["short"]} practice questions on {d["short"].lower()} with explanations, plus key concepts. '
         f'About {d["weight"]}% of the {t["key"]} operator exam.',
         body, ld=[crumb_ld], quiz=True, priority='0.8')


def build_math():
    path = 'water-operator-math/'
    crumbs, crumb_ld = breadcrumbs([('Operator math', path)])
    toc = ''.join(f'<li><a href="#{m["id"]}">{e(m["title"])}</a></li>' for m in MATH)
    ex = ''
    for m in MATH:
        steps = ''.join(f'<li>{e(s)}</li>' for s in m['steps'])
        trap = f'<p class="callout warn"><strong>Trap:</strong> {e(m["trap"])}</p>' if m['trap'] else ''
        ex += (f'<article class="example" id="{m["id"]}"><h3>{e(m["title"])}</h3><p>{e(m["q"])}</p>'
               f'<code class="formula">{e(m["formula"])}</code><ol>{steps}</ol>'
               f'<p>Answer: <span class="ans">{e(m["ans"])}</span></p>{trap}</article>')
    body = f'''
<section class="hero page-hero"><div class="wrap">
  {crumbs}
  <h1>Water operator math: worked examples</h1>
  <p class="lead">{len(MATH)} exam-style calculations for the water treatment and distribution exams, solved one
  step at a time, with the trap that catches most people.</p>
</div></section>
<div class="wrap narrow">
  <div class="callout teal"><p><strong>Three numbers to know cold:</strong> 1 ft³ = 7.48 gal ·
  1 gal = 8.34 lb · 1 day = 1,440 min. Most wrong answers on the exam come from mixing these up.
  The full list is on the <a href="/water-operator-formula-sheet/">formula sheet</a>.</p></div>
  <ul class="toc">{toc}</ul>
  {ex}
  <h2>How to practice</h2>
  <div class="prose"><ol>
    <li>Write the formula down before you put numbers in it.</li>
    <li>Convert every unit first: inches to feet, gpm to MGD, % to a decimal.</li>
    <li>Check if the answer makes sense: more flow means more chemical, weaker product means more pounds.</li>
    <li>Do a few problems every day rather than many the night before.</li>
  </ol>
  <p>The app has {N_MATH} math problem types with new numbers every time, step-by-step checking and a daily
  math drill. Three types are free.</p></div>
  {app_band("Practice operator math step by step")}
</div>'''
    page(path, f'Water Operator Math: {len(MATH)} Worked Examples',
         'Worked water operator math problems: gpm to MGD, the pounds formula, hypochlorite, detention time, '
         'CT, filtration rate, pipe volume, head and horsepower. Step by step, with common traps.',
         body, ld=[crumb_ld], priority='0.9')


def build_sheet():
    path = 'water-operator-formula-sheet/'
    crumbs, crumb_ld = breadcrumbs([('Formula sheet', path)])
    toc = ''.join(f'<li><a href="#{e(s["id"])}">{e(s["title"])}</a></li>' for s in REFERENCE)
    secs = ''
    for s in REFERENCE:
        rows = ''.join(f'<tr><td>{e(a)}</td><td>{e(b)}</td></tr>' for a, b in s['rows'])
        note = f'<p class="callout">{e(s["note"])}</p>' if s.get('note') else ''
        secs += (f'<h2 id="{e(s["id"])}">{e(s["title"])}</h2>'
                 f'<div class="table-scroll"><table><tbody>{rows}</tbody></table></div>{note}')
    body = f'''
<section class="hero page-hero"><div class="wrap">
  {crumbs}
  <h1>Water operator formula sheet</h1>
  <p class="lead">The constants and formulas behind the water treatment and distribution exams, with a note on
  what each one is for. Same sheet as the one in the app.</p>
</div></section>
<div class="wrap narrow sheet">
  <ul class="toc" style="margin-top:28px">{toc}</ul>
  {secs}
  <p class="small muted">Values reflect federal rules as of {SITE_UPDATED[:4]}. States can be stricter; follow your
  state's rules at work. The exam provides its own formula sheet, so learn how to use it, not just what is on it.</p>
  <p>See these formulas in action in the <a href="/water-operator-math/">worked math examples</a>.</p>
  {app_band("Searchable formula sheet and calculators, free in the app")}
</div>'''
    page(path, 'Water Operator Formula Sheet, Explained',
         'Water operator formula sheet for the treatment and distribution exams: 7.48, 8.34, the pounds formula, '
         'detention time, CT, filtration and backwash rates, pumps, head and regulatory numbers.',
         body, ld=[crumb_ld], priority='0.9')


def build_test():
    path = 'water-operator-practice-test/'
    crumbs, crumb_ld = breadcrumbs([('Free practice test', path)])
    qs = []
    for a, b in zip(TEST_QS['treatment'], TEST_QS['distribution']):
        qs += [a, b]
    body = f'''
<section class="hero page-hero"><div class="wrap">
  {crumbs}
  <h1>Free water operator practice test</h1>
  <p class="lead">{len(qs)} questions from both entry-level exams, Water Treatment I and Water Distribution I.
  Tap an answer to see if you are right and why.</p>
</div></section>
<div class="wrap">
  <section class="narrow">
  {quiz_block(qs, "Practice test")}
  </section>
  <div class="prose">
  <h2>Keep practicing by topic</h2>
  <div class="grid-2">
    <div class="card"><h3><a href="/{TRACKS["treatment"]["slug"]}/">{TRACKS["treatment"]["key"]}</a></h3>
      {weights_list("treatment")}</div>
    <div class="card"><h3><a href="/{TRACKS["distribution"]["slug"]}/">{TRACKS["distribution"]["key"]}</a></h3>
      {weights_list("distribution")}</div>
  </div></div>
  {app_band("Take a full 100-question timed exam", "The app's exam simulator builds a 100-question exam split by the official content weights, with a 3-hour timer, the formula sheet and a domain-by-domain report.")}
</div>'''
    page(path, 'Free Water Operator Practice Test with Answers',
         f'Take a free {len(qs)}-question water operator practice test with answers and explanations, covering '
         f'the Water Treatment I and Water Distribution I certification exams.',
         body, ld=[crumb_ld], quiz=True, priority='0.9')


def build_privacy():
    body = f'''
<section class="hero page-hero"><div class="wrap"><h1>Privacy policy</h1>
<p class="lead">{BRAND} · Effective 30 November 2026</p></div></section>
<div class="wrap prose">
<h2>The short version</h2>
<p>{BRAND} does not collect, store or share any personal information. There are no accounts, no ads, no
third-party analytics and no tracking. Everything you do in the app stays on your device.</p>
<h2>What stays on your device</h2>
<ul><li>Your answers, missed questions, bookmarks, exam simulator results and study streak.</li>
<li>Your settings: exam track, exam date, state and experience level.</li>
<li>A usage log (for example, which math step you got wrong) that the app uses to plan your study. It is stored
locally and never sent anywhere.</li></ul>
<p>Deleting the app, or using Settings → Reset progress, deletes this data. We cannot see it or recover it.</p>
<h2>Purchases</h2>
<p>Purchases are handled by Apple (App Store) or Google (Google Play). We never receive your name, email or
payment details. The store only tells the app that a purchase was completed.</p>
<h2>This website</h2>
<p>This website does not use cookies, analytics or advertising trackers. Our hosting provider may keep standard
server logs (such as IP address and browser type) for security, for a limited time.</p>
<h2>Children</h2>
<p>The app is made for adults preparing for a professional exam and is not directed at children.</p>
<h2>Changes</h2>
<p>If this policy changes, we will update this page and the date above.</p>
<h2>Contact</h2>
<p>Questions about privacy: <a href="mailto:{CONTACT}">{CONTACT}</a></p>
</div>'''
    page('privacy/', f'Privacy Policy | {BRAND}', f'Privacy policy for {BRAND}. No accounts, no ads, no tracking.',
         body, priority='0.3')


def build_support():
    faq, faq_ld = faq_html([
        ('How do I restore my purchase on a new phone?',
         'Install the app with the same Apple ID, open Settings and tap Restore purchases. Your unlock comes back '
         'for free. Study progress is stored only on the old device and does not transfer.'),
        ('I bought one exam. Can I upgrade to both?',
         'Yes. Buy the other exam from the paywall inside the app. Each exam is a one-time purchase.'),
        ('How do I switch between Treatment and Distribution?',
         'Tap the exam name at the top of Home, or change it in Settings. Progress is kept separately for each exam.'),
        ('How do I start over?',
         'Settings → Reset progress. This clears answers, history and streaks on this device. Purchases are not affected.'),
        ('How do I get a refund?',
         'Purchases are processed by Apple, so refunds are requested at reportaproblem.apple.com.'),
        ('I think a question or answer is wrong.',
         f'Please email {CONTACT} with the question ID (for example WT1-123) shown in the app. We review every report.'),
    ])
    body = f'''
<section class="hero page-hero"><div class="wrap"><h1>Support</h1>
<p class="lead">Questions about the app, a purchase or a practice question? We are happy to help.</p></div></section>
<div class="wrap narrow">
<div class="card" style="margin-top:28px"><h2 style="margin-top:0">Contact us</h2>
<p>Email <a href="mailto:{CONTACT}">{CONTACT}</a>. We usually reply within two business days.
If it is about a question, include the question ID shown in the app.</p></div>
<h2>Common questions</h2>
{faq}
</div>'''
    page('support/', f'Support | {BRAND}', f'Help with {BRAND}: restoring purchases, switching exams, '
         'resetting progress and reporting a question.', body, ld=[faq_ld], priority='0.3')


def build_404():
    body = f'''
<section class="hero page-hero"><div class="wrap"><h1>Page not found</h1>
<p class="lead">That page does not exist. Try one of these instead.</p></div></section>
<div class="wrap prose"><ul>
<li><a href="/">Home</a></li>
<li><a href="/water-operator-practice-test/">Free practice test</a></li>
<li><a href="/{TRACKS["treatment"]["slug"]}/">Water Treatment I exam</a></li>
<li><a href="/{TRACKS["distribution"]["slug"]}/">Water Distribution I exam</a></li>
<li><a href="/water-operator-formula-sheet/">Formula sheet</a></li></ul></div>'''
    page('404.html', f'Page not found | {BRAND}', 'Page not found.', body, index=False)


# ------------------------------------------------------------ static files


def build_assets():
    from PIL import Image, ImageDraw, ImageFont
    for f in (ROOT / 'static').iterdir():
        shutil.copy(f, OUT / f.name)
    icon = Image.open(APP / 'tools' / 'icon_1024.png').convert('RGBA')
    for size, name in [(512, 'icon-512.png'), (192, 'icon-192.png'), (180, 'apple-touch-icon.png')]:
        icon.resize((size, size), Image.LANCZOS).save(OUT / name, optimize=True)
    icon.resize((48, 48), Image.LANCZOS).save(OUT / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])

    # 1200×630 share image
    W, H = 1200, 630
    img = Image.new('RGB', (W, H))
    px = ImageDraw.Draw(img)
    a, b = (11, 92, 173), (15, 118, 110)
    for x in range(W):
        t = x / W
        px.line([(x, 0), (x, H)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))

    def font(name, size):
        for p in (f'C:/Windows/Fonts/{name}', f'/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
        return ImageFont.load_default()
    ic = icon.resize((150, 150), Image.LANCZOS)
    mask = Image.new('L', ic.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 150, 150], 34, fill=255)
    img.paste(ic, (80, 80), mask)
    px.text((80, 270), 'Pass your water', font=font('segoeuib.ttf', 76), fill='white')
    px.text((80, 355), 'operator exam.', font=font('segoeuib.ttf', 76), fill='white')
    px.text((80, 470), f'Treatment I & Distribution I · {fmt(TOTAL_Q)} practice questions · Operator math',
            font=font('segoeui.ttf', 32), fill=(225, 238, 250))
    px.text((80, 540), 'passwateroperator.com', font=font('segoeuib.ttf', 32), fill='white')
    img.save(OUT / 'og.png', optimize=True)


def build_meta():
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n', encoding='utf-8')
    urls = ''.join(f'  <url><loc>{url(p)}</loc><lastmod>{SITE_UPDATED}</lastmod><priority>{pr}</priority></url>\n'
                   for p, pr in PAGES)
    (OUT / 'sitemap.xml').write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding='utf-8')
    lines = [f'# {BRAND}', '',
             f'> Exam prep app for the Water Treatment I and Water Distribution I operator certification exams '
             f'(US). {fmt(TOTAL_Q)} original practice questions, {N_MATH} step-by-step operator math types, '
             f'{N_CARDS} concept cards and a 100-question timed exam simulator. iPhone and iPad. Free to start; '
             f'{PRICE_ONE} per exam or {PRICE_BOTH} for both, one-time. Independent; not affiliated with WPI/ABC.',
             '', '## Pages', '']
    lines += [f'- [{t}]({url(p)})' for p, t in NAV]
    lines += [f'- [{d["short"]} ({TRACKS[d["track"]]["short"]})]({url(TRACKS[d["track"]]["slug"] + "/" + d["slug"] + "/")})'
              for d in DOMAINS]
    lines += [f'- [Support]({url("support/")})', f'- [Privacy policy]({url("privacy/")})', '']
    (OUT / 'llms.txt').write_text('\n'.join(lines), encoding='utf-8')
    # Cloudflare Pages: long cache for images, short for HTML.
    (OUT / '_headers').write_text(
        '/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n'
        '/*.png\n  Cache-Control: public, max-age=604800\n', encoding='utf-8')
    # GitHub Pages: custom domain + skip Jekyll.
    (OUT / 'CNAME').write_text('passwateroperator.com\n', encoding='utf-8')
    (OUT / '.nojekyll').write_text('', encoding='utf-8')


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    build_home()
    for tk in TRACKS:
        build_exam(tk)
    for d in DOMAINS:
        build_domain(d)
    build_test()
    build_math()
    build_sheet()
    build_support()
    build_privacy()
    build_404()
    build_assets()
    build_meta()
    used = sum(len(v) for v in DOMAIN_QS.values()) + sum(len(v) for v in EXAM_QS.values()) + \
        sum(len(v) for v in TEST_QS.values())
    print(f'Built {len(PAGES)} indexable pages into {OUT} ({used} free questions published).')


if __name__ == '__main__':
    main()
