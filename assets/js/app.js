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

  /* ── Timelines ────────────────────────────────────── */
  const meas = document.createElement("canvas").getContext("2d");
  const lighten = (hex, k) => {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex);
    if (!m) return hex;
    const n = parseInt(m[1], 16), mix = (c) => Math.round(c + (255 - c) * k);
    return `rgb(${mix(n >> 16)},${mix((n >> 8) & 255)},${mix(n & 255)})`;
  };
  const dark = () => window.matchMedia("(prefers-color-scheme: dark)").matches;

  // One topic: trials named above the axis, Cochrane reviews as diamonds below it.
  // opts.href(id) builds each link; opts.colour tints the marks (otherwise they use the text colour).
  function drawTopic(box, data, opts) {
    opts = opts || {};
    const svg = box.querySelector("svg");
    const trials = [...data.trials].sort((a, b) => a.year - b.year || b.core - a.core);
    const reviews = [...data.reviews].sort((a, b) => a.year - b.year);
    const href = opts.href || ((id) => "#" + id);
    const col = opts.colour;
    const W = box.clientWidth;
    if (!W || !trials.length) return;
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
    // each label goes in the lowest row where it overlaps no other label, its leader line
    // crosses no label below it, and no taller leader line passes through it
    const rows = [], leaders = [];
    const labs = pts.map((p) => {
      meas.font = `600 ${fs}px "Cormorant Garamond", Georgia, serif`;
      const wn = meas.measureText(p.t.label).width;
      meas.font = `${ys}px "DM Mono", ui-monospace, monospace`;
      const w = wn + 6 + meas.measureText(String(p.t.year)).width;
      const g = byYear[p.t.year], gi = g.indexOf(p.t);
      const want = g.length > 1 && gi === 0 ? p.cx + 4 - w : g.length > 1 && gi === g.length - 1 ? p.cx - 4 : p.cx - w / 2;
      const lx = Math.min(Math.max(want, 0), W - w);
      const free = (k) =>
        !(rows[k] || []).some(([a, b]) => lx < b + 8 && lx + w > a - 8) &&
        !rows.slice(0, k).some((rw) => (rw || []).some(([a, b]) => p.cx > a - 6 && p.cx < b + 6)) &&
        !leaders.some(([cx, rk]) => rk > k && cx > lx - 6 && cx < lx + w + 6);
      let row = 0;
      while (row < rows.length && !free(row)) row++;
      (rows[row] = rows[row] || []).push([lx, lx + w]);
      leaders.push([p.cx, row]);
      return { p, lx, w, row };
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
    const eff = step * (small && step < 10 && (y1 - y0) > 12 ? 2 : 1);
    let s = `<line class="ax" x1="${L}" x2="${W - R}" y1="${axisY}" y2="${axisY}"/>`;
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
      s += `<a href="${esc(href(l.p.t.id))}" aria-label="${esc(l.p.t.name)}, ${l.p.t.year}"><text class="lbl" x="${l.lx}" y="${ly}" style="font-size:${fs}px">${esc(l.p.t.label)}<tspan class="yr" dx="6" style="font-size:${ys}px">${l.p.t.year}</tspan></text></a>`;
    }
    for (const p of pts) {
      const style = col ? (p.t.core ? ` style="fill:${col}"` : ` style="stroke:${col}"`) : "";
      s += `<a href="${esc(href(p.t.id))}" aria-label="${esc(p.t.name)}, ${p.t.year}"><title>${esc(p.t.name)} (${p.t.year})</title>` +
        (p.t.core ? `<circle class="dot" cx="${p.cx}" cy="${axisY}" r="${r}"${style}/>` : `<circle class="ring" cx="${p.cx}" cy="${axisY}" r="${r - 1}"${style}/>`) + `</a>`;
    }
    for (const q of rplaced) {
      const cy = ry + q.lv * (2 * d + 4), cx = q.cx, v = q.v;
      s += `<a href="${esc(href(v.id))}" aria-label="Cochrane review, ${v.year}: ${esc(v.title)}"><title>Cochrane review (${v.year}): ${esc(v.title)}</title><path class="dia" d="M${cx} ${cy - d}L${cx + d} ${cy}L${cx} ${cy + d}L${cx - d} ${cy}Z"${col ? ` style="stroke:${col}"` : ""}/></a>`;
    }
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = s;
  }

  // Every topic at once: one dot per trial, coloured by topic, stacked by year.
  function drawAll(box, D) {
    const svg = box.querySelector("svg");
    const secById = Object.fromEntries(D.sections.map((s) => [s.id, s]));
    const trials = [...D.trials].sort((a, b) => a.year - b.year || b.core - a.core);
    const W = box.clientWidth;
    if (!W) return;
    const small = W < 520;
    const H = small ? 170 : 210;
    if (box.style.height !== H + "px") box.style.height = H + "px";
    const L = 6, R = 10, base = H - 26, Wi = W - L - R, split = 0.16;
    // the years before 2000 hold only two trials, so they get a compressed stretch of the axis
    const x = (y) => (y < 2000 ? L + ((y - 1970) / 30) * split * Wi : L + split * Wi + ((y - 2000) / 26.5) * (1 - split) * Wi);
    let r, gap, pos;
    for (r = small ? 7 : 9; r >= 4; r--) {
      gap = r > 6 ? 3 : 2;
      const placed = [];
      pos = trials.map((t) => {
        const cx = x(t.year);
        let level = 0;
        while (placed.some((p) => p.level === level && Math.abs(p.cx - cx) < 2 * r + gap)) level++;
        const p = { t, cx, cy: base - r - 3 - level * (2 * r + gap), level };
        placed.push(p);
        return p;
      });
      if (Math.min(...pos.map((p) => p.cy - r)) >= 8) break;
    }
    const ticks = small ? [1970, 2000, 2010, 2020] : [1970, 1980, 2000, 2005, 2010, 2015, 2020, 2025];
    let s = `<line class="ax" x1="${L}" x2="${W - R}" y1="${base}" y2="${base}"/>`;
    const bx = L + split * Wi - 9;
    s += `<path class="ax" d="M${bx - 4} ${base + 5} l6 -10 M${bx + 2} ${base + 5} l6 -10" fill="none"/>`;
    for (const y of ticks) {
      const xx = x(y);
      s += `<line class="ax" x1="${xx}" x2="${xx}" y1="${base}" y2="${base + 5}"/><text class="tick" x="${xx}" y="${base + 20}" text-anchor="${y === 1970 ? "start" : "middle"}">${y}</text>`;
    }
    for (const p of pos) {
      const sec = secById[p.t.section];
      const c = lighten(css(sec.colour), dark() ? 0.1 : 0.35);
      s += `<a href="${root}topics/${p.t.section}.html#${p.t.id}" aria-label="${esc(p.t.name)}, ${p.t.year}, ${esc(sec.name)}"><title>${esc(p.t.name)} (${p.t.year}) · ${esc(sec.name)}</title>` +
        (p.t.core ? `<circle class="dot" cx="${p.cx}" cy="${p.cy}" r="${r}" style="fill:${c}"/>` : `<circle class="ring" cx="${p.cx}" cy="${p.cy}" r="${r - 1}" style="stroke:${c}"/>`) + `</a>`;
    }
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = s;
  }

  const redrawOnScheme = (fn) => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) mq.addEventListener("change", fn); else if (mq.addListener) mq.addListener(fn);
  };

  // Topic page
  const box = document.getElementById("topic-timeline");
  const tlData = document.getElementById("tl-data");
  if (box && tlData) {
    const data = JSON.parse(tlData.textContent);
    const draw = () => drawTopic(box, data);
    new ResizeObserver(draw).observe(box);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
  }

  // Home page: every trial, or one topic at a time
  const hbox = document.getElementById("home-timeline");
  if (hbox && D) {
    const secById = Object.fromEntries(D.sections.map((s) => [s.id, s]));
    const chips = [...document.querySelectorAll(".tl-chip")];
    const key = document.getElementById("home-key");
    let topic = "all";
    try { const saved = localStorage.getItem("lt-home-topic"); if (saved && (saved === "all" || secById[saved])) topic = saved; } catch (e) {}
    const draw = () => {
      chips.forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.topic === topic)));
      if (topic === "all") {
        drawAll(hbox, D);
        key.innerHTML = `<span>Each dot is a trial, by year of publication. Tap one to open it.</span><span><i class="k-dot"></i>Must-know</span><span><i class="k-ring"></i>Further reading</span>`;
        return;
      }
      const sec = secById[topic];
      const data = {
        trials: D.trials.filter((t) => t.section === topic).map((t) => ({ ...t, label: t.short || t.name })),
        reviews: D.reviews.filter((v) => v.section === topic),
      };
      drawTopic(hbox, data, {
        href: (id) => `${root}topics/${topic}.html#${id}`,
        colour: lighten(css(sec.colour), dark() ? 0.15 : 0.5),
      });
      key.innerHTML = `<span><i class="k-dot"></i>Must-know trial</span><span><i class="k-ring"></i>Further reading</span>` +
        (data.reviews.length ? `<span><i class="k-dia"></i>Cochrane review</span>` : "") +
        `<a class="tl-open" href="${root}topics/${topic}.html">Open ${esc(sec.name)} →</a>`;
    };
    chips.forEach((c) => c.addEventListener("click", () => {
      topic = c.dataset.topic;
      try { localStorage.setItem("lt-home-topic", topic); } catch (e) {}
      draw();
    }));
    new ResizeObserver(draw).observe(hbox);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
    redrawOnScheme(draw);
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
