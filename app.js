/* Neonatal Landmark Trials — search, timeline, filters, offline support. No dependencies. */
{
  const root = document.documentElement.dataset.root || "./";
  const D = window.LT_DATA || null;

  /* Offline: cache pages so the site works on wards with poor signal */
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register(root + "sw.js", { scope: root }).catch(() => {});
    });
  }

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue("--" + name).trim() || "#888";

  /* ── Home: search ───────────────────────────────── */
  const q = document.getElementById("q");
  if (q && D) {
    const secById = Object.fromEntries(D.sections.map((s) => [s.id, s]));
    const items = [
      ...D.trials.map((t) => ({
        kind: "Trial", name: t.name, year: t.year, sec: secById[t.section],
        line: t.compared, href: `${root}topics/${t.section}.html#${t.id}`,
        hay: [t.name, t.compared, t.title, t.firstAuthor, t.journal, t.year, secById[t.section].name].join(" ").toLowerCase(),
      })),
      ...D.reviews.map((r) => ({
        kind: "Cochrane review", name: r.title, year: r.year, sec: secById[r.section],
        line: `${r.firstAuthor} et al. ${r.cd}`, href: `${root}topics/${r.section}.html#${r.id}`,
        hay: [r.title, r.firstAuthor, r.cd, "cochrane review", secById[r.section].name].join(" ").toLowerCase(),
      })),
      ...D.sections.map((s) => ({
        kind: "Topic", name: s.name, year: "", sec: s, line: s.blurb, href: `${root}topics/${s.id}.html`,
        hay: [s.name, s.blurb].join(" ").toLowerCase(),
      })),
    ];
    const results = document.getElementById("results");
    const list = document.getElementById("results-list");
    const topics = document.getElementById("topics");
    const count = document.getElementById("results-count");
    const run = () => {
      const terms = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      if (!terms.length) { results.hidden = true; topics.hidden = false; return; }
      const hits = items
        .filter((it) => terms.every((t) => it.hay.includes(t)))
        .map((it) => ({ it, score: terms.reduce((a, t) => a + (it.name.toLowerCase().includes(t) ? 3 : 1), 0) + (it.kind === "Topic" ? 1 : 0) }))
        .sort((a, b) => b.score - a.score || (b.it.year || 0) - (a.it.year || 0))
        .slice(0, 40);
      count.textContent = hits.length ? `${hits.length} match${hits.length === 1 ? "" : "es"}` : "";
      list.innerHTML = hits.length
        ? hits.map(({ it }) => `<li class="c-${esc(it.sec.colour)}"><a href="${esc(it.href)}">
            <span class="rn">${esc(it.name)}</span><span class="ry">${esc(it.year)}</span>
            <span class="rc"><span class="kind">${esc(it.kind)} · ${esc(it.sec.name)}</span><br>${esc(it.line)}</span></a></li>`).join("")
        : `<li class="empty">Nothing matches “${esc(q.value)}”. Try a trial name, a drug or a topic, such as “caffeine” or “cooling”.</li>`;
      results.hidden = false; topics.hidden = true;
    };
    q.addEventListener("input", run);
    q.addEventListener("keydown", (e) => { if (e.key === "Escape") { q.value = ""; run(); } });
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== q && !/input|select|textarea/i.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
    });
    if (q.value) run();
  }

  /* ── Topic page: timeline of this topic's trials and reviews ── */
  const box = document.getElementById("topic-timeline");
  const tlData = document.getElementById("tl-data");
  if (box && tlData) {
    const data = JSON.parse(tlData.textContent);
    const svg = box.querySelector("svg");
    const meas = document.createElement("canvas").getContext("2d");
    const trials = [...data.trials].sort((a, b) => a.year - b.year || b.core - a.core);
    const reviews = [...data.reviews].sort((a, b) => a.year - b.year);
    const draw = () => {
      const W = box.clientWidth;
      if (!W) return;
      const small = W < 560;
      const fs = small ? 15 : 17, ys = small ? 11 : 12, rowH = fs + 9, r = small ? 6 : 7;
      const all = [...trials.map((t) => t.year), ...reviews.map((v) => v.year)];
      let y0 = Math.min(...all) - 1, y1 = Math.max(...all) + 1;
      if (y1 - y0 < 10) { const pad = (10 - (y1 - y0)) / 2; y0 -= pad; y1 += pad; }
      const L = 10, R = 10;
      const x = (y) => L + ((y - y0) / (y1 - y0)) * (W - L - R);
      // trials published the same year sit side by side
      const byYear = {};
      trials.forEach((t) => (byYear[t.year] = byYear[t.year] || []).push(t));
      const pts = trials.map((t) => {
        const g = byYear[t.year], i = g.indexOf(t);
        return { t, cx: x(t.year) + (i - (g.length - 1) / 2) * (2 * r + 4) };
      });
      // labels: put each in the lowest row where it doesn't collide with another label
      const rows = [], leaders = [];
      const labs = pts.map((p) => {
        meas.font = `600 ${fs}px "Cormorant Garamond", Georgia, serif`;
        const wn = meas.measureText(p.t.label).width;
        meas.font = `${ys}px "DM Mono", ui-monospace, monospace`;
        const wy = meas.measureText(String(p.t.year)).width;
        const w = wn + 6 + wy;
        // same-year pairs: first label ends at its dot, the next starts at its dot
        const g = byYear[p.t.year], gi = g.indexOf(p.t);
        const want = g.length > 1 && gi === 0 ? p.cx + 4 - w : g.length > 1 && gi === g.length - 1 ? p.cx - 4 : p.cx - w / 2;
        let lx = Math.min(Math.max(want, 0), W - w);
        // a row is free when no label there overlaps this one, this label's leader line
        // crosses no label in a lower row, and no taller leader already passes through it
        const free = (k) =>
          !(rows[k] || []).some(([a, b]) => lx < b + 8 && lx + w > a - 8) &&
          !rows.slice(0, k).some((rw) => (rw || []).some(([a, b]) => p.cx > a - 6 && p.cx < b + 6)) &&
          !leaders.some(([cx, rk]) => rk > k && cx > lx - 6 && cx < lx + w + 6);
        let row = 0;
        while (row < rows.length && !free(row)) row++;
        (rows[row] = rows[row] || []).push([lx, lx + w]);
        leaders.push([p.cx, row]);
        return { p, lx, w, wn, row };
      });
      const nRows = rows.length;
      const top = 8, axisY = top + nRows * rowH + 16;
      const ry = axisY + 40, d = small ? 6 : 7;
      // reviews close in time stack downwards rather than overlap
      const rplaced = reviews.map((v) => ({ v, cx: x(v.year), lv: 0 }));
      rplaced.forEach((q, i) => { while (rplaced.slice(0, i).some((o) => o.lv === q.lv && Math.abs(o.cx - q.cx) < 2 * d + 4)) q.lv++; });
      const lanes = reviews.length ? 1 + Math.max(...rplaced.map((q) => q.lv)) : 0;
      const H = axisY + (lanes ? 40 + d + 10 + (lanes - 1) * (2 * d + 4) : 34);
      if (box.style.height !== H + "px") box.style.height = H + "px";
      const step = (y1 - y0) <= 14 ? 2 : (y1 - y0) <= 30 ? 5 : 10;
      let s = `<line class="ax" x1="${L}" x2="${W - R}" y1="${axisY}" y2="${axisY}"/>`;
      const eff = step * (small && step < 10 && (y1 - y0) > 12 ? 2 : 1);
      for (let y = Math.ceil(y0 / eff) * eff; y <= y1; y += eff) {
        const xx = x(y);
        if (xx < L + 12 || xx > W - R - 12) continue;
        s += `<line class="ax" x1="${xx}" x2="${xx}" y1="${axisY}" y2="${axisY + 5}"/><text class="tick" x="${xx}" y="${axisY + 20}" text-anchor="middle">${y}</text>`;
      }
      for (const l of labs) {
        const ly = top + (nRows - 1 - l.row) * rowH + fs;
        const lead = Math.min(Math.max(l.p.cx, l.lx + 4), l.lx + l.w - 4);
        s += `<line class="lead" x1="${l.p.cx}" x2="${l.p.cx}" y1="${axisY - r - 3}" y2="${ly + 5}"/>`;
        if (Math.abs(lead - l.p.cx) > 1) s += `<line class="lead" x1="${l.p.cx}" x2="${lead}" y1="${ly + 5}" y2="${ly + 5}"/>`;
        s += `<a href="#${esc(l.p.t.id)}" aria-label="${esc(l.p.t.name)}, ${l.p.t.year}"><text class="lbl" x="${l.lx}" y="${ly}" style="font-size:${fs}px">${esc(l.p.t.label)}<tspan class="yr" dx="6" style="font-size:${ys}px">${l.p.t.year}</tspan></text></a>`;
      }
      for (const p of pts) {
        s += `<a href="#${esc(p.t.id)}" aria-label="${esc(p.t.name)}, ${p.t.year}"><title>${esc(p.t.name)} (${p.t.year})</title>` +
          (p.t.core ? `<circle class="dot" cx="${p.cx}" cy="${axisY}" r="${r}"/>` : `<circle class="ring" cx="${p.cx}" cy="${axisY}" r="${r - 1}"/>`) + `</a>`;
      }
      for (const q of rplaced) {
        const cy = ry + q.lv * (2 * d + 4), cx = q.cx, v = q.v;
        s += `<a href="#${esc(v.id)}" aria-label="Cochrane review, ${v.year}: ${esc(v.title)}"><title>Cochrane review (${v.year}): ${esc(v.title)}</title><path class="dia" d="M${cx} ${cy - d}L${cx + d} ${cy}L${cx} ${cy + d}L${cx - d} ${cy}Z"/></a>`;
      }
      svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
      svg.innerHTML = s;
    };
    new ResizeObserver(draw).observe(box);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
  }

  /* ── Topic page: filter and sort ─────────────────── */
  const cards = document.getElementById("cards");
  if (cards) {
    const chips = [...document.querySelectorAll(".chip[data-filter]")];
    const sel = document.getElementById("sort");
    const all = [...cards.querySelectorAll(".trial")];
    const apply = () => {
      const f = chips.find((c) => c.getAttribute("aria-pressed") === "true")?.dataset.filter || "all";
      all.forEach((el) => { el.hidden = f === "core" && el.dataset.core !== "1"; });
      const k = sel?.value || "newest";
      const val = (el) => (k === "cited" ? -Number(el.dataset.cites || 0) : k === "oldest" ? Number(el.dataset.year) : -Number(el.dataset.year));
      all.slice().sort((a, b) => val(a) - val(b)).forEach((el) => cards.appendChild(el));
    };
    chips.forEach((c) => c.addEventListener("click", () => {
      chips.forEach((o) => o.setAttribute("aria-pressed", String(o === c)));
      apply();
    }));
    sel?.addEventListener("change", apply);
    // Show a linked trial even when the must-know filter would hide it
    const reveal = () => {
      const el = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (el?.hidden) { chips.forEach((o) => o.setAttribute("aria-pressed", String(o.dataset.filter === "all"))); apply(); el.scrollIntoView(); }
    };
    window.addEventListener("hashchange", reveal);
    apply(); reveal();
  }
}
