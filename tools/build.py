#!/usr/bin/env python3
"""Build the Neonatal Landmark Trials site from data/trials.json.

Usage (from the repository folder):
    python3 tools/build.py

Edit data/trials.json to add or change trials, reviews or topics, then run this script.
It rewrites every HTML page, the search data, the offline cache list and the sitemap.
Standard library only; works with Python 3.8+.
"""
import html
import json
import hashlib
import os
import re
from datetime import date
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = json.load(open(os.path.join(ROOT, "data", "trials.json"), encoding="utf-8"))
SITE = DATA["site"]
SECTIONS = DATA["sections"]
TRIALS = DATA["trials"]
REVIEWS = DATA["reviews"]
SEC = {s["id"]: s for s in SECTIONS}
TRIAL = {t["id"]: t for t in TRIALS}
BASE = SITE["baseUrl"].rstrip("/") + "/"
BASE_PATH = urlparse(BASE).path or "/"

e = lambda s: html.escape(str(s if s is not None else ""), quote=True)


def cyrb53(text, seed=0):
    """53-bit string hash; identical to the cyrb53 function in the page's gate script."""
    M = 0xFFFFFFFF
    imul = lambda a, b: ((a & M) * (b & M)) & M
    h1, h2 = (0xDEADBEEF ^ seed) & M, (0x41C6CE57 ^ seed) & M
    for ch in text:
        c = ord(ch)
        h1 = imul(h1 ^ c, 2654435761)
        h2 = imul(h2 ^ c, 1597334677)
    h1 = imul(h1 ^ (h1 >> 16), 2246822507)
    h1 ^= imul(h2 ^ (h2 >> 13), 3266489909)
    h2 = imul(h2 ^ (h2 >> 16), 2246822507)
    h2 ^= imul(h1 ^ (h1 >> 13), 3266489909)
    return 4294967296 * (2097151 & h2) + (h1 & M)


GATE_SALT = "landmark-trials:"
GATE = SITE.get("accessHash")          # set with: python3 tools/build.py --set-code 1234
GATE_LEN = int(SITE.get("accessLength") or 0)
GATE_TEXT = SITE.get("accessKind") == "text"   # letters in the code: show the full keyboard
# Codes are compared in capitals, so "abcd" and "ABCD" both work.

# The gate keeps casual visitors out. It is not strong security: the site's files are public
# on GitHub, and a short code can be guessed by anyone who reads the page source.
GATE_HEAD = """<meta name="robots" content="noindex, nofollow">
<script>
(function () {
  var H = "%(hash)s", K = "lt-access";
  var ok = false;
  try { ok = localStorage.getItem(K) === H; } catch (e) {}
  if (!ok) ok = document.cookie.split("; ").indexOf(K + "=" + H) > -1;
  if (ok) document.documentElement.classList.add("unlocked");
})();
</script>
"""

GATE_BODY = """<div class="gate" role="dialog" aria-modal="true" aria-labelledby="gate-title">
<div class="gate-box">
<img src="%(root)sassets/img/icon.svg" alt="" width="56" height="56">
<h1 id="gate-title">Neonatal landmark trials</h1>
<p>Enter the unit access code to continue.</p>
<form id="gate-form" novalidate>
<label for="gate-code" class="sr">Access code</label>
<input id="gate-code" name="code" type="text" %(inputattrs)s maxlength="12" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="Code" enterkeyhint="go">
<button class="btn primary" type="submit">Open</button>
</form>
<p id="gate-msg" class="gate-msg" role="alert"></p>
<noscript><p class="gate-msg">This site needs JavaScript turned on.</p></noscript>
</div>
</div>
<script>
(function () {
  var H = "%(hash)s", K = "lt-access", LEN = %(len)d, PATH = "%(path)s";
  if (document.documentElement.classList.contains("unlocked")) return;
  var form = document.getElementById("gate-form"), input = document.getElementById("gate-code"), msg = document.getElementById("gate-msg");
  function cyrb53(str, seed) {
    seed = seed || 0;
    var h1 = 0xdeadbeef ^ seed, h2 = 0x41c6ce57 ^ seed;
    for (var i = 0, ch; i < str.length; i++) {
      ch = str.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761);
      h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507);
    h1 ^= Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507);
    h2 ^= Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return 4294967296 * (2097151 & h2) + (h1 >>> 0);
  }
  function tryCode() {
    var code = input.value.replace(/\\s+/g, "").toUpperCase();
    if (!code) return;
    if (String(cyrb53("%(salt)s" + code)) === H) {
      try { localStorage.setItem(K, H); } catch (e) {}
      document.cookie = K + "=" + H + "; max-age=31536000; path=" + PATH + "; SameSite=Lax" + (location.protocol === "https:" ? "; Secure" : "");
      document.documentElement.classList.add("unlocked");
      input.blur();
      window.dispatchEvent(new Event("resize"));
      var m = document.getElementById("main"); if (m) { m.setAttribute("tabindex", "-1"); m.focus({ preventScroll: true }); }
    } else {
      msg.textContent = "That code isn't right. Ask the neonatal team for the current code.";
      input.value = ""; input.classList.remove("shake"); void input.offsetWidth; input.classList.add("shake");
    }
  }
  form.addEventListener("submit", function (ev) { ev.preventDefault(); tryCode(); });
  input.addEventListener("input", function () { msg.textContent = ""; if (LEN && input.value.replace(/\\s+/g, "").length === LEN) tryCode(); });
  setTimeout(function () { try { input.focus(); } catch (e) {} }, 60);
})();
</script>
"""


def gate_head():
    return GATE_HEAD % {"hash": GATE} if GATE else ""


def gate_body(root):
    if not GATE:
        return ""
    inputattrs = ('inputmode="text" autocapitalize="characters"' if GATE_TEXT
                  else 'inputmode="numeric" pattern="[0-9]*" autocapitalize="off"')
    return GATE_BODY % {"hash": GATE, "root": root, "len": GATE_LEN, "path": BASE_PATH,
                        "salt": GATE_SALT, "inputattrs": inputattrs}


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def asset_version():
    h = hashlib.sha1()
    for rel in ("assets/css/style.css", "assets/js/app.js", "data/trials.json"):
        with open(os.path.join(ROOT, rel), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:10]


VER = asset_version()
FONTS = ("https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600"
         "&family=DM+Mono&family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600&display=swap")


def head(title, desc, root, path_for_canonical):
    full = title if title == SITE["title"] else f"{title} · {SITE['title']}"
    return f"""<!doctype html>
<html lang="en-IE" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(full)}</title>
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="#0f1117">
<meta name="format-detection" content="telephone=no">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
{gate_head()}<link rel="canonical" href="{e(BASE + path_for_canonical)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(full)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(BASE + path_for_canonical)}">
<meta property="og:image" content="{e(BASE)}assets/img/og-image.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/img/icon.svg" type="image/svg+xml">
<link rel="icon" href="{root}assets/img/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{root}assets/img/apple-touch-icon.png">
<link rel="manifest" href="{root}manifest.webmanifest">
<meta name="apple-mobile-web-app-title" content="Neo Trials">
<link rel="preload" href="{root}assets/fonts/cormorant-garamond.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/css/style.css?v={VER}">
</head>
<body>
{gate_body(root)}<a class="skip" href="#main">Skip to content</a>
"""


def topbar(root, current):
    links = [("index.html", "Topics", "home"), ("must-know.html", "Must-know", "must"),
             ("about.html", "About", "about"), ("share.html", "Share", "share"), ("suggest.html", "Suggest", "suggest")]
    current_attr = ' aria-current="page"'
    nav = "".join(
        f'<a href="{root}{href}"{current_attr if key == current else ""}>{label}</a>'
        for href, label, key in links)
    bar = f"""<header class="topbar"><div class="wrap">
<a class="brand" href="{root}index.html"><img src="{root}assets/img/icon.svg" alt="">{e(SITE['title'])}</a>
<nav class="nav" aria-label="Site">{nav}</nav>
</div></header>
"""
    if current == "home":
        return bar  # the home page has its own large search box
    # Every other page: Back, Home and a search box; results replace the page while a search is typed
    return bar + f"""<div class="subbar"><div class="wrap">
<button class="navbtn" type="button" data-back><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>Back</button>
<a class="navbtn" href="{root}index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/></svg>Home</a>
<form class="mini-search" role="search" onsubmit="return false">
<label class="sr-only" for="q">Search trials, drugs and topics</label>
<input id="q" type="search" autocomplete="off" placeholder="Search trials" enterkeyhint="search">
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
</form>
</div></div>
<section class="band" id="results" hidden><div class="wrap">
<div class="section-head"><h2>Results</h2><p id="results-count" aria-live="polite"></p></div>
<ul class="results-list" id="results-list"></ul>
</div></section>
"""


def footer(root, scripts=""):
    return f"""<footer class="site-foot"><div class="wrap">
<p>For paediatric trainees. Trial summaries are teaching aids, not clinical guidance: check the original paper and your local guidelines before you act on them.</p>
<p>Updated {e(SITE['updated'])} · <a href="{root}about.html">About</a> · <a href="{root}share.html">QR code</a></p>
</div></footer>
{scripts}<script src="{root}data/site-data.js?v={VER}"></script>
<script src="{root}assets/js/app.js?v={VER}" defer></script>
</body>
</html>
"""


def count_label(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


ACCESS = {
    "open": "Open access: PDF kept here",
    "free": "Free to read",
    "paywalled": "Subscription needed for the full text",
}


def local_pdf(t):
    """The site's own copy of the paper, if there is one in pdfs/ (named after the trial id)."""
    rel = t.get("pdf") or f"pdfs/{t['id']}.pdf"
    return rel if os.path.exists(os.path.join(ROOT, rel)) else None


def direct_pdf(t):
    """An address that opens the PDF itself, skipping the article page. Only for papers that are
    free to read; subscription papers link to their abstract instead."""
    doi = t.get("doi") or ""
    if t.get("access") == "paywalled":
        return None, None
    if t.get("pmc"):
        if t.get("pmcNoPdf"):
            # PubMed Central has the full text as a web page only (some JAMA papers): /pdf/ gives a 404
            return f"https://pmc.ncbi.nlm.nih.gov/articles/{t['pmc']}/", "Full text · PubMed Central"
        return f"https://pmc.ncbi.nlm.nih.gov/articles/{t['pmc']}/pdf/", "PDF · PubMed Central"
    if t.get("journal") == "NEJM" and doi:
        return f"https://www.nejm.org/doi/pdf/{doi}", "PDF · NEJM"
    return None, None


def trial_card(t, root):
    sec = SEC[t["section"]]
    authors = t.get("firstAuthor") or ""
    if authors and not t.get("groupAuthor"):
        authors += " et al."
    meta = " · ".join(x for x in (authors, t["journal"], str(t["year"])) if x)
    links = []
    local = local_pdf(t)
    direct, source = direct_pdf(t)
    if t["access"] == "paywalled":
        # subscription papers: one link, to the abstract on the journal's site
        if t.get("doi"):
            links.append(f'<a class="btn primary" href="https://doi.org/{e(t["doi"])}" rel="noopener">Abstract · {e(t["journal"])}</a>')
    else:
        if local:
            links.append(f'<a class="btn primary" href="{root}{e(local)}">PDF</a>')
        elif direct:
            links.append(f'<a class="btn primary" href="{e(direct)}" rel="noopener">{e(source)}</a>')
        if t.get("doi"):
            links.append(f'<a class="btn" href="https://doi.org/{e(t["doi"])}" rel="noopener">Article page</a>')
        if t.get("pmid"):
            links.append(f'<a class="btn" href="https://pubmed.ncbi.nlm.nih.gov/{e(t["pmid"])}/" rel="noopener">PubMed</a>')
    s = t.get("summary") or {}
    rows = [("Question", s.get("question")), ("Who", s.get("population")), ("Primary outcome", s.get("primaryOutcome")),
            ("Found", s.get("result")), ("Why it matters", s.get("bottomLine")), ("Limitation", s.get("limitation"))]
    rows = [(k, v) for k, v in rows if v]
    summary = ""
    if rows:
        summary = '<dl class="summary">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows) + "</dl>"
    # Trials that this one grew out of, and the ones it led to ("leadsTo" in the data; the reverse is worked out here)
    def tlink(o):
        href = f"#{o['id']}" if o["section"] == t["section"] else f"{root}topics/{o['section']}.html#{o['id']}"
        return f'<a href="{e(href)}">{e(o["name"])}</a>'
    earlier = sorted((o for o in TRIALS if t["id"] in (o.get("leadsTo") or [])), key=lambda o: o["year"])
    later = sorted((TRIAL[x] for x in (t.get("leadsTo") or []) if x in TRIAL), key=lambda o: o["year"])
    lineage = []
    if earlier:
        lineage.append('<span><b>Builds on</b> ' + ", ".join(tlink(o) for o in earlier) + "</span>")
    if later:
        lineage.append('<span><b>Led to</b> ' + ", ".join(tlink(o) for o in later) + "</span>")
    lineage = f'<p class="lineage">{"".join(lineage)}</p>' if lineage else ""
    note = f'<p class="ptitle" style="font-style:normal">{e(t["licenceNote"])}</p>' if t.get("licenceNote") and t["access"] == "open" else ""
    badge = '<span class="badge must">Must-know</span>' if t.get("core") else ""
    size = f'<span class="size">{e(t["size"])}</span>' if t.get("size") else ""
    return f"""<article class="trial c-{e(sec['colour'])}" id="{e(t['id'])}" data-core="{1 if t.get('core') else 0}" data-year="{t['year']}">
<div class="trial-head"><h3><a href="#{e(t['id'])}">{e(t['name'])}</a></h3>{badge}</div>
<p class="meta">{e(meta)}{' · ' if size else ''}{size}</p>
<p class="compared">{e(t['compared'])}</p>
<p class="ptitle">{e(t['title'])}</p>
{summary}{lineage}{note}
<div class="links">{''.join(links)}{copy_button(t)}</div>
<div class="foot"><span class="access {e(t['access'])}">{ACCESS[t['access']]}</span></div>
</article>
"""


def copy_button(o):
    """Copies the paper's public PubMed address, so it can be sent on without the site's access code."""
    if not o.get("pmid"):
        return ""
    url = f"https://pubmed.ncbi.nlm.nih.gov/{o['pmid']}/"
    return f'<button class="btn copy" type="button" data-copy="{e(url)}">Copy PubMed link</button>'


def review_item(r, root):
    sec = SEC[r["section"]]
    links = []
    if r.get("pmc"):
        links.append(f'<a class="btn primary" href="https://pmc.ncbi.nlm.nih.gov/articles/{e(r["pmc"])}/pdf/" rel="noopener">PDF · PubMed Central</a>')
    if r.get("doi"):
        links.append(f'<a class="btn" href="https://doi.org/{e(r["doi"])}" rel="noopener">Cochrane Library</a>')
    if r.get("pmid"):
        links.append(f'<a class="btn" href="https://pubmed.ncbi.nlm.nih.gov/{e(r["pmid"])}/" rel="noopener">PubMed</a>')
    meta = f"{r['firstAuthor']} et al. · {r['year']} · {r['cd']}"
    s = r.get("summary") or {}
    rows = [(k, v) for k, v in (("Found", s.get("result")), ("Why it matters", s.get("bottomLine")),
                                 ("Limitation", s.get("limitation"))) if v]
    summary = ('<dl class="summary">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows) + "</dl>") if rows else ""
    return f"""<li class="review c-{e(sec['colour'])}" id="{e(r['id'])}">
<h3>{e(r['title'])}</h3>
<p class="meta">{e(meta)}</p>
{summary}
<div class="links">{''.join(links)}{copy_button(r)}</div>
</li>
"""


def build_index():
    root = "./"
    n_core = sum(t.get("core") for t in TRIALS)
    tiles = []
    for s in SECTIONS:
        tiles.append(f"""<a class="tile c-{e(s['colour'])}" href="topics/{e(s['id'])}.html">
<h3>{e(s['name'])}</h3>
<p>{e(s['blurb'])}</p>
</a>""")
    page = head(SITE["title"], "The landmark neonatal trials and Cochrane reviews every trainee should know, grouped by topic, each one tap from the paper.", root, "")
    page += topbar(root, "home")
    page += f"""<main id="main">
<section class="hero">
<div class="wrap">
<div class="hero-grid">
<div>
<h1>Neonatal landmark trials</h1>
<p class="lede">The trials and Cochrane reviews behind how we look after newborns, grouped by topic, each one tap from the paper.</p>
</div>
<form class="search" role="search" onsubmit="return false">
<label for="q">Search trials, drugs and topics</label>
<input id="q" type="search" autocomplete="off" placeholder="e.g. caffeine, cooling, TOBY" enterkeyhint="search">
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
<kbd>/</kbd>
</form>
</div>
<div class="hometl">
<div class="ttl" id="home-timeline" role="img" aria-label="Timeline of every trial on this site by year of publication"><svg aria-hidden="true"></svg></div>
<p class="ttl-key"><span>Every trial on this site, by year of publication, coloured by topic.</span><span><i class="k-dot"></i>Must-know</span><span><i class="k-ring"></i>Further reading</span></p>
</div>
</div>
</section>

<section class="band"><div class="wrap">
<div id="results" hidden>
<div class="section-head"><h2>Results</h2><p id="results-count" aria-live="polite"></p></div>
<ul class="results-list" id="results-list"></ul>
</div>
<div id="topics">
<div class="section-head"><h2>Topics</h2></div>
<div class="tiles">
{''.join(tiles)}
</div>
</div>
</div></section>

<section class="band" style="padding-top:0"><div class="wrap cta-row">
<a class="cta" href="must-know.html"><h3>The must-know list</h3><p>The core trials on one page, for revision and teaching.</p></a>
<a class="cta" href="share.html"><h3>QR code</h3><p>Print it for the unit noticeboard or put it on a slide.</p></a>
<a class="cta" href="about.html"><h3>How to use this</h3><p>What the access labels mean and where the numbers come from.</p></a>
</div></section>
</main>
"""
    page += footer(root)
    write("index.html", page)


def build_topics():
    for i, s in enumerate(SECTIONS):
        root = "../"
        ts = sorted([t for t in TRIALS if t["section"] == s["id"]], key=lambda t: -t["year"])
        rs = sorted([r for r in REVIEWS if r["section"] == s["id"]], key=lambda r: -r["year"])
        n_core = sum(t.get("core") for t in ts)
        tl_data = json.dumps({
            "trials": [{"id": t["id"], "label": t.get("short") or t["name"], "name": t["name"], "year": t["year"], "core": bool(t.get("core"))} for t in ts],
            "reviews": [{"id": r["id"], "year": r["year"], "title": r["title"]} for r in rs],
        }, ensure_ascii=False).replace("</", "<\\/")
        key = '<span><i class="k-dot"></i>Must-know trial</span>'
        if n_core < len(ts):
            key += '<span><i class="k-ring"></i>Further reading</span>'
        if rs:
            key += '<span><i class="k-dia"></i>Cochrane review</span>'
        prev_s = SECTIONS[i - 1] if i > 0 else None
        next_s = SECTIONS[i + 1] if i + 1 < len(SECTIONS) else None
        pager = '<nav class="pager" aria-label="Other topics">'
        if prev_s:
            pager += f'<a class="prev" href="{e(prev_s["id"])}.html"><small>Previous topic</small><span>{e(prev_s["name"])}</span></a>'
        if next_s:
            pager += f'<a class="next" href="{e(next_s["id"])}.html"><small>Next topic</small><span>{e(next_s["name"])}</span></a>'
        pager += "</nav>"
        reviews_html = ""
        if rs:
            reviews_html = f"""<section class="band reviews"><div class="wrap">
<div class="section-head"><h2>Cochrane reviews</h2></div>
<ul class="review-list">
{''.join(review_item(r, root) for r in rs)}</ul>
</div></section>
"""
        chips = ""
        if 0 < n_core < len(ts):
            chips = f"""<div class="toolbar">
<div class="chips" role="group" aria-label="Show">
<button class="chip" type="button" data-filter="all" aria-pressed="true">All</button>
<button class="chip" type="button" data-filter="core" aria-pressed="false">Must-know</button>
</div>
<label class="sort">Sort <select id="sort"><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
</div>"""
        else:
            chips = """<div class="toolbar"><div></div>
<label class="sort">Sort <select id="sort"><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
</div>"""
        page = head(s["name"], f"{s['name']}: {s['blurb']} Landmark neonatal trials and Cochrane reviews.", root, f"topics/{s['id']}.html")
        page += topbar(root, "")
        page += f"""<main id="main">
<section class="topic-hero c-{e(s['colour'])}"><div class="wrap">
<p class="crumb"><a href="../index.html">All topics</a></p>
<h1>{e(s['name'])}</h1>
<p>{e(s['blurb'])}</p>
{f'<p class="story">{e(s["story"])}</p>' if s.get("story") else ""}
<div class="ttl" id="topic-timeline" role="group" aria-label="Timeline of this topic's trials and reviews"><svg></svg></div>
<p class="ttl-key">{key}</p>
<script type="application/json" id="tl-data">{tl_data}</script>
</div></section>
<section class="band"><div class="wrap">
{chips}
<div class="cards" id="cards">
{''.join(trial_card(t, root) for t in ts)}</div>
</div></section>
{reviews_html}<section class="band"><div class="wrap">
<p class="suggest-line">Spotted an error, or a trial that should be here? <a href="../suggest.html?topic={e(s['id'])}">Tell us</a></p>
{pager}</div></section>
</main>
"""
        page += footer(root)
        write(f"topics/{s['id']}.html", page)


def build_must_know():
    root = "./"
    groups = []
    for s in SECTIONS:
        ts = sorted([t for t in TRIALS if t["section"] == s["id"] and t.get("core")], key=lambda t: t["year"])
        if not ts:
            continue
        rows = "".join(
            f'<tr><td><a href="topics/{e(s["id"])}.html#{e(t["id"])}">{e(t["name"])}</a><br><span class="y">{e(t["journal"])} {t["year"]}</span></td><td>{e(t["compared"])}</td></tr>'
            for t in ts)
        groups.append(f'<div class="mk-group c-{e(s["colour"])}" style="--c:var(--{e(s["colour"])})"><h2>{e(s["name"])}</h2><table class="mk-table"><tbody>{rows}</tbody></table></div>')
    n = sum(t.get("core") for t in TRIALS)
    # "Start here": a short reading order for someone new to the unit, following the baby from before birth
    start = []
    for i, tid in enumerate(SITE.get("startHere") or [], 1):
        t = TRIAL.get(tid)
        if not t:
            continue
        s = SEC[t["section"]]
        why = (t.get("summary") or {}).get("bottomLine") or t["compared"]
        start.append(f'<li class="c-{e(s["colour"])}"><span class="sh-n">{i}</span><div>'
                     f'<a class="sh-name" href="topics/{e(s["id"])}.html#{e(t["id"])}">{e(t["name"])}</a> '
                     f'<span class="y">{e(t["journal"])} {t["year"]}</span>'
                     f'<p class="sh-topic">{e(s["name"])}</p><p>{e(why)}</p></div></li>')
    start_html = ""
    if start:
        start_html = f"""<section class="band"><div class="wrap">
<div class="section-head"><h2>Start here</h2></div>
<p class="sh-intro">New to the unit? Read these {len(start)} in order. They follow the baby from before birth to discharge.</p>
<ol class="start-here">{''.join(start)}</ol>
</div></section>
"""
    page = head("Must-know trials", "The neonatal trials every trainee should know, on one page.", root, "must-know.html")
    page += topbar(root, "must")
    page += f"""<main id="main">
<section class="page-hero"><div class="wrap"><h1>The must-know list</h1>
<p>Start with the reading order below, then the full list by topic. Tap a name for the full card and links.</p></div></section>
{start_html}<section class="band" style="padding-top:0"><div class="wrap">
<div class="section-head"><h2>All must-know trials, by topic</h2></div>
{''.join(groups)}</div></section>
</main>
"""
    page += footer(root)
    write("must-know.html", page)


def build_about():
    root = "./"
    page = head("About", "How to use the Neonatal Landmark Trials site, what the access labels mean and where the numbers come from.", root, "about.html")
    page += topbar(root, "about")
    page += f"""<main id="main">
<section class="page-hero"><div class="wrap"><h1>About this site</h1>
<p>A quick way into the evidence behind neonatal practice, for trainees on the unit.</p></div></section>
<section class="band"><div class="wrap prose">
<h2>How to use it</h2>
<p>Pick a topic from the home page, or search for a trial, drug or condition. Each topic has its landmark trials, newest first, and the current Cochrane reviews that pool the evidence. Trials marked <b>Must-know</b> are the ones every trainee should be able to discuss; the rest are further reading.</p>
<p>On a phone you can add the site to your home screen. Pages you have opened once keep working without signal.</p>
<h2>What the access labels mean</h2>
<ul class="legend-list">
<li><span class="access open">Open access: PDF kept here.</span> The paper has an open licence that allows a copy to be shared, so the PDF is kept on this site.</li>
<li><span class="access free">Free to read.</span> The paper is free on PubMed Central or the journal's site, but the publisher keeps the copyright, so we link to it rather than copy it.</li>
<li><span class="access paywalled">Subscription needed.</span> The full text needs a subscription. Try the hospital library or your college access; the abstract is always free on PubMed.</li>
</ul>
<h2>Where the numbers come from</h2>
<p>Each trial's size, results and the Cochrane review findings come from the paper's abstract on PubMed. Free-access status comes from PubMed Central and each journal's own policy. Cochrane reviews are the latest version indexed in PubMed when the site was updated.</p>
<h2>Sharing a paper</h2>
<p>The <b>Copy PubMed link</b> button on each trial and review copies the paper's public PubMed address, which anyone can open without the access code.</p>
<h2>Suggest a trial or report an error</h2>
<p>Use the <a href="suggest.html">Suggest</a> page. Your message goes straight to the person who keeps the site up to date.</p>
<h2>Adding or changing a trial</h2>
<p>Everything on the site comes from one file, <code>data/trials.json</code>. Edit it and run <code>python3 tools/build.py</code> to rebuild every page. The README in the repository has the details.</p>
<h2>Please note</h2>
<p>The summaries here are for teaching. They are not clinical guidance and they do not replace reading the paper or following your unit's guidelines.</p>
</div></section>
</main>
"""
    page += footer(root)
    write("about.html", page)


def build_share():
    root = "./"
    page = head("QR code", "QR code and link for the Neonatal Landmark Trials site.", root, "share.html")
    page += topbar(root, "share")
    page += f"""<main id="main">
<section class="page-hero"><div class="wrap"><h1>Share the site</h1>
<p>Scan to open the trials on a phone. Print this page for the unit noticeboard, or download the code for a slide.</p></div></section>
<section class="band"><div class="wrap share">
<div class="qr"><img src="qr/qr-code.svg" width="320" height="320" alt="QR code linking to {e(BASE)}"></div>
<div>
<h2 style="font-family:var(--serif);font-size:34px;margin:0 0 8px">Neonatal landmark trials</h2>
<p class="url">{e(BASE)}</p>
<div class="links" style="margin-top:14px">
<a class="btn primary" href="qr/qr-code.png" download>Download QR (PNG)</a>
<a class="btn" href="qr/qr-code.svg" download>Download QR (SVG)</a>
<button class="btn" type="button" onclick="window.print()">Print this page</button>
</div>
</div>
</div></section>
</main>
"""
    page += footer(root)
    write("share.html", page)


def build_suggest():
    """A form that sends the message through Web3Forms (web3forms.com), which emails it on. The page holds
    only the Web3Forms access key ("formKey" in "site"), which is public by design: the address it delivers
    to is kept by Web3Forms and never appears in the page or the repository."""
    root = "./"
    key = SITE.get("formKey") or ""
    names = sorted({t["name"] for t in TRIALS} | {r["title"] for r in REVIEWS})
    options = "".join(f'<option value="{e(n)}"></option>' for n in names)
    topics = "".join(f'<option value="{e(s["id"])}">{e(s["name"])}</option>' for s in SECTIONS)
    page = head("Suggest a trial", "Suggest a trial for the Neonatal Landmark Trials site, or report an error.", root, "suggest.html")
    page += topbar(root, "suggest")
    page += f"""<main id="main">
<section class="page-hero"><div class="wrap"><h1>Suggest a trial or report an error</h1>
<p>Know a trial that belongs here, or spotted something wrong? Fill this in and press Send.</p></div></section>
<section class="band"><div class="wrap">
<form class="suggest" id="suggest" data-key="{e(key)}" novalidate>
<fieldset class="choice"><legend>What would you like to do?</legend>
<label><input type="radio" name="kind" value="suggest" checked> Suggest a trial</label>
<label><input type="radio" name="kind" value="error"> Report an error or something out of date</label>
</fieldset>
<label for="s-paper"><span data-for="suggest">Which trial?</span><span data-for="error" hidden>Which trial, review or page?</span></label>
<input id="s-paper" name="paper" list="s-names" autocomplete="off" placeholder="e.g. the trial's name or acronym">
<datalist id="s-names">{options}</datalist>
<p class="err" id="s-paper-err" hidden>Please say which trial or page you mean.</p>
<label for="s-topic">Topic <span class="opt">(optional)</span></label>
<select id="s-topic" name="topic"><option value="">Not sure</option>{topics}</select>
<label for="s-link">PubMed link, PMID or DOI <span class="opt">(if you have it)</span></label>
<input id="s-link" name="link" autocomplete="off" inputmode="url">
<label for="s-why"><span data-for="suggest">Why should it be here?</span><span data-for="error" hidden>What needs changing?</span></label>
<textarea id="s-why" name="why" rows="5"></textarea>
<label for="s-name">Your name <span class="opt">(optional)</span></label>
<input id="s-name" name="name" autocomplete="name">
<label for="s-email">Your email <span class="opt">(optional, if you'd like a reply)</span></label>
<input id="s-email" name="email" type="email" autocomplete="email" inputmode="email">
<p class="err" id="s-email-err" hidden>That email address doesn't look right.</p>
<input type="checkbox" name="botcheck" hidden tabindex="-1" autocomplete="off">
<div class="links" style="margin-top:18px"><button class="btn primary" type="submit" id="s-send">Send</button></div>
<p class="status" id="s-status" role="status" aria-live="polite"></p>
</form>
</div></section>
</main>
"""
    page += footer(root)
    write("suggest.html", page)


def build_404():
    root = BASE_PATH
    page = head("Page not found", "This page does not exist.", root, "404.html")
    page += topbar(root, "")
    page += f"""<main id="main">
<section class="page-hero"><div class="wrap"><h1>Page not found</h1>
<p>That page has moved or never existed. The trials are all still here.</p></div></section>
<section class="band"><div class="wrap"><div class="links"><a class="btn primary" href="{root}index.html">Go to all topics</a><a class="btn" href="{root}must-know.html">Must-know list</a></div></div></section>
</main>
"""
    page += footer(root)
    write("404.html", page)


def build_data_js():
    slim = {
        "sections": [{k: s.get(k) for k in ("id", "name", "blurb", "colour", "keywords")} for s in SECTIONS],
        "trials": [{k: t.get(k) for k in ("id", "name", "short", "section", "core", "year", "journal", "compared", "title", "firstAuthor", "keywords")} for t in TRIALS],
        "reviews": [{k: r.get(k) for k in ("id", "section", "title", "firstAuthor", "year", "cd", "keywords")} for r in REVIEWS],
    }
    write("data/site-data.js", "window.LT_DATA = " + json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + ";\n")


def build_meta_files():
    pages = ["", "must-know.html", "about.html", "share.html", "suggest.html"] + [f"topics/{s['id']}.html" for s in SECTIONS]
    today = date.today().isoformat()
    urls = "".join(f"  <url><loc>{e(BASE + p)}</loc><lastmod>{today}</lastmod></url>\n" for p in pages)
    if GATE:
        # Behind an access code: ask search engines to stay out, and publish no sitemap
        write("robots.txt", "User-agent: *\nDisallow: /\n")
        sm = os.path.join(ROOT, "sitemap.xml")
        if os.path.exists(sm):
            os.remove(sm)
    else:
        write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
        write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    manifest = {
        "name": SITE["title"], "short_name": "Neo Trials",
        "description": "Landmark neonatal trials and Cochrane reviews for trainees.",
        "start_url": "./index.html", "scope": "./", "display": "standalone",
        "background_color": "#f5f0e8", "theme_color": "#0f1117",
        "icons": [
            {"src": "assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "assets/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    write("manifest.webmanifest", json.dumps(manifest, indent=2) + "\n")
    precache = ["./", "index.html", "must-know.html", "about.html", "share.html", "suggest.html",
                "assets/css/style.css?v=" + VER, "assets/js/app.js?v=" + VER, "data/site-data.js?v=" + VER,
                "assets/img/icon.svg", "assets/img/favicon-32.png", "qr/qr-code.svg",
                "assets/fonts/cormorant-garamond.woff2", "assets/fonts/dm-sans.woff2", "assets/fonts/dm-mono.woff2"] + [f"topics/{s['id']}.html" for s in SECTIONS]
    sw = f"""/* Offline cache for Neonatal Landmark Trials. Generated by tools/build.py — do not edit by hand. */
const CACHE = "lt-{VER}";
const PRECACHE = {json.dumps(precache)};
self.addEventListener("install", (e) => {{
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
}});
self.addEventListener("activate", (e) => {{
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
}});
self.addEventListener("fetch", (e) => {{
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  if (req.mode === "navigate") {{
    // Pages: ask the server for the latest copy every time (GitHub lets browsers reuse a page for 10 minutes),
    // fall back to the cached copy offline
    let fresh;
    try {{ fresh = fetch(new Request(req, {{ cache: "no-cache" }})); }} catch (err) {{ fresh = fetch(req); }}
    e.respondWith(fresh.then((res) => {{ if (res.ok && res.type === "basic") {{ const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }} return res; }})
      .catch(() => caches.match(req).then((r) => r || caches.match("index.html"))));
    return;
  }}
  // Everything else (styles, scripts, PDFs): cached copy first, refreshed in the background
  e.respondWith(caches.match(req).then((cached) => {{
    const net = fetch(req).then((res) => {{ if (res.ok) {{ const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }} return res; }}).catch(() => cached);
    return cached || net;
  }}));
}});
"""
    write("sw.js", sw)


def set_code(code):
    """Store only a hash of the access code in data/trials.json, then rebuild."""
    code = "".join(code.split()).upper()
    if not code.isascii() or not code.isalnum() or len(code) > 12:
        raise SystemExit("Use up to 12 letters and/or digits. Digits only gives phones the number pad.")
    path = os.path.join(ROOT, "data", "trials.json")
    data = json.load(open(path, encoding="utf-8"))
    data["site"]["accessHash"] = str(cyrb53(GATE_SALT + code))
    data["site"]["accessLength"] = len(code)
    data["site"]["accessKind"] = "digits" if code.isdigit() else "text"
    json.dump(data, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("Access code updated. Rebuilding…")


def remove_code():
    path = os.path.join(ROOT, "data", "trials.json")
    data = json.load(open(path, encoding="utf-8"))
    data["site"].pop("accessHash", None)
    data["site"].pop("accessLength", None)
    data["site"].pop("accessKind", None)
    json.dump(data, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("Access code removed. Rebuilding…")


def set_form_key(key):
    """The Web3Forms access key the Suggest page sends through (get one free at web3forms.com)."""
    key = key.strip()
    if not re.fullmatch(r"[0-9a-fA-F-]{20,64}", key):
        raise SystemExit("That doesn't look like a Web3Forms access key.")
    path = os.path.join(ROOT, "data", "trials.json")
    data = json.load(open(path, encoding="utf-8"))
    data["site"]["formKey"] = key
    json.dump(data, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("Form key updated. Rebuilding…")


if __name__ == "__main__":
    import subprocess
    import sys
    if len(sys.argv) >= 3 and sys.argv[1] == "--set-form-key":
        set_form_key(sys.argv[2])
        raise SystemExit(subprocess.call([sys.executable, os.path.abspath(__file__)]))
    if len(sys.argv) >= 3 and sys.argv[1] == "--set-code":
        set_code(sys.argv[2])
        raise SystemExit(subprocess.call([sys.executable, os.path.abspath(__file__)]))
    if len(sys.argv) >= 2 and sys.argv[1] == "--remove-code":
        remove_code()
        raise SystemExit(subprocess.call([sys.executable, os.path.abspath(__file__)]))
    build_index()
    build_topics()
    build_must_know()
    build_about()
    build_share()
    build_suggest()
    build_404()
    build_data_js()
    build_meta_files()
    print(f"Built {len(SECTIONS)} topic pages, {len(TRIALS)} trials, {len(REVIEWS)} reviews (assets v{VER}).")
