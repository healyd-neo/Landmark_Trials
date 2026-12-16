#!/usr/bin/env python3
"""Monthly check of the site's PubMed and PubMed Central links (run by .github/workflows/check-links.yml).

Asks NCBI's ID converter about every paper in data/trials.json and reports:
  - a PMID that PubMed no longer knows (its PubMed link would give a 404)
  - a PubMed Central ID that doesn't match the paper, or whose copy isn't public (its PDF link would give a 404)
  - a held-back copy ("pmcPending") that PubMed Central has now released, ready to link again

Writes a Markdown report to the file named as the first argument (default: link-report.md) and exits
with status 1 if anything needs attention, 0 if all is well. Standard library only.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDCONV = "https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/"   # PubMed Central status (knows PMC papers only)
ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"   # PubMed records (every paper)
TOOL = "landmark-trials-link-check"


def get_json(url, params):
    q = urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{url}?{q}", timeout=60) as r:
                return json.load(r)
        except Exception as err:  # network hiccup: wait and try again
            if attempt == 2:
                raise SystemExit(f"Could not reach NCBI ({url}): {err}")
            time.sleep(10)


def batches(ids, n=200):
    for i in range(0, len(ids), n):
        yield ids[i:i + n]


def pmc_status(pmids):
    """PMID -> ID converter record: {'pmcid', 'live' (False while embargoed), 'release-date'} or {'errmsg'}."""
    out = {}
    for b in batches(pmids):
        data = get_json(IDCONV, {"ids": ",".join(b), "idtype": "pmid", "format": "json", "tool": TOOL})
        for rec in data.get("records", []):
            out[str(rec.get("requested-id") or rec.get("pmid"))] = rec
        time.sleep(1)
    return out


def pubmed_titles(pmids):
    """PMID -> PubMed title, or None if PubMed has no such record."""
    out = {}
    for b in batches(pmids):
        res = get_json(ESUMMARY, {"db": "pubmed", "id": ",".join(b), "retmode": "json", "tool": TOOL}).get("result", {})
        for pmid in b:
            rec = res.get(pmid) or {}
            out[pmid] = None if (not rec or rec.get("error")) else rec.get("title", "")
        time.sleep(1)
    return out


def words(s):
    return {w for w in "".join(c.lower() if c.isalnum() else " " for c in s or "").split() if len(w) > 3}


def main():
    report_path = sys.argv[1] if len(sys.argv) > 1 else "link-report.md"
    d = json.load(open(os.path.join(ROOT, "data", "trials.json"), encoding="utf-8"))
    papers = [("Trial", t) for t in d["trials"]] + [("Cochrane review", r) for r in d["reviews"]]
    pmids = [str(p["pmid"]) for _, p in papers if p.get("pmid")]
    titles = pubmed_titles(pmids)
    pmc = pmc_status(pmids)

    problems, released = [], []
    for kind, p in papers:
        name = p.get("name") or p.get("title")
        pmid = str(p.get("pmid") or "")
        if not pmid:
            continue
        if titles.get(pmid) is None:
            problems.append(f"- **{name}** ({kind}, `{p['id']}`): PubMed has no record {pmid}, so its PubMed link gives a 404.")
            continue
        a, b = words(p.get("title")), words(titles[pmid])
        if a and b and len(a & b) / len(a | b) < 0.5:
            problems.append(f"- **{name}** (`{p['id']}`): PMID {pmid} is \"{titles[pmid]}\", which doesn't look like this paper.")
        rec = pmc.get(pmid, {})
        in_pmc = bool(rec.get("pmcid")) and "errmsg" not in rec
        live = in_pmc and rec.get("live", True) is not False
        if p.get("pmc"):
            if not in_pmc:
                problems.append(f"- **{name}** (`{p['id']}`): PubMed Central has no copy listed for this paper, so its {p['pmc']} link may give a 404.")
            elif rec["pmcid"] != p["pmc"]:
                problems.append(f"- **{name}** (`{p['id']}`): the site links {p['pmc']}, but PubMed lists {rec['pmcid']}.")
            elif not live:
                when = f" (due {rec['release-date']})" if rec.get("release-date") else ""
                problems.append(f"- **{name}** (`{p['id']}`): {p['pmc']} isn't public on PubMed Central yet{when}, so its link gives a 404. "
                                f"Rename `pmc` to `pmcPending` and clear `freeUrl` until it is.")
        if p.get("pmcPending") and live and rec.get("pmcid") == p["pmcPending"]:
            released.append(f"- **{name}** (`{p['id']}`): {p['pmcPending']} is now public. Rename `pmcPending` to `pmc` and set "
                            f"`freeUrl` to https://pmc.ncbi.nlm.nih.gov/articles/{p['pmcPending']}/, then rebuild.")

    lines = [f"Checked {len(papers)} papers against PubMed on {time.strftime('%d %B %Y')}.", ""]
    if problems:
        lines += ["### Links that need fixing", ""] + problems + [""]
    if released:
        lines += ["### PubMed Central copies now released", ""] + released + [""]
    if not problems and not released:
        lines += ["Nothing needs attention."]
    lines += ["", "Edit `data/trials.json`, then run `python3 tools/build.py`. This check runs on the 1st of each month."]
    open(report_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if (problems or released) else 0


if __name__ == "__main__":
    sys.exit(main())
