# Neonatal Landmark Trials

A small website for paediatric trainees: the landmark neonatal trials and current Cochrane reviews, grouped into 14 topics, each one tap from the paper. Built to be opened from a QR code on a phone.

- **Home page**: search, a timeline of every trial by year, and a tile for each topic
- **Topic pages** (`topics/`): trial cards with what was compared, links to the free full text, the publisher and PubMed, plus the Cochrane reviews for that topic
- **Must-know list**: the core trials on one page (prints as a handout)
- **Share page**: the QR code, ready to print or download
- Works on iPhone and Android, can be added to the home screen, and keeps working offline for pages already opened
- Protected by an access code (see below)

Planned address: **https://healyd-neo.github.io/Landmark_Trials/**


## Publish it on GitHub Pages

1. On GitHub (account `healyd-neo`), create a new repository called **`Landmark_Trials`**.
2. Upload everything in this folder, keeping the folder structure. The easiest way is GitHub Desktop, or drag the files into the web page under *Add file → Upload files*. Include the hidden `.nojekyll` file.
3. In the repository, go to *Settings → Pages*, set *Source* to *Deploy from a branch*, choose `main` and `/ (root)`, and save.
4. After a minute or two the site is live at the address above.

If you use a different repository name, change `baseUrl` in `data/trials.json`, then run `python3 tools/build.py` and `python3 tools/make_qr.py` so the links and QR code match.

## Access code

Visitors are asked for a code before they see anything (letters aren't case-sensitive); their phone remembers it after the first time. The code itself is **not** stored in this repository, only a hash of it.

- Change it: `python3 tools/build.py --set-code ABCD` (up to 12 letters or digits; a digits-only code brings up the number pad on phones)
- Remove it: `python3 tools/build.py --remove-code`

This keeps casual visitors and search engines out. It is not strong security: GitHub Pages serves every file publicly, so anyone determined (or anyone who knows a direct PDF address) can get past it. Don't put anything confidential on the site.

## Adding or editing trials

Everything comes from **`data/trials.json`**. Edit it, then rebuild:

```
python3 tools/build.py
```

Each trial looks like this:

```json
{
  "id": "coin",                       // short name, used in links: topics/respiratory.html#coin
  "name": "COIN",
  "section": "respiratory",           // one of the topic ids in "sections"
  "core": true,                       // true = shown as Must-know
  "title": "Nasal CPAP or intubation at birth for very preterm infants",
  "firstAuthor": "Morley",
  "year": 2008,
  "journal": "NEJM",
  "compared": "Nasal CPAP vs intubation at birth, 25–28 weeks",
  "keywords": "CPAP, intubation, mechanical ventilation, ventilation, ...",  // hidden; used only by the search
  "size": "610 babies",               // number randomised, from the abstract; shown on the card
  "access": "free",                   // "open", "free" or "paywalled"
  "pdf": null,                        // e.g. "pdfs/coin.pdf" when access is "open"
  "freeUrl": "https://www.nejm.org/doi/full/10.1056/NEJMoa072788",
  "freeLabel": "NEJM",
  "doi": "10.1056/NEJMoa072788",
  "pmid": "18272893",
  "summary": {                        // shown on the card as Found / Why it matters / Limitation
    "result": "...", "bottomLine": "...", "limitation": "..."
  },
  "leadsTo": ["optimist-a"]           // optional; later trials this one led to ("Builds on" is worked out)
}
```

Topics live in `"sections"`, and Cochrane reviews in `"reviews"`. A new topic gets its own page automatically.

`"keywords"` (on trials, reviews and topics) are never shown, but the search box (on every page) looks through them, so a search for "ventilation" finds COIN and SUPPORT. Separate them with commas. The search ignores capitals and accents, treats British and American spellings like haemorrhage/hemorrhage alike, matches the start of words, and treats "ventilated" and "ventilation" as the same.

**Start here.** The reading order at the top of the Must-know page is `"startHere"` in `"site"`: a list of trial ids, in order.

**Suggest page.** The Suggest page sends each message through [Web3Forms](https://web3forms.com) (free, 250 a month), which emails it to you. The page holds only the Web3Forms access key (`"formKey"` in `"site"`); that key is public by design, and your address is kept by Web3Forms, never in the site. To use a different key: `python3 tools/build.py --set-form-key YOUR-KEY`

**Monthly link check.** On the 1st of each month, GitHub runs `tools/check_links.py`. It asks PubMed whether every PMID still exists and matches its paper, and asks PubMed Central whether each linked copy is public. If anything needs attention, it opens an issue on the repository, and GitHub emails you. To run it now: the repository's **Actions** tab → *Monthly link check* → *Run workflow*.

## PDFs

- **Open licence (HELIX, SafeBoosC II, ELFIN):** the PDFs are kept in `pdfs/` and the card's button opens that copy.
- **Free to read, publisher's copyright:** the button opens the PDF directly on PubMed Central or NEJM. The PDF isn't kept here.
- **Full text but no PDF on PubMed Central** (some JAMA papers): `"pmcNoPdf": true` makes the button open the full-text page instead.
- **Not yet public on PubMed Central:** a new Cochrane review can get a PubMed Central ID before its copy is released, and the link shows a 404 until then. Its ID is kept as `"pmcPending"` instead of `"pmc"`, so no PDF button is shown. Once the copy is public, rename `pmcPending` to `pmc` and set `freeUrl` to its PubMed Central page.
- **Subscription papers:** the button opens the abstract on the journal's site, via the DOI.

To keep a copy of another openly licensed paper, save it as `pdfs/<trial id>.pdf`, set its `"access"` to `"open"` in `data/trials.json`, and run `python3 tools/build.py`. Don't put publisher-copyright PDFs in a public repository: anyone with a file's address can download it, whatever the access code.

## On phones

- **iPhone**: open the site in Safari, tap *Share → Add to Home Screen*.
- **Android**: open it in Chrome, tap the menu, then *Install app* or *Add to Home screen*.

## Folder layout

```
index.html, must-know.html, about.html, share.html, suggest.html, 404.html   generated pages
topics/                one generated page per topic
data/trials.json       the master list (edit this)
data/site-data.js      generated search data
assets/css, assets/js  styles and scripts
assets/fonts           Cormorant Garamond, DM Sans, DM Mono (SIL Open Font Licence)
assets/img             icons
pdfs/                  openly licensed PDFs
qr/                    QR code (PNG and SVG)
tools/build.py         rebuilds the pages (Python 3, no extra packages)
tools/make_qr.py       rebuilds the QR code (needs: python3 -m pip install segno)
tools/check_links.py   the monthly PubMed link check (run by .github/workflows/check-links.yml)
sw.js, manifest.webmanifest   offline support and home-screen install
```

Summaries are teaching aids, not clinical guidance.
