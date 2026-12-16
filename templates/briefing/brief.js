/* For PDX briefing player (PhoenixDX internal).

   A narrated, chaptered handover that lives inside the prototype, so a consultant
   who has never seen the project can watch it once and run the demo. It reads its
   script from the JSON element with id dc-briefing-data, written by
   embed_briefing.py. When recorded narration is embedded (one MP3 per sentence plus
   word timings) the recording is the clock, so picture, voice and captions cannot
   drift at any speed. Sentences without a recording run on estimated timings (about
   165 words a minute), so the briefing also works silently with captions. There is no
   browser speech: a robotic voice is worse than none (DESIGN.md bar 15).

   Pictures (visual.kind): title, bullets, screen, roles, timeline, traps, process,
   jargon, kpi, steps. Every item carries the sentence it appears on (data-s); the item
   being talked about is lit (dcb-now), so the eye follows the voice. On a screen, the
   camera moves to the pin being talked about and lights it, holds on a pin named by the
   last sentence and pulls back in the pause before the next chapter. A steps picture is
   one demo part: what to click and what to say, step by step, beside the screen each
   step happens on, the camera on the element that step points at.

   Classic script: no modules, no network, no web fonts. One global: window.DCBrief.
   Draws a small "For PDX" launcher bottom-left only when briefing data is present,
   and never while the URL carries shot=1 or the page is in screenshot mode. */
(function () {
  "use strict";
  if (window.DCBrief) return;
  var api = { present: false, version: "2" };
  window.DCBrief = api;

  const WPM = 165, GAP = 0.45, CH_GAP = 0.9, MIN_SPEAK = 1.4;
  const RATES = [0.75, 1, 1.25, 1.5, 2];
  const KIND_LABEL = { title: "Title", bullets: "Points", screen: "Screen", roles: "Roles", timeline: "Timeline",
    traps: "Traps", process: "Process", jargon: "Words", kpi: "Numbers", steps: "Steps" };
  let D = null, CH = [], LINES = [], TOTAL = 0, CLIPS = 0;
  const S = { open: false, t: 0, playing: false, rate: 1, cc: true, voice: false, tab: "chapters",
    scene: -1, line: -1, word: -2, last: 0, raf: 0, iv: 0, au: null, auKey: null, urls: {},
    cover: true, ended: false, side: true, sheet: false, keys: false, saved: 0, find: "", announced: -1 };
  let el = null, launcher = null, returnFocus = null, ro = null;

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (sel) => (el ? el.querySelector(sel) : null);
  const fmt = (s) => { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  const toks = (txt) => String(txt).trim().split(/\s+/).filter(Boolean);
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const narrowScreen = () => window.innerWidth <= 1100;   // matches the sheet breakpoint in brief.css
  const minutes = (s) => { const m = Math.round(s / 60); return s < 60 ? "under a minute" : "about " + m + " minute" + (m === 1 ? "" : "s"); };

  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn, { once: true });
    else fn();
  }

  function readData() {
    const node = document.getElementById("dc-briefing-data");
    if (!node) return null;
    const txt = (node.textContent || "").trim();
    if (!txt || txt === "null") return null;
    let d;
    try { d = JSON.parse(txt); } catch (e) { console.warn("For PDX briefing: the embedded data is not valid JSON.", e); return null; }
    return d && Array.isArray(d.chapters) && d.chapters.length ? d : null;
  }

  function init() {
    D = readData();
    if (!D) return;
    buildTimeline();
    if (!LINES.length) return;
    api.present = true;
    api.open = open; api.close = close; api.play = play; api.pause = pause; api.toggle = toggle;
    api.seek = (t) => seek(+t || 0); api.chapter = goChapter; api.state = state;
    api.chapters = () => CH.map((c) => ({ id: c.id, title: c.title, kind: kindOf(c), start: c.start, end: c.end,
      lines: c.lines.map((L) => ({ key: L.key, start: L.start, speak: L.speak, voiced: !!L.a })) }));
    api.links = links; api.goLive = goLive;
    api.launcherClear = () => launcherClearNow();
    api.launcherMode = () => (!launcher || !launcher.isConnected ? "none" : launcher.classList.contains("dcb-edge") ? "edge tab" : launcher.classList.contains("dcb-tab") ? "labelled tab" :
      launcher.classList.contains("dcb-mini") ? "badge" : "pill") + (launcher && launcher.style.bottom ? " raised" : "");
    S.saved = loadPos();
    syncLauncher();
    window.addEventListener("hashchange", onLocation);
    window.addEventListener("popstate", onLocation);
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("resize", () => { if (S.open) layout(); placeLauncherSoon(); });
    if (window.MutationObserver) new MutationObserver(syncLauncher).observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  }

  /* ---------------------------------------------------------------- timeline */
  function estTimes(words, speak) {
    const w = words.map((t) => t.length + 2 + (/[.,;:!?]$/.test(t) ? 3 : 0));
    const sum = w.reduce((a, b) => a + b, 0) || 1;
    let acc = 0;
    return words.map((t, i) => { const at = acc / sum * speak; acc += w[i]; return +at.toFixed(3); });
  }
  /* A picture used more than once is embedded once, in D.images, and named "@<n>" where it is used. */
  function shareImages(o) {
    const pool = D.images && typeof D.images === "object" ? D.images : null;
    if (!pool) return;
    if (Array.isArray(o)) o.forEach(shareImages);
    else if (o && typeof o === "object") Object.keys(o).forEach((k) => {
      if (k === "image" && typeof o[k] === "string" && o[k].charAt(0) === "@") o[k] = pool[o[k].slice(1)] || "";
      else shareImages(o[k]);
    });
  }
  function buildTimeline() {
    shareImages(D.chapters);
    const audio = D.audio && typeof D.audio === "object" ? D.audio : {};
    let t = 0;
    CH = []; LINES = []; CLIPS = 0;
    D.chapters.forEach((c, ci) => {
      const say = Array.isArray(c.say) ? c.say.filter((s) => typeof s === "string" && s.trim()) : [];
      if (!say.length) return;
      const part = c.part && typeof c.part === "object" && c.part.n > 0 ? c.part : null;
      const ch = { id: String(c.id || "c" + (ci + 1)), title: String(c.title || ""), say: say, visual: c.visual || null, part: part, start: t, lines: [], i: CH.length };
      say.forEach((txt, si) => {
        const key = ch.id + "-" + si;
        const a = audio[key];
        const A = a && typeof a.b === "string" && a.b && +a.d > 0 ? a : null;
        const words = toks(txt);
        const speak = A ? +A.d : Math.max(MIN_SPEAK, words.length * 60 / WPM);
        const times = A && Array.isArray(A.t) && A.t.length === words.length ? A.t.map(Number) : estTimes(words, speak);
        const L = { ci: ch.i, si: si, key: key, txt: txt, words: words, times: times, speak: speak, start: t, end: t + speak + GAP, a: A, n: LINES.length, sp: null };
        ch.lines.push(L); LINES.push(L);
        if (A) CLIPS++;
        t = L.end;
      });
      t += CH_GAP; ch.end = t;
      CH.push(ch);
    });
    TOTAL = t;
    S.voice = CLIPS > 0;
  }
  function lineAt(t) {
    let lo = 0, hi = LINES.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (LINES[mid].start <= t) lo = mid; else hi = mid - 1; }
    return LINES[lo];
  }
  function kindLabel(ch) { return ch.part ? "Part " + ch.part.n : KIND_LABEL[kindOf(ch)] || ""; }
  function kindOf(ch) { return ch.visual && typeof ch.visual === "object" && V[ch.visual.kind] ? ch.visual.kind : "bullets"; }
  function links() {
    const out = [];
    const walk = (o) => {
      if (Array.isArray(o)) o.forEach(walk);
      else if (o && typeof o === "object") Object.keys(o).forEach((k) => { if (k === "hash" && typeof o[k] === "string") out.push(o[k]); else walk(o[k]); });
    };
    CH.forEach((c) => walk(c.visual));
    return out;
  }

  /* ---------------------------------------------------------------- resume (per viewer, a convenience only) */
  function posKey() { return "dcb-pos:" + (D && D.title || ""); }
  function loadPos() {
    try { const v = parseFloat(window.localStorage.getItem(posKey())); return isFinite(v) && v > 3 && v < TOTAL - 3 ? v : 0; }
    catch (e) { return 0; }   // storage blocked (private window): the briefing simply starts at the top
  }
  function savePos() {
    try {
      if (S.t > 3 && S.t < TOTAL - 3) window.localStorage.setItem(posKey(), S.t.toFixed(1));
      else window.localStorage.removeItem(posKey());
    } catch (e) { /* storage blocked: resume is a convenience only */ }
  }

  /* ---------------------------------------------------------------- voice */
  function clipUrl(L) {
    if (S.urls[L.key]) return S.urls[L.key];
    let url;
    try {
      const bin = atob(L.a.b), bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      url = URL.createObjectURL(new Blob([bytes], { type: "audio/mpeg" }));
    } catch (e) {
      url = "data:audio/mpeg;base64," + L.a.b;
    }
    return (S.urls[L.key] = url);
  }
  function audioEl() {
    if (!S.au) { S.au = new Audio(); S.au.preload = "auto"; }
    return S.au;
  }
  function voiceAt(L, into) {
    if (!S.voice || !L.a) return;
    const au = audioEl();
    if (S.auKey !== L.key) { au.src = clipUrl(L); S.auKey = L.key; }
    if (into >= L.a.d - 0.05) { au.pause(); return; }
    try { au.currentTime = Math.max(0, into); } catch (e) { /* not seekable yet: plays from the start of the sentence */ }
    S.auCT = -1; S.auMoved = performance.now();
    au.playbackRate = S.rate;
    const p = au.play();
    if (p && p.catch) p.catch((e) => { if (!S.warned) { S.warned = true; console.warn("For PDX briefing: the voice could not play, captions carry on.", e); } });
  }
  function stopVoice() { if (S.au) S.au.pause(); }


  /* ---------------------------------------------------------------- clock */
  function step(now) {
    if (!S.open) return;
    if (S.playing) {
      const L = lineAt(S.t), au = S.au;
      let t;
      if (S.voice && L.a && au && S.auKey === L.key && !au.paused && !au.ended) {
        // The recording is the clock, unless it has stalled (still loading, or a decoder
        // that never starts): after 1.2 s without progress the frame clock takes over.
        if (au.currentTime !== S.auCT) { S.auCT = au.currentTime; S.auMoved = now; }
        if (now - S.auMoved > 1200) { au.pause(); t = S.t + Math.min(0.25, Math.max(0, now - S.last) / 1000) * S.rate; }
        else t = Math.max(S.t, L.start + au.currentTime);
      } else t = S.t + Math.min(0.25, Math.max(0, now - S.last) / 1000) * S.rate;
      const L2 = lineAt(t);
      if (S.voice && L2.a && S.auKey !== L2.key && t - L2.start < L2.a.d - 0.05) voiceAt(L2, t - L2.start);
      S.t = Math.min(t, TOTAL);
      if (S.t >= TOTAL) { S.playing = false; S.ended = true; stopVoice(); savePos(); controls(); }
      if (now - (S.savedAt || 0) > 2000) { S.savedAt = now; savePos(); }
    }
    S.last = now;
    paint(false);
  }
  function tick(now) { if (!S.open) { S.raf = 0; return; } step(now); S.raf = requestAnimationFrame(tick); }
  function play() {
    if (!S.open) open();
    if (S.t >= TOTAL - 0.05) S.t = 0;
    S.playing = true; S.cover = false; S.ended = false; S.last = performance.now();
    const L = lineAt(S.t); voiceAt(L, S.t - L.start);
    controls();
  }
  function pause() { S.playing = false; stopVoice(); savePos(); controls(); paint(false); }
  function toggle() { S.playing ? pause() : play(); }
  function seek(t) {
    S.t = Math.max(0, Math.min(TOTAL - 0.01, t));
    S.cover = false; S.ended = false;
    const L = lineAt(S.t);
    if (S.playing) voiceAt(L, S.t - L.start); else stopVoice();
    S.last = performance.now();
    paint(true); controls();
  }
  function goChapter(i) { seek(CH[Math.max(0, Math.min(CH.length - 1, i | 0))].start); }
  function goLine(n) { seek(LINES[Math.max(0, Math.min(LINES.length - 1, n | 0))].start); }
  function setRate(r) { S.rate = r; if (S.au) S.au.playbackRate = r; controls(); }
  function nudgeRate(d) { const i = RATES.indexOf(S.rate); setRate(RATES[Math.max(0, Math.min(RATES.length - 1, (i < 0 ? 1 : i) + d))]); }
  function setVoice(on) {
    S.voice = !!on && CLIPS > 0;
    if (!S.voice) stopVoice(); else if (S.playing) { const L = lineAt(S.t); S.auKey = null; voiceAt(L, S.t - L.start); }
    controls();
  }

  /* ---------------------------------------------------------------- pictures */
  const ICONS = {
    truck: '<path d="M2.5 6.5h11v9h-11zM13.5 9.5h4l3 3v3h-7z"/><circle cx="6.5" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/>',
    box: '<path d="M3 7.5L12 3l9 4.5v9L12 21l-9-4.5z"/><path d="M3 7.5L12 12l9-4.5M12 12v9"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.3c2 .8 3.5 2.8 3.5 5.7"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/>',
    alert: '<path d="M12 3.5l9.5 17h-19z"/><path d="M12 10v4.5M12 17.5h.01"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
    phone: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
    chart: '<path d="M4 20V11M10 20V5M16 20v-6M2.5 20.5h19"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    doc: '<path d="M6 2.5h8l4 4v15H6z"/><path d="M14 2.5v4h4M9 12h6M9 16h6"/>',
    pin: '<path d="M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    bell: '<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    camera: '<path d="M3 7.5h4l2-3h6l2 3h4V19H3z"/><circle cx="12" cy="13" r="3.5"/>',
    calendar: '<rect x="3" y="4.5" width="18" height="16" rx="2"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4"/>',
    flag: '<path d="M5 21V4h11l-2 4 2 4H5"/>',
    bolt: '<path d="M13 2.5L4.5 14h7l-1 7.5L19 10h-7z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    route: '<circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M8.5 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.5"/>',
    star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
    list: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    monitor: '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    chat: '<path d="M4 5h16v11H9l-5 4z"/>',
    speaker: '<path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r=".6"/>',
    lock: '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
    building: '<path d="M4 21V3h10v18M14 8h6v13M8 7h2M8 11h2M8 15h2M2 21h20"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    cog: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5h.01"/>',
  };
  const ico = (n, cls) => (ICONS[n] ? '<svg class="' + (cls || "dcb-ico") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + ICONS[n] + "</svg>" : "");
  const initials = (name) => String(name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
  const AVATAR = ["#051327", "#2B62C4", "#B0161C", "#3F4F67", "#1D4F91", "#7A0F14"];
  const cols = (c, n, max) => Math.max(1, Math.min(+c > 0 ? +c : max, Math.max(1, n)));
  const tone = (x) => (x && x.tone === "hi" ? " dcb-hi" : x && x.tone === "warn" ? " dcb-warn" : "");

  function atOf(item, i, count, nSay) {
    if (item && typeof item === "object" && Number.isInteger(item.at)) return Math.max(0, Math.min(nSay - 1, item.at));
    if (nSay <= 1) return 0;
    return Math.min(nSay - 1, 1 + Math.floor(i * (nSay - 1) / Math.max(1, count)));
  }
  /* A demo chapter (one naming a presenter-script part) says which part it is, how long it
     runs and who is signed in, from the presenter script and the prototype's own people. */
  function partKicker(p) {
    return "Demo part " + p.n + " of " + p.of + (p.minutes > 0 ? ", " + p.minutes + " minute" + (p.minutes === 1 ? "" : "s") : "");
  }
  const roleOf = (h) => { const m = /[?&]role=([\w-]+)/.exec(String(h || "")); return m ? m[1] : ""; };
  /* Who is signed in, step by step: the roles in the chapter's own deep links, in order (the
     part's role when no step names one), each as the prototype's person (D.people, filled by
     embed_briefing.py from its ROLES). A part that changes person mid-way says so. */
  function signedIn(ch, d) {
    const p = ch.part;
    if (!p) return [];
    const people = D.people && typeof D.people === "object" ? D.people : {};
    const ids = [];
    const add = (r) => { if (r && ids.indexOf(r) < 0) ids.push(r); };
    (Array.isArray(d.items) ? d.items : []).forEach((x) => add(roleOf(x && x.hash)));
    add(roleOf(d.hash));
    if (!ids.length && p.roleId) ids.push(p.roleId);
    const out = ids.map((id) => { const q = people[id] || {}; return { id: id, persona: q.persona || "", role: q.name || "", initials: q.initials || "", av: q.av || "", avText: q.avText || "" }; })
      .filter((x) => x.persona || x.role);
    if (!out.length && (p.persona || p.role)) out.push({ id: p.roleId || "", persona: p.persona || "", role: p.role || "", initials: "", av: "", avText: "" });
    return out;
  }
  /* One pill per person, in the order the steps meet them. The person signed in for the step being
     talked about reads in full ("As Team Lead 1, the Team Lead"); the others show as their avatar, with
     their names kept for screen readers, so a part that changes person says so without crowding
     the heading. */
  function asChip(list) {
    if (!list.length) return "";
    const colour = (c, fb) => (/^#[0-9a-f]{3,8}$/i.test(String(c || "")) ? c : fb);
    const one = (x, i) => '<span class="dcb-asp' + (i ? "" : " dcb-now") + '" data-role="' + esc(x.id) + '">' +
      (x.initials ? '<i class="dcb-asav" aria-hidden="true" style="background:' + colour(x.av, "#1D4F91") + ";color:" + colour(x.avText, "#fff") + '">' + esc(x.initials) + "</i>" : ico("user")) +
      '<span class="dcb-asn">' + esc("As " + (x.persona ? x.persona + (x.role ? ", the " + x.role : "") : x.role)) + "</span></span>";
    return '<span class="dcb-as' + (list.length > 1 ? " dcb-as-many" : "") + '" data-roles="' + esc(list.map((x) => x.id).join(",")) + '">' +
      list.map((x, i) => (i ? '<i class="dcb-asto" aria-hidden="true">' + ico("arrow") + "</i>" : "") + one(x, i)).join("") + "</span>";
  }
  /* A chip that changes person keeps its widest width, so the heading beside it never re-wraps. */
  function sizeChip(scene) {
    scene.querySelectorAll(".dcb-as-many").forEach((chip) => {
      chip.style.minWidth = "";
      const segs = chip.querySelectorAll(".dcb-asp"), was = Array.prototype.map.call(segs, (g) => g.classList.contains("dcb-now"));
      let w = 0;
      segs.forEach((g, i) => { segs.forEach((h, k) => h.classList.toggle("dcb-now", k === i)); w = Math.max(w, chip.getBoundingClientRect().width); });
      segs.forEach((g, i) => g.classList.toggle("dcb-now", was[i]));
      chip.style.minWidth = Math.ceil(w) + "px";
    });
  }
  function head(ch, d) {
    const p = ch.part;
    const as = asChip(signedIn(ch, d));
    return '<div class="dcb-head' + (as ? " dcb-head-as" : "") + '"><div class="dcb-k">' + esc(d.kicker || (p ? partKicker(p) : "Chapter " + (ch.i + 1) + " of " + CH.length)) +
      "</div><h3>" + esc(d.heading || ch.title) + "</h3>" + as + '<i class="dcb-rule" aria-hidden="true"></i></div>';
  }
  function body(inner, note, n) {
    return '<div class="dcb-body"><div class="dcb-mid">' + inner + "</div>" +
      (note ? '<div class="dcb-note" data-s="' + Math.max(0, n - 1) + '">' + ico("info") + "<span>" + esc(note) + "</span></div>" : "") + "</div>";
  }
  /* The poster art: drawn rings around a core that carries the PhoenixDX mark (embedded
     by embed_briefing.py from templates/brd/assets), or a plain red core without it. */
  function art() {
    const icon = D.brand && typeof D.brand.icon === "string" && /^data:image\/(png|jpeg|webp);base64,/.test(D.brand.icon) ? D.brand.icon : "";
    const core = icon
      ? '<circle class="dcb-core dcb-core-m" cx="300" cy="200" r="38"/><circle class="dcb-core-r" cx="300" cy="200" r="46" pathLength="100"/>' +
        '<image class="dcb-mark" href="' + esc(icon) + '" x="276" y="179" width="48" height="42" preserveAspectRatio="xMidYMid meet"/>'
      : '<circle class="dcb-core" cx="300" cy="200" r="20"/>';
    return '<div class="dcb-artbox" aria-hidden="true"><svg class="dcb-art" viewBox="0 0 400 400" focusable="false">' +
      [182, 146, 110, 74].map((r, i) => '<circle class="dcb-arc dcb-arc' + i + '" cx="300" cy="200" r="' + r + '" pathLength="100"/>').join("") +
      '<circle class="dcb-orbit" cx="300" cy="200" r="110" pathLength="100"/>' + core + "</svg></div>";
  }
  function demoDay() {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(D.demoDate || ""));
    if (!m) return "";
    const d = new Date(+m[1], +m[2] - 1, +m[3]);
    return isNaN(d) ? "" : "Demo " + d.toLocaleDateString("en-AU", { weekday: "long", day: "numeric", month: "long" });
  }
  /* The cover's call to action sits in the title column, below the heading, so it can
     never be drawn over the title at any size. Shown only until the first play. */
  function cta() {
    const meta = CH.length + " chapters, " + minutes(TOTAL) + (CLIPS ? ", narrated" : ", captions only");
    return '<div class="dcb-cta dcb-cover-in"><button type="button" class="dcb-big" data-act="play" aria-label="Play the briefing">' + ICON.bigplay + "</button>" +
      '<span class="dcb-cta-t"><b class="dcb-cover-t">Play the briefing</b><span class="dcb-cover-m">' + esc(meta) + "</span></span>" +
      (S.saved ? '<button type="button" class="dcb-resume" data-act="resume">' + ICON.restart + "Resume at " + fmt(S.saved) + "</button>" : "") +
      "</div>";
  }
  function goBtn(hash, label, cls) {
    return hash ? '<button type="button" class="' + (cls || "dcb-open") + '" data-go="' + esc(hash) + '" title="' + esc(hash) + '">' + esc(label || "Open") + ico("arrow") + "</button>" : "";
  }
  function numHtml(x) {
    const v = typeof x.value === "number" ? x.value : parseFloat(x.value);
    const dec = typeof x.decimals === "number" ? x.decimals : (String(x.value).split(".")[1] || "").length;
    const shown = isFinite(v) ? v.toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : esc(x.value);
    return '<div class="dcb-kv">' + (x.prefix ? "<small>" + esc(x.prefix) + "</small>" : "") +
      (isFinite(v) ? '<b data-n="' + v + '" data-dec="' + dec + '">' + shown + "</b>" : "<b>" + shown + "</b>") +
      (x.suffix ? "<small>" + esc(x.suffix) + "</small>" : "") + "</div>";
  }
  function spark(pts) {
    const v = (pts || []).map(Number).filter(isFinite);
    if (v.length < 2) return "";
    const lo = Math.min.apply(null, v), hi = Math.max.apply(null, v), span = hi - lo || 1;
    const p = v.map((y, i) => (i * 100 / (v.length - 1)).toFixed(1) + "," + (28 - (y - lo) / span * 24).toFixed(1)).join(" ");
    return '<svg class="dcb-spark" viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true" focusable="false"><polyline pathLength="1" points="' + p + '"/></svg>';
  }

  /* A captured screen in a browser frame. A pin is a point (x, y: its centre, in per cent of
     the picture) and, when its selector was measured at capture, the element's size (w, h);
     the camera frames that box. A steps chapter may show several pictures (layers), one per
     step that has its own; the one being talked about shows. */
  const pc = (v) => Math.max(0, Math.min(100, +v || 0));
  /* "until": the last sentence an item stays lit for (a step, a pin), so one element can carry
     two sentences and the camera stays on it. */
  const untilOf = (x, s, nSay) => (x && Number.isInteger(x.until) && x.until > s ? Math.min(nSay - 1, x.until) : s);
  const uAttr = (u, s) => (u > s ? '" data-u="' + u : "");
  /* the words near a pin (measured at capture), as "x,y,w,h;..." in per cent: its badge avoids them */
  const nearAttr = (near) => (Array.isArray(near) && near.length ? '" data-near="' + near.filter((r) => Array.isArray(r) && r.length === 4 && r.every(isFinite))
    .map((r) => r.map((v) => (+v).toFixed(2)).join(",")).join(";") : "");
  function pinHtml(p, i, s, label, u) {
    const x = pc(p.x), y = pc(p.y), w = Math.min(100, Math.max(0, +p.w || 0)), h = Math.min(100, Math.max(0, +p.h || 0)), box = w > 0 && h > 0;
    const bx = box ? [x - w / 2, y - h / 2, x + w / 2, y + h / 2] : [x - 8, y - 11, x + 8, y + 11];
    return '<span class="dcb-pin dcb-it' + (box ? " dcb-boxpin" : "") + '" aria-hidden="true" data-i="' + i + nearAttr(p.near) + '" data-box="' + bx.map((v) => v.toFixed(2)).join(",") +
      '" style="left:' + (box ? pc(bx[0]) : x) + "%;top:" + (box ? pc(bx[1]) : y) + '%" data-s="' + s + uAttr(u || s, s) + '"><span><i>' + (i + 1) + "</i>" + (label ? '<em class="dcb-pin-l">' + esc(label) + "</em>" : "") + "</span></span>";
  }
  /* A handset on a wide stage gets a close up: the lit element at a readable size above the steps,
     joined to the phone by a soft funnel. Hidden (display none) until sizeShots finds room for it. */
  function lensHtml(layers) {
    return '<div class="dcb-lens" aria-hidden="true"><div class="dcb-lens-k"><span class="dcb-lens-n"></span>' + ico("search") + "<span>Close up</span></div>" +
      '<div class="dcb-lens-win"><div class="dcb-lens-clip"><div class="dcb-lens-pic">' + layers.map((L, k) => '<img alt="" data-l="' + k + '"' + (k ? "" : ' class="dcb-act"') + ' src="' + esc(L.img) + '">').join("") +
      '</div></div><i class="dcb-lens-ring"></i></div></div><svg class="dcb-lens-fun" aria-hidden="true" focusable="false"><polygon points="0,0 0,0 0,0 0,0"/></svg>';
  }
  function shotPanel(layers, alt, phone) {
    const many = layers.length > 1;
    return '<div class="dcb-shotbox' + (phone ? " dcb-phone" : "") + '" data-s="0"><div class="dcb-shot"><div class="dcb-chrome" aria-hidden="true"><i></i><i></i><i></i><span class="dcb-url">' + esc(layers[0].hash || "") + "</span></div>" +
      '<div class="dcb-shotimg">' + layers.map((L, k) => '<div class="dcb-kb' + (L.pins.length ? " dcb-campic" : "") + (many ? " dcb-layer" + (k ? "" : " dcb-act") : "") +
        '" data-l="' + k + '" data-hash="' + esc(L.hash || "") + '"><img alt="' + esc(L.alt || alt) + '" src="' + esc(L.img) + '">' +
        (L.pins.length ? '<i class="dcb-spot" aria-hidden="true"></i>' + L.pins.join("") : "") + "</div>").join("") + "</div></div></div>";
  }

  const V = {
    title(ch, d, n) {
      const chips = Array.isArray(d.chips) ? d.chips : [];
      const first = ch.i === 0;
      const meta = first ? CH.length + " chapters, " + minutes(TOTAL) + (CLIPS ? ", narrated" : ", captions only") : "";
      // whose briefing this is: the customer, the app and the demo day, from project.json
      const plate = first && (D.customer || D.app) ? '<div class="dcb-for" data-s="0">' + (D.customer ? "<b>" + esc(D.customer) + "</b>" : "") +
        (D.app ? "<span>" + esc(D.app) + "</span>" : "") + (demoDay() ? "<span>" + esc(demoDay()) + "</span>" : "") + "</div>" : "";
      return art() + '<div class="dcb-title"><div class="dcb-title-in">' +
        '<div class="dcb-k" data-s="0">' + esc(d.kicker || "PhoenixDX internal briefing") + "</div>" +
        '<h2 data-s="0">' + esc(d.heading || ch.title) + "</h2>" +
        (d.sub ? '<p data-s="0">' + esc(d.sub) + "</p>" : "") + plate +
        (chips.length ? '<div class="dcb-chips" data-s="' + Math.min(1, n - 1) + '">' + chips.map((c) => "<span>" + esc(c) + "</span>").join("") + "</div>" : "") +
        (meta ? '<div class="dcb-meta" data-s="0">' + ico("clock") + "<span>" + esc(meta) + "</span></div>" : "") +
        (first ? cta() : "") + "</div></div>";
    },
    bullets(ch, d, n) {
      const items = (Array.isArray(d.items) ? d.items : []).map((x) => (typeof x === "string" ? { text: x } : x || {}));
      const layout = d.layout || (items.some((x) => x.label) ? "rows" : "checks");
      const s = (x, i) => '" data-s="' + atOf(x, i, items.length, n) + '">';
      let inner;
      if (layout === "cards") {
        // a few cards get a tile each (the icon, or the card's number); a card with a hash
        // carries a "where it shows" chip that opens its scene
        const few = items.length <= 3;
        inner = '<div class="dcb-cards" style="--dcb-cols:' + cols(d.cols, items.length, 3) + '">' + items.map((x, i) =>
          '<div class="dcb-card dcb-it' + tone(x) + s(x, i) + (x.icon ? '<span class="dcb-tile">' + ico(x.icon) + "</span>" : few ? '<span class="dcb-tile dcb-tile-n">' + (i + 1) + "</span>" : "") +
          "<b>" + esc(x.label || x.text) + "</b>" + (x.label && x.text ? "<p>" + esc(x.text) + "</p>" : "") +
          (x.hash ? '<span class="dcb-card-f">' + goBtn(x.hash, x.where || "Where it shows", "dcb-see") + "</span>" : "") + "</div>").join("") + "</div>";
      } else if (layout === "rows") {
        inner = '<div class="dcb-rows">' + items.map((x, i) =>
          '<div class="dcb-row dcb-it' + tone(x) + (x.label ? "" : " dcb-solo") + s(x, i) +
          (x.label ? "<b>" + (x.icon ? ico(x.icon) : "") + "<span>" + esc(x.label) + "</span></b>" : "") + "<p>" + esc(x.text || "") + "</p>" +
          (x.flag ? '<em class="dcb-flag">' + ico(x.tone === "warn" ? "lock" : "flag") + esc(x.flag) + "</em>" : "") + "</div>").join("") + "</div>";
      } else {
        inner = '<ul class="dcb-checks">' + items.map((x, i) =>
          '<li class="dcb-it' + tone(x) + s(x, i) + '<i class="dcb-tick">' + ico(x.icon || "check") + "</i><div><b>" + esc(x.label || x.text) + "</b>" +
          (x.label && x.text ? "<span>" + esc(x.text) + "</span>" : "") + "</div></li>").join("") + "</ul>";
      }
      return head(ch, d) + body(inner, d.note, n);
    },
    roles(ch, d, n) {
      const roles = (Array.isArray(d.roles) ? d.roles : []).filter((r) => r && r.name);
      // persona, initials and avatar colour come from the prototype's own people (filled by
      // embed_briefing.py from its ROLES), so the avatars match the person switcher
      const colour = (c, fb) => (/^#[0-9a-f]{3,8}$/i.test(String(c || "")) ? c : fb);
      const av = (r, i) => '<span class="dcb-av" style="background:' + colour(r.av, AVATAR[i % AVATAR.length]) + ";color:" + colour(r.avText, "#fff") + '" aria-hidden="true">' +
        esc(r.initials || initials(String(r.persona || "").replace(/[,(]?\s*fictional\)?/i, "").trim() || r.name)) + "</span>";
      const who = (r) => (r.persona ? "<small>" + esc(r.persona) + (r.fictional && !/fictional/i.test(r.persona) ? '<em class="dcb-fic">fictional</em>' : "") + "</small>" : "");
      let inner;
      if (Array.isArray(d.columns) && d.columns.length) {
        inner = '<table class="dcb-matrix"><thead><tr><th scope="col"><span class="dcb-sr">Role</span></th>' + d.columns.map((c) => '<th scope="col">' + esc(c) + "</th>").join("") + "</tr></thead><tbody>" +
          roles.map((r, i) => '<tr class="dcb-it" data-s="' + atOf(r, i, roles.length, n) + '"><th scope="row">' + av(r, i) + "<span><b>" + esc(r.name) + "</b>" + who(r) + "</span></th>" +
            d.columns.map((c, k) => { const yes = Array.isArray(r.marks) && !!r.marks[k];
              return '<td class="' + (yes ? "dcb-yes" : "dcb-no") + '">' + (yes ? '<span class="dcb-dot">' + ico("check") + "</span>" : '<span class="dcb-dash"></span>') +
                '<span class="dcb-sr">' + (yes ? "yes" : "no") + "</span></td>"; }).join("") +
            "</tr>").join("") + "</tbody></table>";
      } else {
        inner = '<div class="dcb-roles" style="--dcb-cols:' + cols(d.cols, roles.length, roles.length > 4 ? 3 : 2) + '">' + roles.map((r, i) =>
          '<div class="dcb-role dcb-it" data-s="' + atOf(r, i, roles.length, n) + '"><div class="dcb-role-h">' + av(r, i) + "<span><b>" + esc(r.name) + "</b>" +
          who(r) + "</span></div>" + (r.does ? "<p>" + esc(r.does) + "</p>" : "") +
          (Array.isArray(r.can) && r.can.length ? '<div class="dcb-can">' + r.can.map((c) => "<span>" + esc(c) + "</span>").join("") + "</div>" : "") +
          "</div>").join("") + "</div>";
      }
      return head(ch, d) + body(inner, d.note, n);
    },
    timeline(ch, d, n) {
      const items = (Array.isArray(d.items) ? d.items : []).filter((x) => x && x.title);
      const two = items.length > 6, rows = two ? Math.ceil(items.length / 2) : items.length;
      const when = (x) => (typeof x === "number" ? x + " min" : String(x == null ? "" : x));
      return head(ch, d) + body('<ol class="dcb-tl' + (two ? " dcb-two" : "") + '" style="--dcb-rows:' + rows + '">' + items.map((x, i) =>
        '<li class="dcb-it' + (i === 0 || i === rows ? " dcb-first" : "") + (i === rows - 1 || i === items.length - 1 ? " dcb-last" : "") + '" data-s="' + atOf(x, i, items.length, n) + '"><span class="dcb-when">' + esc(when(x.time)) + "</span><div><b>" + esc(x.title) + "</b>" +
        (x.detail ? "<span>" + esc(x.detail) + "</span>" : "") + "</div>" + (goBtn(x.hash, "Open") || "<i></i>") + "</li>").join("") + "</ol>", d.note, n);
    },
    traps(ch, d, n) {
      const items = (Array.isArray(d.items) ? d.items : []).filter((x) => x && x.if);
      return head(ch, d) + body('<div class="dcb-traps">' + items.map((x, i) =>
        '<div class="dcb-trap dcb-it" data-s="' + atOf(x, i, items.length, n) + '"><div class="dcb-if">' + ico("alert") + "<div><small>If</small>" + esc(x.if) +
        '</div></div><i class="dcb-to" aria-hidden="true">' + ico("arrow") + '</i><div class="dcb-then">' + ico("check") + "<div><small>Then</small>" + esc(x.then) + "</div></div></div>").join("") + "</div>", d.note, n);
    },
    screen(ch, d, n) {
      const pins = (Array.isArray(d.pins) ? d.pins : []).filter((p) => p && p.label);
      const at = (p, i) => atOf(p, i, pins.length, n);
      const go = goBtn(d.hash, d.image ? "Open it in the prototype" : "Open this screen in the prototype", "dcb-golive");
      if (!(d.image && /^data:image\//.test(d.image))) {
        return head(ch, d) + '<div class="dcb-body"><div class="dcb-live" data-s="0">' + ico("monitor", "dcb-ico dcb-live-i") + "<b>" + esc(d.caption || ch.title) + "</b><code>" + esc(d.hash || "") + "</code>" + go +
          (pins.length ? '<ol class="dcb-live-pins">' + pins.map((p, i) => '<li class="dcb-it" data-s="' + at(p, i) + '"><i>' + (i + 1) + "</i>" + esc(p.label) + "</li>").join("") + "</ol>" : "") + "</div></div>";
      }
      const pic = shotPanel([{ img: d.image, hash: d.hash, pins: pins.map((p, i) => pinHtml(p, i, at(p, i), p.label, untilOf(p, at(p, i), n))) }], d.caption || ch.title, d.device === "phone");
      const legend = '<div class="dcb-legend">' + (d.caption ? '<p class="dcb-cap" data-s="0">' + esc(d.caption) + "</p>" : "") +
        (pins.length ? '<ol class="dcb-keyl">' + pins.map((p, i) => '<li class="dcb-it" data-s="' + at(p, i) + '"><i>' + (i + 1) + "</i><span><b>" + esc(p.label) + "</b>" + (p.note ? "<small>" + esc(p.note) + "</small>" : "") + "</span></li>").join("") + "</ol>" : "") +
        (go ? '<div class="dcb-legend-f" data-s="0">' + go + "</div>" : "") + "</div>";
      return head(ch, d) + '<div class="dcb-body"><div class="dcb-screen' + (d.device === "phone" ? " dcb-phonepic" : "") + '">' + pic + (d.device === "phone" ? lensHtml([{ img: d.image }]) : "") + legend + "</div></div>";
    },
    /* One demo part: each step says what to click (do) and what to say (a short quote from the
       presenter script), with a See it button for its scene. With pictures, the screen each
       step happens on sits beside the steps, and the camera frames the element the step
       points at (its pin, measured at capture). A step's own picture shows while it is talked
       about; steps without one use the chapter's. */
    steps(ch, d, n) {
      const items = (Array.isArray(d.items) ? d.items : []).filter((x) => x && typeof x === "object" && (x.do || x.title));
      const at = (x, i) => atOf(x, i, items.length, n);
      const isImg = (v) => typeof v === "string" && /^data:image\//.test(v);
      const layers = [];
      if (isImg(d.image)) layers.push({ img: d.image, hash: d.hash, pins: [] });
      const own0 = layers.length ? 0 : -1;
      const layerOf = items.map((x) => {
        if (!isImg(x.image)) return own0;
        layers.push({ img: x.image, hash: x.hash || d.hash, pins: [], alt: x.title || x.do });
        return layers.length - 1;
      });
      items.forEach((x, i) => {
        const k = layerOf[i];
        const b = Array.isArray(x.box) && x.box.length === 4 ? x.box.map(Number) : null;
        if (k < 0 || !b || !b.every(isFinite)) return;
        layers[k].pins.push(pinHtml({ x: b[0] + b[2] / 2, y: b[1] + b[3] / 2, w: b[2], h: b[3], near: x.near }, i, at(x, i), x.title || "", untilOf(x, at(x, i), n)));
      });
      const doSay = (x) => '<p class="dcb-do"><em>Do</em><span>' + esc(x.do || "") + "</span></p>" +
        (x.say ? '<p class="dcb-sayq"><em>Say</em><q>' + esc(x.say) + "</q></p>" : "");
      const go = (x) => (x.hash ? '<span class="dcb-stgo">' + goBtn(x.hash, "See it", "dcb-see") + "</span>" : "");
      // the step's number plays the briefing from the sentence that talks about it (the whole row does, for a pointer)
      const jump = (x, i) => { const L = ch.lines && ch.lines[at(x, i)]; return L ? '<button type="button" class="dcb-stn" data-jump="' + L.n + '" aria-label="Play from step ' + (i + 1) + ": " + esc(x.title || x.do || "") + '">' + (i + 1) + "</button>" : '<span class="dcb-stn">' + (i + 1) + "</span>"; };
      // the role each step is signed in as (its own link, else the step before it), so the "As ..." chip follows the steps
      let lastRole = roleOf(d.hash);
      const roles = items.map((x) => (lastRole = roleOf(x.hash) || lastRole));
      const li = (x, i, full) => '<li class="dcb-step dcb-it' + (full ? "" : " dcb-step-t") + '" data-s="' + at(x, i) + uAttr(untilOf(x, at(x, i), n), at(x, i)) + '" data-i="' + i + '" data-l="' + layerOf[i] + '" data-role="' + esc(roles[i] || "") + '">' + jump(x, i) +
        '<div class="dcb-stb"><b class="dcb-stt">' + esc(x.title || x.do || "") + "</b>" + (full ? doSay(x) : "") + "</div>" + go(x) + "</li>";
      // no pictures: every step in full, what to click beside what to say
      if (!layers.length) return head(ch, d) + body('<div class="dcb-rail dcb-rail-full"><ol class="dcb-steps">' + items.map((x, i) => li(x, i, true)).join("") + "</ol></div>", d.note, n);
      // with pictures: the screen, the steps by name, and the step being talked about in full
      // (on a phone or an upright tablet: the screen, numbered dots and that step)
      const dots = '<div class="dcb-stdots" aria-hidden="true">' + items.map((x, i) => "<i>" + (i + 1) + "</i>").join("") + "</div>";
      const det = '<div class="dcb-stdet">' + items.map((x, i) => '<div class="dcb-det" data-i="' + i + '"><b class="dcb-stt"><span class="dcb-stn">' + (i + 1) + "</span>" + esc(x.title || x.do || "") + "</b>" + doSay(x) + "</div>").join("") + "</div>";
      return head(ch, d) + '<div class="dcb-body"><div class="dcb-stepsw' + (d.device === "phone" ? " dcb-phonepic" : "") + '">' + shotPanel(layers, d.caption || ch.title, d.device === "phone") + (d.device === "phone" ? lensHtml(layers) : "") +
        '<div class="dcb-mid dcb-rail">' + dots + '<ol class="dcb-steps">' + items.map((x, i) => li(x, i, false)).join("") + "</ol>" + det + "</div></div></div>";
    },
    process(ch, d, n) {
      if (d.today && d.withApp && typeof d.today === "object" && typeof d.withApp === "object") return dayPicture(ch, d, n);
      const steps = (Array.isArray(d.steps) ? d.steps : []).filter((x) => x && x.title);
      const k = steps.length > 6 ? Math.ceil(steps.length / 2) : Math.max(1, steps.length);
      const node = (x, i, extra) => '<div class="dcb-node dcb-it' + tone(x) + (extra || "") + '" style="--o:' + i * 2 + '" data-s="' + atOf(x, i, steps.length, n) + '">' +
        (i % k ? '<i class="dcb-arrow" aria-hidden="true"></i>' : "") +
        '<div class="dcb-node-h"><span class="dcb-node-n">' + (i + 1) + "</span><b>" + esc(x.title) + "</b></div>" +
        (x.detail ? "<p>" + esc(x.detail) + "</p>" : "") +
        // the footer sits at the node's foot, the "who" chip last, so chips line up across the row
        (x.who || x.pain || x.hash || x.illustrative ? '<div class="dcb-node-f">' +
          (x.illustrative ? '<em class="dcb-illu">Illustrative</em>' : "") +
          (x.pain ? '<span class="dcb-pain">' + ico("alert") + "<span>" + esc(x.pain) + "</span></span>" : "") +
          goBtn(x.hash, "See it", "dcb-see") +
          (x.who ? '<span class="dcb-who">' + ico(x.icon || "user") + esc(x.who) + "</span>" : "") + "</div>" : "") + "</div>";
      let inner = "";
      steps.forEach((x, i) => {
        if (i && i % k === 0) inner += '<div class="dcb-wrap" aria-hidden="true" data-s="' + atOf(x, i, steps.length, n) + '" style="--dcb-from:' + ((k - 0.5) / k * 100).toFixed(2) + "%;--dcb-to:" + (50 / k).toFixed(2) + '%"><svg viewBox="0 0 100 10" preserveAspectRatio="none" focusable="false"><path vector-effect="non-scaling-stroke" d="M' + ((k - 0.5) / k * 100).toFixed(2) + ' 0V5H' + (50 / k).toFixed(2) + 'V10"/></svg></div>';
        inner += node(x, i);
      });
      const b = d.branch && typeof d.branch === "object" && d.branch.title ? d.branch : null;
      let br = "";
      if (b && steps.length <= 6) {
        const from = Math.max(0, Math.min(steps.length - 1, b.from | 0)), start = Math.max(0, Math.min(from, k - 2)), span = Math.min(2, k);
        br = '<div class="dcb-bnode dcb-it' + tone(b) + '" data-s="' + atOf(b, steps.length, steps.length + 1, n) + '" style="grid-column:' + (start + 1) + " / span " + span +
          ";--dcb-x:" + (from - start) + ";--o:" + (from * 2 + 1) + '"><i class="dcb-drop" aria-hidden="true"></i><div class="dcb-node-h"><span class="dcb-node-n">' + ico("alert") + "</span><b>" + esc(b.title) + "</b></div>" +
          (b.detail ? "<p>" + esc(b.detail) + "</p>" : "") + (b.who || b.hash ? '<div class="dcb-node-f">' + (b.who ? '<span class="dcb-who">' + ico("user") + esc(b.who) + "</span>" : "") + goBtn(b.hash, "See it", "dcb-see") + "</div>" : "") + "</div>";
      }
      return head(ch, d) + body('<div class="dcb-proc' + (br ? " dcb-has-branch" : "") + '" style="--dcb-cols:' + k + '">' + inner + br + "</div>", d.note, n);
    },
    jargon(ch, d, n) {
      const terms = (Array.isArray(d.terms) ? d.terms : []).filter((x) => x && x.term);
      // "say" is shown only when it adds something: POD said "P O D" is just the letters
      const plain = (s) => String(s || "").replace(/[^a-z0-9]/gi, "").toLowerCase();
      const sayOf = (x) => (x.say && plain(x.say) !== plain(x.term) ? x.say : "");
      return head(ch, d) + body('<div class="dcb-terms" data-n="' + terms.length + '" data-c="' + cols(d.cols, terms.length, terms.length === 4 ? 2 : 3) + '" style="--dcb-cols:' + cols(d.cols, terms.length, terms.length === 4 ? 2 : 3) + '">' + terms.map((x, i) =>
        '<div class="dcb-term dcb-it" data-s="' + atOf(x, i, terms.length, n) + '"><div class="dcb-term-h"><b>' + esc(x.term) + "</b>" +
        (sayOf(x) ? '<span class="dcb-say" title="How to say it">' + ico("speaker") + esc(sayOf(x)) + "</span>" : "") + "</div>" +
        (x.means ? '<p class="dcb-means">' + esc(x.means) + "</p>" : "") +
        (x.example ? '<p class="dcb-eg">&ldquo;' + esc(x.example) + "&rdquo;</p>" : "") +
        (x.not ? '<p class="dcb-not"><b>Not:</b> ' + esc(String(x.not).replace(/^not\b[:\s]*/i, "")) + "</p>" : "") + "</div>").join("") + "</div>", d.note, n);
    },
    kpi(ch, d, n) {
      const items = (Array.isArray(d.items) ? d.items : []).filter((x) => x && x.label != null && x.value != null);
      const kc = cols(d.cols, items.length, items.length <= 5 ? 5 : items.length === 6 ? 3 : 4);   // five in a row, never four and an orphan
      // when any card has an icon, every card keeps the icon's room, so the numbers in a row start level
      const slot = items.some((x) => x.icon && ICONS[x.icon]);
      return head(ch, d) + body('<div class="dcb-kpis" data-n="' + items.length + '" data-c="' + kc + '" style="--dcb-cols:' + kc + '">' + items.map((x, i) => {
        const bar = typeof x.bar === "number" && x.bar >= 0 ? Math.min(1, x.bar) : null;
        const trend = x.trend === "up" || x.trend === "down" ? x.trend : null;
        return '<div class="dcb-kpi dcb-it' + tone(x) + '" data-s="' + atOf(x, i, items.length, n) + '">' + (x.icon && ICONS[x.icon] ? '<span class="dcb-tile">' + ico(x.icon) + "</span>" : slot ? '<span class="dcb-tile dcb-tile-x" aria-hidden="true"></span>' : "") +
          numHtml(x) + '<b class="dcb-kl">' + esc(x.label) + "</b>" + (x.note ? "<p>" + esc(x.note) + "</p>" : "") +
          (x.delta ? '<span class="dcb-delta dcb-' + (trend || "flat") + '">' + (trend ? ico("trend") : "") + esc(x.delta) + "</span>" : "") +
          (bar != null ? '<i class="dcb-meter" aria-hidden="true"><i style="width:' + (bar * 100).toFixed(1) + '%"></i></i>' : "") + spark(x.spark) +
          '<span class="dcb-src">' + (x.illustrative ? '<em class="dcb-illu">Illustrative</em>' : "") + (x.source ? ico("doc") + "<span>" + esc(x.source) + "</span>" : "") + "</span></div>";
      }).join("") + "</div>", d.note, n);
    },
  };
  /* A new build's day: how the work runs today beside the day with the app, one row per step,
     with who does it, where the work changes hands, where it waits, and what goes wrong. The
     tallies (steps, hand-offs, waits) are counted from the rows, never typed; an illustrative
     step or wait says so. The app's steps open their scenes. */
  function dayTally(steps) {
    const waits = steps.filter((x) => x.wait && String(x.wait).trim().toLowerCase() !== "none").length;
    return { steps: steps.length, hand: steps.filter((x) => x.handoff === true).length, waits: waits };
  }
  function dayPicture(ch, d, n) {
    const lane = (o) => (Array.isArray(o.steps) ? o.steps : []).filter((x) => x && x.title);
    const A = lane(d.today), Bs = lane(d.withApp), total = A.length + Bs.length;
    const ta = dayTally(A), tb = dayTally(Bs);
    const plural = (k, one, many, mark) => '<span>' + (mark || "") + '<b data-n="' + k + '" data-dec="0">' + k + "</b> " + esc(k === 1 ? one : many) + "</span>";
    const HAND = '<i class="dcb-hmark" aria-hidden="true">' + ico("arrow") + "</i>", WAIT = '<i class="dcb-wmark" aria-hidden="true">' + ico("clock") + "</i>";
    const tally = (t) => '<span class="dcb-tally">' + plural(t.steps, "step", "steps") + plural(t.hand, "hand-off", "hand-offs", HAND) + plural(t.waits, "wait", "waits", WAIT) + "</span>";
    // one row a step: its title, who does it and a hand-off mark on the first line; where it waits and what goes wrong under it
    const row = (x, i, k, app) => {
      const illu = '<em class="dcb-illu">Illustrative</em>';
      const wait = x.wait && String(x.wait).trim().toLowerCase() !== "none" ? '<span class="dcb-wait">' + ico("clock") + "<span>" + esc(x.wait) + "</span>" + (x.waitIllustrative ? illu : "") + "</span>" : "";
      const l2 = wait + (x.illustrative ? illu : "") + (x.pain ? '<span class="dcb-dpain dcb-opt">' + ico("alert") + "<span>" + esc(x.pain) + "</span></span>" : "");
      const at = atOf(x, k, total, n);
      return '<li class="dcb-drow dcb-it' + tone(x) + '" data-s="' + at + uAttr(untilOf(x, at, n), at) + '">' +
        '<span class="dcb-dn">' + (i + 1) + '</span><div class="dcb-dt"><div class="dcb-dl1"><b>' + esc(x.title) + "</b>" +
        (x.who ? '<span class="dcb-dwho dcb-opt2">' + ico(x.icon || "user") + esc(x.who) + "</span>" : "") +
        (x.handoff === true ? '<span class="dcb-hand" title="Hand-off">' + HAND + '<span class="dcb-sr">Hand-off</span></span>' : "") + "</div>" +
        (l2 ? '<div class="dcb-dl2">' + l2 + "</div>" : "") + "</div>" +
        (app ? goBtn(x.hash, "See it", "dcb-see") : "") + "</li>";
    };
    const head2 = (o, t, cls) => '<div class="dcb-dh" data-s="0"><b>' + esc(o.label || (cls === "a" ? "How it runs today" : "With " + (D.app || "the app"))) + "</b>" + tally(t) + "</div>";
    const fewer = [[ta.steps - tb.steps, "fewer step", "fewer steps"], [ta.hand - tb.hand, "fewer hand-off", "fewer hand-offs"], [ta.waits - tb.waits, "fewer wait", "fewer waits"]]
      .filter((x) => x[0] > 0).map((x) => "<span><b>" + x[0] + "</b> " + esc(x[0] === 1 ? x[1] : x[2]) + "</span>");
    const gain = fewer.length ? '<div class="dcb-dgain" data-s="' + (Bs.length ? atOf(Bs[Bs.length - 1], total - 1, total, n) : n - 1) + '">' + ico("trend") + "<span>" + fewer.join("") + "</span></div>" : "";
    // on a phone the two days share one place: a switch shows both tallies, and the day being talked about shows
    const sw = (o, t, cls) => '<span class="dcb-dsw-' + cls + '"><b>' + esc(o.label || (cls === "a" ? "How it runs today" : "With " + (D.app || "the app"))) + "</b>" + tally(t) + "</span>";
    return head(ch, d) + body('<div class="dcb-day"><div class="dcb-dsw" aria-hidden="true" data-s="0">' + sw(d.today, ta, "a") + sw(d.withApp, tb, "b") + "</div>" +
      '<section class="dcb-dlane dcb-dlane-a" aria-label="' + esc(d.today.label || "How it runs today") + '">' + head2(d.today, ta, "a") +
      '<ol class="dcb-drows">' + A.map((x, i) => row(x, i, i, false)).join("") + "</ol></section>" +
      '<section class="dcb-dlane dcb-dlane-b" aria-label="' + esc(d.withApp.label || "With the app") + '">' + head2(d.withApp, tb, "b") +
      '<ol class="dcb-drows">' + Bs.map((x, i) => row(x, i, A.length + i, true)).join("") + "</ol>" + gain + "</section></div>", d.note, n);
  }
  function sceneHtml(ch) {
    const v = ch.visual && typeof ch.visual === "object" ? ch.visual : null;
    const d = v && v.data && typeof v.data === "object" ? v.data : {};
    const n = ch.say.length;
    if (v && V[v.kind]) return V[v.kind](ch, d, n);
    return V.bullets(ch, { items: ch.say.map((s, i) => ({ text: s, at: i })) }, n);
  }
  /* How many items a picture shows (a picture of three or fewer gets the large format). */
  function itemCount(ch) {
    const v = ch.visual && typeof ch.visual === "object" ? ch.visual : null, d = v && v.data && typeof v.data === "object" ? v.data : {};
    const k = kindOf(ch);
    if (k === "bullets" && !v) return ch.say.length;
    if (k === "process" && d.today && d.withApp) return ((d.today.steps || []).length || 0) + ((d.withApp.steps || []).length || 0);
    const arr = { bullets: d.items, timeline: d.items, traps: d.items, kpi: d.items, roles: d.roles, process: d.steps, jargon: d.terms, steps: d.items }[k];
    return Array.isArray(arr) ? arr.length : 0;
  }
  function buildScene(ci) {
    const stage = $(".dcb-stage");
    const kind = kindOf(CH[ci]), n = itemCount(CH[ci]);
    const sc = document.createElement("div");
    sc.className = "dcb-scene dcb-k-" + kind + (kind === "title" ? " dcb-dark" : "") + (n > 0 && n <= 3 ? " dcb-few" : "");
    sc.innerHTML = sceneHtml(CH[ci]) + '<span class="dcb-wm" aria-hidden="true">' + String(ci + 1).padStart(2, "0") + "</span>";
    keepIds(sc);
    if (sc.querySelector(".dcb-note")) sc.classList.add("dcb-has-note");
    const fade = S.playing && !reduced();
    stage.querySelectorAll(".dcb-scene").forEach((o) => {
      if (fade && !o.classList.contains("dcb-leave")) { o.classList.add("dcb-leave"); o.setAttribute("aria-hidden", "true"); setTimeout(() => o.remove(), 600); }
      else o.remove();
    });
    stage.insertBefore(sc, stage.firstChild);
    if (fade) { sc.classList.add("dcb-enter"); requestAnimationFrame(() => requestAnimationFrame(() => sc.classList.remove("dcb-enter"))); }
    stage.classList.toggle("dcb-dark", kind === "title");
    S.scene = ci;
    sc.querySelectorAll("img").forEach((im) => { if (!im.complete) im.addEventListener("load", fit, { once: true }); });
    fit();
  }
  /* A record id (HF-24123, TRI-02) is read as one thing, so it never breaks at its hyphen. */
  const ID_RX = /\b[A-Z]{1,4}-\d{2,}\b/g;
  function keepIds(root) {
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: (t) =>
      (/[A-Z]-\d/.test(t.nodeValue) && t.parentElement && !t.parentElement.closest(".dcb-shotimg,.dcb-id,.dcb-sr,code") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT) });
    const hits = [];
    let t;
    while ((t = walk.nextNode())) hits.push(t);
    hits.forEach((node) => {
      const txt = node.nodeValue, frag = document.createDocumentFragment();
      let pos = 0, m;
      ID_RX.lastIndex = 0;
      while ((m = ID_RX.exec(txt))) {
        if (m.index > pos) frag.appendChild(document.createTextNode(txt.slice(pos, m.index)));
        const sp = document.createElement("span"); sp.className = "dcb-id"; sp.textContent = m[0]; frag.appendChild(sp);
        pos = m.index + m[0].length;
      }
      if (!pos) return;
      if (pos < txt.length) frag.appendChild(document.createTextNode(txt.slice(pos)));
      node.parentNode.replaceChild(frag, node);
    });
  }
  function current() { const s = $(".dcb-stage"); return s ? s.querySelector(".dcb-scene:not(.dcb-leave)") : null; }
  /* Fit the picture to the stage. A crowded body, or one word wider than its box, steps the
     body's type down first (so every chapter heading keeps one size), then the whole picture
     if it must. Words never break inside: the type shrinks instead. A sparse body grows
     toward 60 to 80 per cent of the stage's body; a picture of three or fewer items starts
     from a large format (1.4 times). Screenshots keep their own aspect. Then each number
     steps down until it fits its card, and the chapter number behind the picture shrinks
     or hides rather than sit under any item or button. */
  function fit() {
    const scene = current();
    if (!scene) return;
    const mid = scene.querySelector(".dcb-mid"), bodyEl = scene.querySelector(".dcb-body");
    scene.style.fontSize = "";
    scene.classList.remove("dcb-lean", "dcb-lean2");
    if (mid) mid.style.fontSize = "";
    scene.querySelectorAll(".dcb-kv").forEach((k) => { k.style.fontSize = ""; });
    scene.classList.add("dcb-measure");
    scene.querySelectorAll(".dcb-cards,.dcb-terms,.dcb-kpis").forEach(centreLastRow);
    sizeChip(scene);
    sizeShots(scene);
    const bad = () => overflows(scene) || !!wideWord(scene);
    if (mid && bodyEl) {
      const st = scene.parentNode, tall = !!(st && st.classList.contains("dcb-tall"));
      const base = scene.classList.contains("dcb-few") ? 1.4 : 1, cap = base * (tall ? 1.6 : 1.35);
      const set = (g) => { mid.style.fontSize = g.toFixed(3) + "em"; };
      let g = base;
      set(g);
      for (let i = 0; i < 10 && bad(); i++) { g *= 0.94; set(g); }
      // a crowded picture drops its optional lines (on a day of many steps: what goes wrong, then who does
      // each step) before its words get small
      ["dcb-lean", "dcb-lean2"].forEach((lv) => {
        if (g < 0.8 * base && scene.querySelector(lv === "dcb-lean" ? ".dcb-opt" : ".dcb-opt2")) {
          scene.classList.add(lv); g = base; set(g);
          for (let i = 0; i < 10 && bad(); i++) { g *= 0.94; set(g); }
        }
      });
      if (!bad()) {
        const note = scene.querySelector(".dcb-note");
        const room = () => Math.max(1, bodyEl.clientHeight - (note ? note.offsetHeight + (parseFloat(getComputedStyle(bodyEl).rowGap) || 0) : 0));
        const fill = () => mid.offsetHeight / room();
        for (let i = 0; i < 16 && fill() < 0.6 && g < cap; i++) {
          const g2 = Math.min(cap, g * 1.05);
          set(g2);
          if (bad() || fill() > 0.8) { set(g); break; }
          g = g2;
        }
      }
    }
    let f = 1;
    for (let i = 0; i < 12 && bad(); i++) { f *= 0.92; scene.style.fontSize = (f * 100).toFixed(1) + "%"; sizeShots(scene); }
    fitValues(scene);
    sizeChip(scene);
    scene.querySelectorAll(".dcb-chips,.dcb-can,.dcb-live-pins").forEach(balanceRows);
    clearMark(scene);
    scene.classList.remove("dcb-measure");
  }
  /* A grid whose last row is short (five cards in threes, three in twos) centres that row: the grid
     doubles its tracks, every card spans two, and the first card of the last row starts where
     the row comes out centred. A grid where a card already spans more than one column is left alone. */
  function centreLastRow(box) {
    const kids = Array.prototype.filter.call(box.children, (x) => x.offsetParent !== null || getComputedStyle(x).display !== "none");
    box.style.gridTemplateColumns = "";
    kids.forEach((x) => { x.style.gridColumn = ""; });
    const C = getComputedStyle(box).gridTemplateColumns.split(" ").filter(Boolean).length, n = kids.length, rem = n % C;
    if (C < 2 || n <= C || !rem) return;
    if (kids.some((x) => { const cs = getComputedStyle(x); return /span/.test(cs.gridColumnStart + cs.gridColumnEnd) || /\d/.test(cs.gridColumnStart); })) return;
    box.style.gridTemplateColumns = "repeat(" + 2 * C + ",minmax(0,1fr))";
    kids.forEach((x) => { x.style.gridColumn = "span 2"; });
    kids[n - rem].style.gridColumn = (C - rem + 1) + " / span 2";
  }
  /* A row of chips that wraps never leaves one chip alone on its last row: the row narrows
     until the last row holds two or more, without adding a row. */
  function balanceRows(box) {
    box.style.maxWidth = ""; box.style.flexDirection = ""; box.style.alignItems = "";
    const kids = box.children;
    if (kids.length < 3) return;
    const rows = () => lineTops(box).length;
    const alone = () => Math.abs(kids[kids.length - 1].offsetTop - kids[kids.length - 2].offsetTop) >= 3;
    const n0 = rows();
    if (n0 < 2 || !alone()) return;
    const w = box.getBoundingClientRect().width;
    for (let f = 0.95; f > 0.4; f -= 0.05) {
      box.style.maxWidth = Math.floor(w * f) + "px";
      if (rows() > n0) { box.style.maxWidth = Math.floor(w * (f + 0.05)) + "px"; break; }
      if (!alone()) return;
    }
    // three or four that cannot share rows evenly stand in one column instead
    if (alone() && kids.length <= 4) { box.style.maxWidth = ""; box.style.flexDirection = "column"; box.style.alignItems = "flex-start"; }
  }
  /* A number never spills out of its card: the value steps down until it fits (measured at
     its final value, so the count-up never grows past the edge). */
  function fitValues(scene) {
    scene.querySelectorAll(".dcb-kv").forEach((kv) => {
      const b = kv.querySelector("b[data-n]"), was = b ? b.textContent : null;
      if (b) { const dec = +b.getAttribute("data-dec") || 0; b.textContent = (+b.getAttribute("data-n")).toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec }); }
      let g = 1;
      for (let i = 0; i < 12 && kv.scrollWidth > kv.clientWidth + 0.5; i++) { g *= 0.9; kv.style.fontSize = g.toFixed(3) + "em"; }
      if (b) b.textContent = was;
    });
  }
  /* The big chapter number behind the picture: full size where it touches nothing, smaller
     where that clears every item and button, otherwise hidden. */
  function clearMark(scene) {
    const wm = scene.querySelector(".dcb-wm");
    if (!wm) return;
    wm.style.fontSize = ""; wm.style.visibility = "";
    if (getComputedStyle(wm).display === "none") return;
    const solid = Array.prototype.filter.call(scene.querySelectorAll(".dcb-it,button,.dcb-note,.dcb-shot,.dcb-cap,.dcb-head h3,.dcb-legend-f,.dcb-stdots,.dcb-det,.dcb-as"), (e) => !e.closest(".dcb-shotimg"));
    const hits = () => {
      const r = wm.getBoundingClientRect();
      return solid.some((e) => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0 && r.left < b.right + 4 && b.left - 4 < r.right && r.top < b.bottom + 4 && b.top - 4 < r.bottom; });
    };
    const base = parseFloat(getComputedStyle(wm).fontSize) || 0;
    for (const k of [1, 0.7, 0.5]) { wm.style.fontSize = (base * k).toFixed(1) + "px"; if (!hits()) return; }
    wm.style.visibility = "hidden";
  }
  /* The first word in the picture that is wider than its own box, or that the browser had
     to put on two lines, measured with a Range per word. Hyphens are allowed break points. */
  function wideWord(root) {
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: (t) =>
      (t.nodeValue.trim() && t.parentElement && !t.parentElement.closest(".dcb-shotimg,.dcb-wm,.dcb-artbox,.dcb-chrome,code,.dcb-sr") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT) });
    const r = document.createRange(), boxes = new Map();
    let t;
    while ((t = walk.nextNode())) {
      if (/^(nowrap|pre)/.test(getComputedStyle(t.parentElement).whiteSpace) && !t.parentElement.classList.contains("dcb-id")) continue;   // one line by design (chips, numbers)
      let b = t.parentElement;
      while (b && b !== root && getComputedStyle(b).display.indexOf("inline") === 0) b = b.parentElement;
      if (!boxes.has(b)) {
        const cs = getComputedStyle(b), rc = b.getBoundingClientRect();
        boxes.set(b, rc.width ? [rc.left + (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.borderLeftWidth) || 0), rc.right - (parseFloat(cs.paddingRight) || 0) - (parseFloat(cs.borderRightWidth) || 0)] : null);
      }
      const edge = boxes.get(b);
      if (!edge) continue;
      const rx = /[^\s\-‐]+[\-‐]?/g;
      let m;
      while ((m = rx.exec(t.nodeValue))) {
        r.setStart(t, m.index); r.setEnd(t, m.index + m[0].replace(/[\-‐]$/, "").length);
        const rs = r.getClientRects();
        if (!rs.length || !rs[0].width) continue;
        if (rs.length > 1) return m[0];
        if (rs[0].right > edge[1] + 1.5 || rs[0].left < edge[0] - 1.5) return m[0];
      }
    }
    return "";
  }
  function overflows(scene) {
    if (scene.scrollHeight > scene.clientHeight + 1 || scene.scrollWidth > scene.clientWidth + 1) return true;
    const b = scene.querySelector(".dcb-body");
    if (b && (b.scrollHeight > b.clientHeight + 1 || b.scrollWidth > b.clientWidth + 1)) return true;
    return Array.prototype.some.call(scene.querySelectorAll(".dcb-it:not(.dcb-pin)"), (x) => x.scrollWidth > x.clientWidth + 1);
  }
  /* A picture keeps its aspect inside its box. On a stage taller than wide, or a phone, the
     picture runs full width above its legend or steps (up to two thirds of the body). */
  function sizeShots(scene) {
    const st = scene.parentNode, stacked = !!(st && (st.classList.contains("dcb-tall") || st.classList.contains("dcb-narrow")));
    const bodyEl = scene.querySelector(".dcb-body");
    scene.querySelectorAll(".dcb-shotbox").forEach((box) => {
      const shot = box.querySelector(".dcb-shot"), im = box.querySelector("img"), bar = box.querySelector(".dcb-chrome");
      if (!shot || !im || !im.naturalWidth) return;
      shot.style.width = shot.style.height = "0px";
      const c = bar ? bar.offsetHeight : 0, r = im.naturalWidth / im.naturalHeight;
      if (stacked && bodyEl) {
        if (box.parentNode) box.parentNode.classList.remove("dcb-lensed");
        box.style.width = "";
        const cap = bodyEl.clientHeight * (box.closest(".dcb-stepsw") ? 0.6 : 0.7);
        const sw2 = Math.max(0, Math.min(box.clientWidth, (cap - c) * r));
        box.style.height = Math.floor(sw2 / r + c) + "px";
        shot.style.width = Math.floor(sw2) + "px"; shot.style.height = Math.floor(sw2 / r + c) + "px";
        // an upright tablet puts the close up beside the handset (a phone stage has no room for one)
        if (box.classList.contains("dcb-phone") && st.classList.contains("dcb-tall")) sizeLens(box, sw2, sw2 / r + c, true);
        return;
      }
      box.style.height = "";
      if (box.classList.contains("dcb-phone")) {   // a phone picture takes the full height; its column follows its width
        box.style.width = "";
        const ph = Math.max(0, box.clientHeight - c), pw = ph * r;
        box.style.width = Math.floor(pw) + "px";
        shot.style.width = Math.floor(pw) + "px"; shot.style.height = Math.floor(ph + c) + "px";
        sizeLens(box, pw, ph + c);
        return;
      }
      const w = box.clientWidth, h = box.clientHeight - c;
      const sw = Math.max(0, Math.min(w, h * r));
      shot.style.width = Math.floor(sw) + "px"; shot.style.height = Math.floor(sw / r + c) + "px";
    });
  }
  /* The close up beside a handset: on a wide stage only, when the steps (or the legend) keep at
     least 19em beside the phone and the window can be 6.5em tall. It takes the top of the
     column beside the phone; the steps sit under it. */
  function sizeLens(box, pw, phH, tall) {
    const host = box.parentNode, lens = host && host.querySelector(":scope > .dcb-lens");
    if (!lens) return;
    host.classList.remove("dcb-lensed");
    const win = lens.querySelector(".dcb-lens-win");
    const cs = getComputedStyle(host), em = parseFloat(cs.fontSize) || 16;
    const colw = host.clientWidth - pw - (tall ? 1.6 * em : parseFloat(cs.columnGap) || 0);
    const h = tall ? Math.min(phH * 0.62, colw / 1.45) : Math.min(phH * 0.42, colw / 2.2);
    if (colw < (tall ? 12 : 19) * em || h < 6.5 * em) return;
    host.classList.add("dcb-lensed");
    if (tall) box.style.width = Math.floor(pw) + "px";
    lens.setAttribute("data-w", String(Math.floor(colw)));
    win.style.height = Math.floor(h) + "px";
    // the camera sets the window's width for what it frames; until then, and never wider than the column
    const w0 = parseFloat(win.style.width);
    if (!(w0 > 0) || w0 > colw) win.style.width = Math.floor(colw) + "px";
  }
  /* Wide frames get a 16:9 stage; narrow ones a taller stage that fills the frame, so text stays readable. */
  function layout() {
    const frame = $(".dcb-frame"), stage = $(".dcb-stage");
    if (!frame || !stage) return;
    const w = frame.clientWidth, h = frame.clientHeight;
    let sw, sh, fs;
    if (w < 760) {
      sw = Math.max(160, w); sh = Math.max(160, Math.min(h, w * 1.65));
      // a tablet held upright gets 18 px type (13 px labels); a phone 11.5 to 15 px
      fs = sw >= 600 ? Math.min(18, sw / 41) : Math.max(11.5, Math.min(15, sw / 28));
    } else {
      sw = Math.max(160, Math.min(w, h * 16 / 9)); sh = sw * 9 / 16; fs = sw / 64;
    }
    stage.style.width = Math.floor(sw) + "px"; stage.style.height = Math.floor(sh) + "px";
    stage.style.fontSize = fs.toFixed(2) + "px";
    stage.classList.toggle("dcb-narrow", sw < 600);
    stage.classList.toggle("dcb-tight", sw < 900);
    stage.classList.toggle("dcb-vproc", sh > sw || sw < 900);   // flows run down a tall or narrow stage
    stage.classList.toggle("dcb-tall", sh > sw * 1.02 && sw >= 600);
    el.classList.toggle("dcb-compact", w < 760);
    density();
    fit();
    S.word = -2; S.ccKey = null;
    paint(true);
  }

  /* Every chapter row on one line, and the rows close up (down to 27 px) so the whole list
     fits the side without scrolling where it can. */
  function density() {
    const list = $(".dcb-list");
    if (!list) return;
    const cs = getComputedStyle(list), n = list.querySelectorAll(".dcb-ch").length || 1;
    const avail = list.clientHeight - (parseFloat(cs.paddingTop) || 0) - (parseFloat(cs.paddingBottom) || 0);
    if (avail <= 0) return;
    const pad = Math.max(2.5, Math.min(9, Math.floor((avail / n - 22) * 5) / 10));
    list.style.setProperty("--dcb-rowpad", pad.toFixed(1) + "px");
  }

  /* ---------------------------------------------------------------- painting */
  function countUp(b, animate) {
    const to = +b.getAttribute("data-n"), dec = +b.getAttribute("data-dec") || 0;
    const show = (v) => { b.textContent = v.toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec }); };
    if (!animate) { show(to); return; }
    const t0 = performance.now(), dur = 1200;
    const f = (now) => { if (!b.isConnected) return; const p = Math.min(1, (now - t0) / dur); show(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(f); };
    show(0); requestAnimationFrame(f);
  }
  function paint(force) {
    if (!el) return;
    const L = lineAt(S.t), into = S.t - L.start, ch = CH[L.ci];
    if (L.ci !== S.scene) buildScene(L.ci);
    const scene = current();
    const anim = S.playing && !force && !reduced();
    if (scene) {
      scene.querySelectorAll("[data-s]").forEach((x) => {
        const s = +x.getAttribute("data-s");
        const on = s < L.si || (s === L.si && (into >= 0.15 || (S.cover && s === 0)));
        if (on !== x.classList.contains("dcb-on")) {
          x.classList.toggle("dcb-on", on);
          if (on) x.querySelectorAll("[data-n]").forEach((b) => countUp(b, anim));
        }
        if (x.classList.contains("dcb-it")) {
          const u = x.hasAttribute("data-u") ? +x.getAttribute("data-u") : s;
          const now = on && L.si >= s && L.si <= u;
          if (now !== x.classList.contains("dcb-now")) x.classList.toggle("dcb-now", now);
        }
      });
      stepsState(scene);
      const day = scene.querySelector(".dcb-day");
      if (day) day.classList.toggle("dcb-on-b", !!day.querySelector(".dcb-dlane-b .dcb-drow.dcb-on"));
      if (scene.querySelector(".dcb-campic")) camera(scene, L);
    }
    caption(L, into, force);
    // the scrubber: one segment per chapter
    const segs = el.querySelectorAll(".dcb-seg i");
    for (let i = 0; i < segs.length; i++) {
      const c = CH[i], p = S.t >= c.end ? 1 : S.t <= c.start ? 0 : (S.t - c.start) / (c.end - c.start);
      const w = (p * 100).toFixed(2) + "%";
      if (segs[i].style.width !== w) segs[i].style.width = w;
    }
    const seg = el.querySelectorAll(".dcb-seg")[L.ci], knob = $(".dcb-knob");
    if (seg && knob) knob.style.left = (seg.offsetLeft + seg.offsetWidth * Math.max(0, Math.min(1, (S.t - ch.start) / (ch.end - ch.start)))).toFixed(1) + "px";
    const tm = $(".dcb-time b");
    if (tm) { const v = fmt(S.t); if (tm.textContent !== v) tm.textContent = v; }
    const sc = $(".dcb-scrub");
    if (sc) { sc.setAttribute("aria-valuenow", String(Math.round(S.t))); sc.setAttribute("aria-valuetext", fmt(S.t) + " of " + fmt(TOTAL) + ", chapter " + (L.ci + 1) + ": " + ch.title); }
    const cp = el.querySelector(".dcb-ch.dcb-cur .dcb-chp i");
    if (cp) cp.style.width = (Math.max(0, Math.min(1, (S.t - ch.start) / (ch.end - ch.start))) * 100).toFixed(1) + "%";
    // up next, in the last seconds of a chapter
    const nx = $(".dcb-next");
    if (nx) {
      const show = S.playing && L.ci < CH.length - 1 && ch.end - S.t < 2.6;
      if (show && nx.getAttribute("data-c") !== String(L.ci)) { nx.setAttribute("data-c", String(L.ci)); nx.querySelector("b").textContent = (L.ci + 2) + ". " + CH[L.ci + 1].title; }
      nx.classList.toggle("dcb-show", show);
    }
    if (L.n !== S.line || force) {
      S.line = L.n;
      el.querySelectorAll(".dcb-ch").forEach((b, i) => {
        b.classList.toggle("dcb-cur", i === L.ci); b.classList.toggle("dcb-done", CH[i].end <= S.t + 0.01 && i !== L.ci);
        if (i === L.ci) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
        if (i !== L.ci) { const q = b.querySelector(".dcb-chp i"); if (q) q.style.width = "0%"; }
      });
      const now = $(".dcb-cnow");
      if (now) now.innerHTML = "<small>Chapter " + (L.ci + 1) + " of " + CH.length + "</small><b>" + esc(ch.title) + "</b>";
      const prev = el.querySelector(".dcb-tx p.dcb-cur");
      if (prev) prev.classList.remove("dcb-cur");
      const cur = el.querySelector('.dcb-tx p[data-l="' + L.n + '"]');
      if (cur) { cur.classList.add("dcb-cur"); if (S.tab === "tx" && S.playing && !S.find) cur.scrollIntoView({ block: "nearest" }); }
      if (S.announced !== L.ci) {
        S.announced = L.ci;
        const sr = $(".dcb-live-sr");
        if (sr) sr.textContent = "Chapter " + (L.ci + 1) + " of " + CH.length + ": " + ch.title;
        followList(S.playing);
      }
    }
    overlays();
  }
  /* The chapter list keeps the current chapter in view, centred, on every chapter change:
     playing, paused, from the keys, the buttons or the scrubber. */
  function followList(smooth) {
    const list = $(".dcb-list"), li = el && el.querySelector(".dcb-ch.dcb-cur");
    if (!list || !li) return;
    const top = Math.max(0, li.offsetTop - list.offsetTop - list.clientHeight / 2 + li.offsetHeight / 2);
    if (Math.abs(list.scrollTop - top) < 2) return;
    if (smooth && !reduced() && list.offsetParent && list.scrollTo) list.scrollTo({ top: top, behavior: "smooth" });
    else list.scrollTop = top;
  }
  /* A steps picture: the latest step reached is the one shown on a phone or an upright
     tablet (one card at a time, with numbered dots), and its picture is the one on screen. */
  function stepsState(scene) {
    const steps = scene.querySelectorAll(".dcb-step");
    if (!steps.length) return;
    let last = -1, lay = 0;
    steps.forEach((x, i) => { if (x.classList.contains("dcb-on")) { last = i; const l = +x.getAttribute("data-l"); if (l >= 0) lay = l; } });
    steps.forEach((x, i) => { const on = i === Math.max(0, last); if (on !== x.classList.contains("dcb-last")) x.classList.toggle("dcb-last", on); });
    scene.querySelectorAll(".dcb-det").forEach((x, i) => { const on = i === Math.max(0, last); if (on !== x.classList.contains("dcb-last")) x.classList.toggle("dcb-last", on); });
    scene.querySelectorAll(".dcb-stdots i").forEach((d, i) => { d.classList.toggle("dcb-cur", i === last); d.classList.toggle("dcb-done", i < last); });
    // the "As ..." chip lights the person signed in for the step being talked about
    const segs = scene.querySelectorAll(".dcb-asp");
    if (segs.length > 1) {
      const r = steps[Math.max(0, last)].getAttribute("data-role") || "";
      let hit = false;
      segs.forEach((g) => { const on = !hit && g.getAttribute("data-role") === r; if (on) hit = true; g.classList.toggle("dcb-now", on); });
      if (!hit) segs[0].classList.add("dcb-now");
    }
    const layers = scene.querySelectorAll(".dcb-kb.dcb-layer");
    if (!layers.length) return;
    let act = null;
    layers.forEach((k) => { const on = +k.getAttribute("data-l") === lay; if (on !== k.classList.contains("dcb-act")) k.classList.toggle("dcb-act", on); if (on) act = k; });
    const url = scene.querySelector(".dcb-url"), h = act ? act.getAttribute("data-hash") || "" : "";
    if (url && url.textContent !== h) url.textContent = h;
  }
  /* The camera on a screen: when a pin is being talked about, the picture moves in (up to
     1.8 times) on the pin's box, the rest dims and a ring lights the box. The whole lit box always
     fits the frame, a handset's narrow screen included. A pin named by the chapter's last
     sentence keeps the camera on it; the pull back to the whole screen comes in the pause after
     that sentence, while playing (a paused frame holds the moment). A sentence with no pin of its
     own shows the whole screen. Under reduced motion the frame changes without moving. */
  function camera(scene, L) {
    const kb = scene.querySelector(".dcb-kb.dcb-campic.dcb-act") || scene.querySelector(".dcb-kb.dcb-campic:not(.dcb-layer)");
    if (!kb) return;
    const pins = Array.prototype.slice.call(kb.querySelectorAll(".dcb-pin.dcb-now"));
    const lastLine = L.si === CH[L.ci].lines.length - 1;
    const zoom = pins.length > 0 && !(lastLine && S.playing && S.t - L.start > L.speak + 0.12);
    const lw = scene.querySelector(".dcb-lensed .dcb-lens-win");
    const key = (zoom ? "z" : "f") + pins.map((p) => p.getAttribute("data-i")).join(",") + "|" + kb.offsetWidth + "x" + kb.offsetHeight + (lw ? "|" + lw.style.height + "|" + lw.parentNode.getAttribute("data-w") + "|" + kb.getAttribute("data-l") : "");
    if (kb.getAttribute("data-cam") === key) return;
    kb.setAttribute("data-cam", key);
    let s = 1, tx = 0, ty = 0, lit = null;
    if (!pins.length) { kb.classList.remove("dcb-cam"); kb.style.transform = ""; kb.style.removeProperty("--dcb-inv"); }
    else {
      let x0 = 100, y0 = 100, x1 = 0, y1 = 0;
      pins.forEach((p) => {
        const b = String(p.getAttribute("data-box") || "").split(",").map(Number);
        if (b.length === 4 && b.every(isFinite)) { x0 = Math.min(x0, b[0]); y0 = Math.min(y0, b[1]); x1 = Math.max(x1, b[2]); y1 = Math.max(y1, b[3]); }
      });
      if (!(x1 > x0 && y1 > y0)) return;
      x0 = Math.max(0, x0 - 1); x1 = Math.min(100, x1 + 1); y0 = Math.max(0, y0 - 1.6); y1 = Math.min(100, y1 + 1.6);
      const spot = kb.querySelector(".dcb-spot");
      if (spot) { spot.style.left = x0 + "%"; spot.style.top = y0 + "%"; spot.style.width = (x1 - x0) + "%"; spot.style.height = (y1 - y0) + "%"; }
      // the frame keeps room for the numbered badge above the ring (or below it, at the top of the picture)
      const lab = pins[0].firstElementChild, room = lab ? (lab.offsetHeight + 12) / Math.max(1, kb.offsetHeight) * 100 : 0;
      const fy0 = y0 - room >= 0 ? y0 - room : y0, fy1 = y0 - room >= 0 ? y1 : Math.min(100, y1 + room);
      // in as far as 1.8 times, never so far that the lit box (and the badge's room) leaves the frame
      s = zoom ? Math.max(1, Math.min(1.8, 78 / Math.max(x1 - x0, fy1 - fy0), 97 / (x1 - x0), 97 / (fy1 - fy0))) : 1;
      // bring that point to the middle without showing past the picture's edges
      tx = Math.max(1 - s, Math.min(0, 0.5 - (x0 + x1) / 200 * s)); ty = Math.max(1 - s, Math.min(0, 0.5 - (fy0 + fy1) / 200 * s));
      kb.classList.add("dcb-cam");
      kb.style.transform = "translate(" + (tx * 100).toFixed(2) + "%," + (ty * 100).toFixed(2) + "%) scale(" + s.toFixed(3) + ")";
      kb.style.setProperty("--dcb-inv", (1 / s).toFixed(4));
      lit = { b: [x0, y0, x1, y1], n: +pins[0].getAttribute("data-i") + 1 };
    }
    badges(kb, s, tx, ty);
    closeUp(scene, kb, lit, s, tx, ty);
  }
  /* The close up shows the lit element whole, as large as its window allows (up to 1.1 times the
     captured pixels, so it stays sharp), left-aligned under its "Close up" label; with nothing lit
     it shows the top of the screen. A funnel joins the lit element in the phone to the window. */
  function closeUp(scene, kb, lit, s, tx, ty) {
    const host = kb.closest(".dcb-lensed");
    if (!host) return;
    const lens = host.querySelector(":scope > .dcb-lens"), win = lens.querySelector(".dcb-lens-win"), pic = lens.querySelector(".dcb-lens-pic");
    const im = kb.querySelector("img"), fun = host.querySelector(":scope > .dcb-lens-fun");
    if (!im || !im.naturalWidth || !win) return;
    const lay = kb.getAttribute("data-l") || "0";
    pic.querySelectorAll("img").forEach((x) => { const on = x.getAttribute("data-l") === lay || (!kb.classList.contains("dcb-layer") && x.getAttribute("data-l") === "0"); if (on !== x.classList.contains("dcb-act")) x.classList.toggle("dcb-act", on); });
    const NW = im.naturalWidth, NH = im.naturalHeight, Wmax = +lens.getAttribute("data-w") || win.clientWidth, H = win.clientHeight;
    let k, cx = 0.5, cy = 0;
    if (lit) {
      const b = lit.b, bw = Math.max(0.01, (b[2] - b[0]) / 100), bh = Math.max(0.01, (b[3] - b[1]) / 100);
      k = Math.min(1.1, 0.9 * Wmax / (bw * NW), 0.76 * H / (bh * NH));
      cx = (b[0] + b[2]) / 200; cy = (b[1] + b[3]) / 200;
    } else {
      // nothing lit yet: the element this screen is about (its first pin), shown without a ring
      const p0 = kb.querySelector(".dcb-boxpin"), b = p0 ? String(p0.getAttribute("data-box") || "").split(",").map(Number) : [];
      if (b.length === 4 && b.every(isFinite) && b[2] > b[0] && b[3] > b[1]) {
        k = Math.min(1.1, 0.9 * Wmax / ((b[2] - b[0] + 2) / 100 * NW), 0.76 * H / ((b[3] - b[1] + 3.2) / 100 * NH));
        cx = (b[0] + b[2]) / 200; cy = (b[1] + b[3]) / 200;
      } else k = Math.min(1.1, Wmax / NW);
    }
    const PW = NW * k, PH = NH * k, W = Math.min(Wmax, PW);
    let lx = W / 2 - cx * PW, ly = cy ? H / 2 - cy * PH : 0;
    lx = Math.max(W - PW, Math.min(0, lx));
    ly = PH > H ? Math.max(H - PH, Math.min(0, ly)) : (H - PH) / 2;
    win.style.width = Math.floor(W) + "px";
    pic.style.width = Math.floor(PW) + "px";
    pic.style.transform = "translate(" + lx.toFixed(1) + "px," + ly.toFixed(1) + "px)";
    // the picture fades out at the window's edges, so words cut by the frame do not read as broken
    const clip = pic.parentNode;
    clip.classList.toggle("dcb-lens-wide", PW > W + 1);
    clip.style.setProperty("--fy", PH > H + 1 ? "9%" : "0%");
    clip.style.setProperty("--fx", PW > W + 1 ? "6%" : "0%");
    lens.classList.toggle("dcb-lit", !!lit);
    const num = lens.querySelector(".dcb-lens-n");
    if (num) num.textContent = lit ? String(lit.n) : "";
    let ring = null;
    if (lit) {
      const b = lit.b, rl = lens.querySelector(".dcb-lens-ring");
      ring = [lx + b[0] / 100 * PW, ly + b[1] / 100 * PH, (b[2] - b[0]) / 100 * PW, (b[3] - b[1]) / 100 * PH];
      rl.style.left = ring[0].toFixed(1) + "px"; rl.style.top = ring[1].toFixed(1) + "px"; rl.style.width = ring[2].toFixed(1) + "px"; rl.style.height = ring[3].toFixed(1) + "px";
    }
    // the funnel: from the lit element where the camera leaves it to the window's left edge
    if (!fun) return;
    host.classList.remove("dcb-funon");
    clearTimeout(host._fun);
    if (!lit) return;
    const draw = () => {
      if (!host.isConnected) return;
      const hr = host.getBoundingClientRect(), si = kb.parentNode.getBoundingClientRect(), wr = win.getBoundingClientRect(), b = lit.b;
      const X = (u) => si.left - hr.left + si.width * Math.max(0, Math.min(1, tx + s * u / 100));
      const Y = (v) => si.top - hr.top + si.height * Math.max(0, Math.min(1, ty + s * v / 100));
      // to the ring in the close up: a small lit element opening out to its large copy
      const ax = X(b[2]), ay0 = Y(b[1]), ay1 = Y(b[3]), bx = wr.left - hr.left + Math.max(0, ring[0]), by0 = wr.top - hr.top + Math.max(0, ring[1]), by1 = wr.top - hr.top + Math.min(wr.height, ring[1] + ring[3]);
      if (!(bx > ax + 4)) return;
      fun.querySelector("polygon").setAttribute("points", [[ax, ay0], [bx, by0], [bx, by1], [ax, ay1]].map((q) => q[0].toFixed(1) + "," + q[1].toFixed(1)).join(" "));
      host.classList.add("dcb-funon");
    };
    if (reduced() || !S.playing) draw(); else host._fun = setTimeout(draw, 650);
  }
  /* Each numbered badge sits outside its element's ring, where it covers none of the words
     around it (measured at capture): above the ring, then below it, then beside it, at its left
     or its right edge, inside the frame. Sizes are in screen pixels: the badge is counter-scaled
     against the camera. */
  function badges(kb, s, tx, ty) {
    const W = kb.offsetWidth, H = kb.offsetHeight;
    if (!W || !H) return;
    const vx0 = -tx * 100 / s, vy0 = -ty * 100 / s, vx1 = vx0 + 100 / s, vy1 = vy0 + 100 / s;
    const px = (v) => v * W * s / 100, py = (v) => v * H * s / 100;
    const ux = (v) => v / (W * s) * 100, uy = (v) => v / (H * s) * 100;   // screen px to per cent of the picture
    kb.querySelectorAll(".dcb-boxpin").forEach((p) => {
      const b = String(p.getAttribute("data-box") || "").split(",").map(Number), lab = p.firstElementChild;
      if (b.length !== 4 || !b.every(isFinite) || !lab) return;
      p.classList.remove("dcb-nolabel");
      if (lab.offsetWidth > px(vx1 - vx0) - 8) p.classList.add("dcb-nolabel");   // wider than the frame: the number alone
      const ex0 = b[0] - 1, ey0 = b[1] - 1.6, ex1 = b[2] + 1, ey1 = b[3] + 1.6;
      const near = String(p.getAttribute("data-near") || "").split(";").map((r) => r.split(",").map(Number)).filter((r) => r.length === 4 && r.every(isFinite));
      // the words inside the lit ring are the element's own: the badge never sits there anyway
      const around = near.filter((r) => !(r[0] >= ex0 - 0.2 && r[0] + r[2] <= ex1 + 0.2 && r[1] >= ey0 - 0.2 && r[1] + r[3] <= ey1 + 0.2));
      const place = () => {
        const bw = ux(lab.offsetWidth), bh = uy(lab.offsetHeight), gx = ux(6), gy = uy(6), mx = ux(3), my = uy(3);
        const fitX = (l) => Math.max(vx0 + mx, Math.min(vx1 - mx - bw, l));
        const cands = [
          [fitX(ex0), ey0 - gy - bh], [fitX(ex1 - bw), ey0 - gy - bh],
          [fitX(ex0), ey1 + gy], [fitX(ex1 - bw), ey1 + gy],
          [ex0 - gx - bw, ey0], [ex1 + gx, ey0], [ex0 - gx - bw, ey1 - bh], [ex1 + gx, ey1 - bh],
        ];
        const tx2 = ux(2), ty2 = uy(2);   // a touch of 2 px or less is not covering
        const cover = (l, t) => around.reduce((a, r) => { const ox = Math.min(l + bw, r[0] + r[2]) - Math.max(l, r[0]), oy = Math.min(t + bh, r[1] + r[3]) - Math.max(t, r[1]);
          return a + (ox > tx2 && oy > ty2 ? ox * oy : 0); }, 0);
        let best = null;
        cands.forEach((c) => {
          const l = c[0], t = c[1];
          if (l < vx0 + mx - 0.01 || l + bw > vx1 - mx + 0.01 || t < vy0 + my - 0.01 || t + bh > vy1 - my + 0.01) return;   // outside the frame
          if (l < ex1 && ex0 < l + bw && t < ey1 && ey0 < t + bh) return;   // on the lit ring
          const c2 = cover(l, t);
          if (!best || c2 < best.c - 1e-6) best = { l: l, t: t, c: c2 };
        });
        return best || { l: fitX(ex0), t: Math.max(vy0 + my, Math.min(vy1 - my - bh, ey0 - gy - bh)), c: Infinity };
      };
      p.classList.remove("dcb-hidebadge");
      let best = place();
      if (best.c > 0 && p.classList.contains("dcb-now")) {
        // where every place for the full label covers words nearby, the number alone (its name is in the legend)
        if (!p.classList.contains("dcb-nolabel")) {
          p.classList.add("dcb-nolabel");
          const alt = place();
          if (alt.c < best.c) best = alt; else { p.classList.remove("dcb-nolabel"); best = place(); }
        }
        // and where even the number would, no badge: the ring, the lit legend and the lit step say which it is
        if (best.c > 0) p.classList.add("dcb-hidebadge");
      }
      p.style.left = pc(best.l) + "%";
      p.style.top = pc(best.t) + "%";
      p.style.setProperty("--bx", "0px");
      p.style.setProperty("--by", "0px");
    });
  }
  /* Word by word: each displayed word lights at its own start time (from the recording
     when there is one, estimated otherwise); the word being said now sits on a PhoenixDX
     red mark. The box holds two lines (three on a phone): a longer sentence steps the
     type down rather than pushing the picture around. */
  function caption(L, into, force) {
    const cc = $(".dcb-cc");
    if (!cc) return;
    cc.classList.toggle("dcb-on", S.cc && !(S.cover && !S.playing));   // nothing marked before the first play
    if (S.ccKey !== L.key || force) {
      S.ccKey = L.key;
      cc.innerHTML = L.words.map((w) => "<span>" + esc(w) + "</span>").join(" ");
      cc.style.fontSize = ""; cc.style.maxWidth = "";
      for (let i = 0; i < 3 && cc.scrollHeight > cc.clientHeight + 2; i++) cc.style.fontSize = (100 - 9 * (i + 1)) + "%";
      if (!BALANCED) balanceLines(cc);
      S.word = -2;
    }
    let cur = -1;
    for (let i = 0; i < L.times.length; i++) { if (L.times[i] <= into + 0.02) cur = i; else break; }
    if (into > L.speak + 0.15) cur = L.words.length;   // the sentence is finished: no current word
    if (cur === S.word) return;
    S.word = cur;
    const sp = cc.children;
    for (let i = 0; i < sp.length; i++) {
      sp[i].className = i < cur || (cur === L.words.length) ? "dcb-said" : i === cur ? "dcb-said dcb-cur" : "";
    }
  }
  /* Captions and headings are balanced (CSS text-wrap: balance), so a line never ends with one
     word left on its own. Where a browser cannot, the box narrows until the last line holds two
     or more words, without adding a line. */
  const BALANCED = !!(window.CSS && CSS.supports && CSS.supports("text-wrap", "balance"));
  function lineTops(box) {
    const tops = [];
    Array.prototype.forEach.call(box.children, (c) => { const t = c.offsetTop; if (!tops.some((x) => Math.abs(x - t) < 3)) tops.push(t); });
    return tops;
  }
  function balanceLines(box) {
    const kids = box.children, n0 = lineTops(box).length;
    if (n0 < 2 || kids.length < 4) return;
    const alone = () => { const lt = kids[kids.length - 1].offsetTop; return Math.abs(kids[kids.length - 2].offsetTop - lt) >= 3; };
    if (!alone()) return;
    const w = box.clientWidth;
    for (let f = 0.96; f > 0.55; f -= 0.04) {
      box.style.maxWidth = Math.floor(w * f) + "px";
      if (lineTops(box).length > n0) { box.style.maxWidth = Math.floor(w * (f + 0.04)) + "px"; break; }
      if (!alone()) break;
    }
  }
  const poster = () => kindOf(CH[0]) === "title";   // the title card is the cover; its call to action sits under the heading
  function overlays() {
    const cov = $(".dcb-cover"), end = $(".dcb-end");
    const covered = S.cover && !S.playing;
    if (cov) { const show = covered && !poster(); if (cov.hidden === show) cov.hidden = !show; }
    if (el.classList.contains("dcb-covered") !== covered) { el.classList.toggle("dcb-covered", covered); fit(); }
    if (end) {
      const show = S.ended && !S.playing;
      if (end.hidden === show) {
        end.hidden = !show;
        el.classList.toggle("dcb-ended", show);
        const a = document.activeElement;
        if (show) { const b = end.querySelector(".dcb-endp"); if (b && (!a || a === document.body || el.contains(a))) b.focus(); }
      }
    }
  }
  /* The chapter "Rehearse the demo chapters" starts from: briefing.json's "rehearse" (a
     chapter id), else the first timeline or screen chapter. */
  function rehearseAt() {
    const want = D.rehearse ? CH.findIndex((c) => c.id === D.rehearse) : -1;
    return want >= 0 ? want : CH.findIndex((c) => kindOf(c) === "timeline" || kindOf(c) === "screen");
  }
  function controls() {
    if (!el) return;
    const p = $(".dcb-play");
    if (p) { p.innerHTML = S.playing ? ICON.pause : ICON.play; p.setAttribute("aria-label", S.playing ? "Pause (Space)" : "Play (Space)"); }
    el.querySelectorAll("[data-rate]").forEach((b) => b.setAttribute("aria-pressed", String(+b.getAttribute("data-rate") === S.rate)));
    const spc = $(".dcb-spc");
    if (spc) { spc.textContent = S.rate + "x"; spc.setAttribute("aria-label", "Speed " + S.rate + " times. Press to change"); }
    const v = $(".dcb-voice");
    if (v) v.setAttribute("aria-pressed", String(S.voice));
    const c = $(".dcb-ccb");
    if (c) c.setAttribute("aria-pressed", String(S.cc));
    // With no voice playing, the captions are the narration: screen readers hear each sentence.
    const cc = $(".dcb-cc");
    if (cc) {
      if (S.voice) { cc.setAttribute("aria-hidden", "true"); cc.removeAttribute("aria-live"); }
      else { cc.removeAttribute("aria-hidden"); cc.setAttribute("aria-live", "polite"); cc.setAttribute("aria-atomic", "true"); }
    }
    const sideOpen = narrowScreen() ? S.sheet : S.side;
    const sb = $(".dcb-sideb");
    if (sb) sb.setAttribute("aria-pressed", String(sideOpen));
    el.classList.toggle("dcb-noside", !S.side);
    el.classList.toggle("dcb-sheet", S.sheet);
    el.classList.toggle("dcb-playing", S.playing);
    const fs = $(".dcb-fsb");
    if (fs) fs.setAttribute("aria-pressed", String(!!document.fullscreenElement));
    overlays();
  }

  const svg = (d, w) => '<svg viewBox="0 0 24 24" width="' + (w || 18) + '" height="' + (w || 18) + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + d + "</svg>";
  const ICON = {
    play: svg('<path d="M8 5.2v13.6L19 12z" fill="currentColor"/>', 20),
    pause: svg('<path d="M8.5 5v14M15.5 5v14" stroke-width="2.6"/>', 20),
    bigplay: svg('<path d="M8.5 5.5v13L19 12z" fill="currentColor"/>', 34),
    restart: svg('<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>'),
    prev: svg('<path d="M6 5v14M18 6l-9 6 9 6z"/>'),
    next: svg('<path d="M18 5v14M6 6l9 6-9 6z"/>'),
    voice: svg('<path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>'),
    open: svg('<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
    rehearse: svg('<path d="M4 6h10M4 12h7M4 18h7"/><path d="M15 12.5v7l5.5-3.5z" fill="currentColor"/>'),
    cc: svg('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M10 10.5a2 2 0 1 0 0 3M16 10.5a2 2 0 1 0 0 3"/>'),
    list: svg('<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>'),
    keys: svg('<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M7.5 14h9"/>'),
    fs: svg('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'),
    x: svg('<path d="M18 6L6 18M6 6l12 12"/>'),
    check: svg('<path d="M5 12.5l4.5 4.5L19 7"/>', 14),
    search: svg('<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>', 16),
    lock: svg('<rect x="4.5" y="10.5" width="15" height="10.5" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>', 13),
  };
  const KEYS = [
    [["Space", "K"], "Play or pause"], [["←", "→"], "Back or forward 10 seconds"], [["J", "L"], "Back or forward 10 seconds"],
    [[",", "."], "Previous or next sentence"], [["[", "]"], "Previous or next chapter"], [["Home", "End"], "Start or end"],
    [["-", "+"], "Slower or faster"], [["C"], "Captions on or off"], [["M"], "Voice on or off (when recorded)"],
    [["T"], "Chapters or transcript"], [["F"], "Full screen"], [["?"], "This list"], [["Esc"], "Close"],
  ];

  /* ---------------------------------------------------------------- open and close */
  function open() {
    if (S.open || !api.present) return;
    S.open = true; S.scene = -1; S.line = -1; S.word = -2; S.ccKey = null; S.announced = -1;
    if (S.t < 0.05) S.cover = true;
    S.saved = S.t < 0.05 ? loadPos() : 0;
    returnFocus = document.activeElement;
    el = document.createElement("div");
    el.className = "dcb-player";
    el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-labelledby", "dcb-ttl");
    const meta = CH.length + " chapters, " + minutes(TOTAL) + (CLIPS ? "" : ", captions only");
    // the end card recaps the closing title: its heading, and its chips as three things to remember
    const last = CH[CH.length - 1], ld = last && kindOf(last) === "title" && last.visual.data && typeof last.visual.data === "object" ? last.visual.data : null;
    const pts = ld && Array.isArray(ld.chips) ? ld.chips.filter((c) => typeof c === "string" && c.trim()).slice(0, 3) : [];
    const rh = rehearseAt();
    const endCard = '<div class="dcb-end" hidden><div class="dcb-end-in" role="group" aria-labelledby="dcb-end-h">' +
      '<div class="dcb-k">That is the briefing</div><h3 id="dcb-end-h">' + esc(ld && ld.heading || "Rehearse once with the prototype, then you are ready.") + "</h3>" +
      (pts.length ? '<p class="dcb-end-l">Remember</p><ol class="dcb-recap">' + pts.map((p, i) => "<li><i>" + (i + 1) + "</i><span>" + esc(p) + "</span></li>").join("") + "</ol>" : "") +
      '<div class="dcb-end-b"><button type="button" class="dcb-endp" data-go="#/welcome">' + ICON.open + "Open the prototype</button>" +
      (rh >= 0 ? '<button type="button" class="dcb-resume" data-act="rehearse" aria-label="Rehearse the demo chapters, from chapter ' + (rh + 1) + ": " + esc(CH[rh].title) + '">' + ICON.rehearse +
        "<span>Rehearse the demo chapters <small>From chapter " + (rh + 1) + ", " + esc(CH[rh].title) + "</small></span></button>" : "") +
      '<button type="button" class="dcb-resume" data-act="restart">' + ICON.restart + 'Watch again</button><button type="button" class="dcb-resume" data-act="close">' + ICON.x + "Close</button></div></div></div>";
    el.innerHTML =
      '<header class="dcb-top"><span class="dcb-brand"><b>PhoenixDX</b><i></i><span id="dcb-ttl">' + esc(D.title || "For PDX briefing") + "</span></span>" +
      '<span class="dcb-int">' + ICON.lock + '<span class="dcb-int-l">Internal: close this before you share your screen</span><span class="dcb-int-s">Internal only</span></span>' +
      '<span class="dcb-cnow"></span>' +
      '<button type="button" class="dcb-x" data-act="close" aria-label="Close the briefing (Esc)">' + ICON.x + "</button></header>" +
      '<div class="dcb-main"><div class="dcb-left">' +
      '<div class="dcb-frame"><div class="dcb-stage" data-act="toggle" role="group" aria-roledescription="chapter picture" aria-label="Chapter picture"></div>' +
      '<div class="dcb-cover" data-act="play" hidden><div class="dcb-cover-in">' +
      '<button type="button" class="dcb-big" data-act="play" aria-label="Play the briefing">' + ICON.bigplay + "</button>" +
      '<b class="dcb-cover-t">Play the briefing</b><span class="dcb-cover-m">' + esc(meta) + "</span>" +
      (S.saved ? '<button type="button" class="dcb-resume" data-act="resume">' + ICON.restart + "Resume at " + fmt(S.saved) + "</button>" : "") +
      "</div></div>" + endCard +
      '<div class="dcb-next" aria-hidden="true"><small>Up next</small><b></b></div></div>' +
      '<div class="dcb-cc" role="region" aria-label="Captions"></div>' +
      '<div class="dcb-bar"><div class="dcb-scrub" role="slider" tabindex="0" aria-label="Position in the briefing" aria-valuemin="0" aria-valuemax="' + Math.round(TOTAL) + '">' +
      '<div class="dcb-segs">' + CH.map((c) => '<span class="dcb-seg" style="flex-grow:' + (c.end - c.start).toFixed(2) + '"><i></i></span>').join("") + "</div>" +
      '<span class="dcb-knob"></span><span class="dcb-tip" hidden></span></div>' +
      '<div class="dcb-ctl">' +
      '<button type="button" data-act="prev" aria-label="Previous chapter ([)">' + ICON.prev + "</button>" +
      '<button type="button" class="dcb-play" data-act="toggle"></button>' +
      '<button type="button" data-act="next" aria-label="Next chapter (])">' + ICON.next + "</button>" +
      '<button type="button" class="dcb-rs" data-act="restart" aria-label="Start again">' + ICON.restart + "</button>" +
      '<span class="dcb-time" aria-hidden="true"><b></b><span> / ' + fmt(TOTAL) + "</span></span>" +
      (CLIPS ? "" : '<span class="dcb-mode" title="This copy has no recorded voice; the captions carry the narration">Captions only</span>') +
      '<span class="dcb-grow"></span>' +
      '<span class="dcb-sp" role="group" aria-label="Speed">' + RATES.map((r) => '<button type="button" data-rate="' + r + '" aria-label="Speed ' + r + ' times">' + r + "x</button>").join("") + "</span>" +
      '<button type="button" class="dcb-spc" data-act="speed"></button>' +
      '<button type="button" class="dcb-ccb" data-act="cc" aria-label="Captions (C)">' + ICON.cc + "</button>" +
      (CLIPS ? '<button type="button" class="dcb-voice" data-act="voice" aria-label="Voice (M)">' + ICON.voice + "</button>" : "") +
      '<button type="button" class="dcb-sideb" data-act="side" aria-label="Chapters and transcript (T)">' + ICON.list + "</button>" +
      '<button type="button" class="dcb-keyb" data-act="keys" aria-label="Keyboard shortcuts (?)">' + ICON.keys + "</button>" +
      (document.fullscreenEnabled ? '<button type="button" class="dcb-fsb" data-act="fs" aria-label="Full screen (F)">' + ICON.fs + "</button>" : "") +
      "</div></div></div>" +
      '<aside class="dcb-side" aria-label="Chapters and transcript"><div class="dcb-tabs" role="tablist" aria-label="Briefing contents">' +
      '<button type="button" role="tab" id="dcb-tab-ch" aria-controls="dcb-pane-ch" aria-selected="true" data-tab="chapters">Chapters<small>' + CH.length + "</small></button>" +
      '<button type="button" role="tab" id="dcb-tab-tx" aria-controls="dcb-pane-tx" aria-selected="false" tabindex="-1" data-tab="tx">Transcript</button>' +
      '<button type="button" class="dcb-sheetx" data-act="side" aria-label="Close the list">' + ICON.x + "</button></div>" +
      '<div class="dcb-list" id="dcb-pane-ch" role="tabpanel" aria-labelledby="dcb-tab-ch" data-pane="chapters">' + CH.map((c, i) =>
        '<button type="button" class="dcb-ch' + (c.part ? " dcb-ch-part" : "") + '" data-ch="' + i + '" title="' + esc(c.title) + '" aria-label="Chapter ' + (i + 1) + ": " + esc(c.title) + ", " + esc(kindLabel(c)) + ", " + fmt(c.end - c.start) + '">' +
        '<span class="dcb-chn"><em>' + (i + 1) + "</em>" + ICON.check + '</span><span class="dcb-cht"><b>' + esc(c.title) + "</b></span>" +
        '<small class="dcb-chd"><em>' + esc(kindLabel(c)) + "</em>" + fmt(c.end - c.start) + '</small><span class="dcb-chp"><i></i></span></button>').join("") + "</div>" +
      '<div class="dcb-txw" id="dcb-pane-tx" role="tabpanel" aria-labelledby="dcb-tab-tx" data-pane="tx" hidden>' +
      '<label class="dcb-find">' + ICON.search + '<input type="search" placeholder="Find in the transcript" aria-label="Find in the transcript" autocomplete="off"><span class="dcb-findn" aria-live="polite"></span></label>' +
      '<div class="dcb-tx">' + CH.map((c, i) => '<section data-c="' + i + '"><h4>' + (i + 1) + ". " + esc(c.title) + "</h4>" +
        c.lines.map((L) => '<p data-l="' + L.n + '" tabindex="-1">' + esc(L.txt) + "</p>").join("") + "</section>").join("") + "</div></div>" +
      '<p class="dcb-help"><span><kbd>Space</kbd> play</span><span><kbd>&larr;</kbd><kbd>&rarr;</kbd> 10 s</span><span><kbd>[</kbd><kbd>]</kbd> chapter</span><span><kbd>?</kbd> all keys</span></p>' +
      "</aside></div>" +
      '<div class="dcb-keys" role="dialog" aria-modal="true" aria-labelledby="dcb-keys-h" hidden><div class="dcb-keys-in"><div class="dcb-keys-top"><h4 id="dcb-keys-h">Keyboard shortcuts</h4>' +
      '<button type="button" class="dcb-x" data-act="keys" aria-label="Close the shortcuts">' + ICON.x + "</button></div><dl>" +
      KEYS.map((k) => "<div><dt>" + k[0].map((x) => "<kbd>" + esc(x) + "</kbd>").join(" ") + "</dt><dd>" + esc(k[1]) + "</dd></div>").join("") + "</dl></div></div>" +
      '<p class="dcb-sr dcb-live-sr" aria-live="polite"></p>';
    document.body.appendChild(el);
    // the clock keeps its width as it passes 10:00, so nothing beside it moves
    const tb = $(".dcb-time b");
    if (tb) tb.style.minWidth = (fmt(TOTAL).length - 0.4) + "ch";
    document.documentElement.classList.add("dcb-lock");
    el.addEventListener("click", onClick);
    wireScrub();
    const inp = $(".dcb-find input");
    if (inp) inp.addEventListener("input", () => find(inp.value));
    el.querySelector(".dcb-tabs").addEventListener("keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault(); e.stopPropagation();
      setTab(S.tab === "tx" ? "chapters" : "tx", true);
    });
    if (S.tab !== "chapters") setTab(S.tab);
    // laid out on the next frame, so a resize that changes the frame again never loops inside the observer
    if (window.ResizeObserver) { ro = new ResizeObserver(() => { cancelAnimationFrame(S.roRaf); S.roRaf = requestAnimationFrame(() => { if (S.open) layout(); }); }); ro.observe($(".dcb-frame")); }
    document.addEventListener("fullscreenchange", controls);
    controls(); layout(); paint(true);
    S.last = performance.now();
    S.raf = requestAnimationFrame(tick);
    S.iv = setInterval(() => step(performance.now()), 250);   // keeps time when frames pause (hidden window)
    setTimeout(() => { const b = $(".dcb-cover:not([hidden]) .dcb-big") || $(".dcb-player.dcb-covered .dcb-cta .dcb-big");
      if (b) b.focus(); else { const p = $(".dcb-play"); if (p) p.focus(); } }, 30);
  }
  function close() {
    if (!S.open) return;
    S.open = false; S.playing = false; stopVoice(); savePos();
    if (S.raf) cancelAnimationFrame(S.raf);
    clearInterval(S.iv); S.raf = 0; S.iv = 0;
    if (ro) { ro.disconnect(); ro = null; }
    document.removeEventListener("fullscreenchange", controls);
    if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(() => { /* already left full screen */ });
    if (el) el.remove();
    el = null; S.keys = false; S.sheet = false;
    document.documentElement.classList.remove("dcb-lock");
    const back = returnFocus && returnFocus.isConnected && returnFocus !== document.body ? returnFocus : launcher;
    if (back && back.focus) back.focus();
  }
  function wireScrub() {
    const sc = $(".dcb-scrub"), tip = $(".dcb-tip");
    const timeAt = (x) => {
      const segs = sc.querySelectorAll(".dcb-seg");
      for (let i = 0; i < segs.length; i++) {
        const r = segs[i].getBoundingClientRect();
        if (x <= r.right + 1.5 || i === segs.length - 1) { const f = Math.max(0, Math.min(1, (x - r.left) / (r.width || 1))); return CH[i].start + f * (CH[i].end - CH[i].start); }
      }
      return 0;
    };
    let drag = false;
    sc.addEventListener("pointerdown", (e) => { drag = true; try { sc.setPointerCapture(e.pointerId); } catch (x) { /* older browsers */ } seek(timeAt(e.clientX)); });
    sc.addEventListener("pointermove", (e) => {
      const t = timeAt(e.clientX);
      if (drag) seek(t);
      if (tip && e.pointerType !== "touch") {
        const L = lineAt(t), r = sc.getBoundingClientRect();
        tip.hidden = false; tip.textContent = (L.ci + 1) + ". " + CH[L.ci].title + "  " + fmt(t);
        tip.style.left = Math.max(tip.offsetWidth / 2, Math.min(r.width - tip.offsetWidth / 2, e.clientX - r.left)) + "px";
      }
    });
    sc.addEventListener("pointerup", () => { drag = false; });
    sc.addEventListener("pointerleave", () => { if (tip) tip.hidden = true; });
  }
  function onClick(e) {
    const t = e.target.closest("[data-act],[data-rate],[data-ch],[data-tab],[data-go],[data-jump],.dcb-step,.dcb-tx p");
    if (!t || !el.contains(t)) return;
    if (t.hasAttribute("data-go")) { e.stopPropagation(); goLive(t.getAttribute("data-go")); return; }
    const j = t.hasAttribute("data-jump") ? t : t.classList.contains("dcb-step") ? t.querySelector("[data-jump]") : null;
    if (j) { e.stopPropagation(); goLine(+j.getAttribute("data-jump")); if (!S.playing) play(); return; }
    if (t.classList.contains("dcb-step")) return;
    if (t.hasAttribute("data-rate")) { setRate(+t.getAttribute("data-rate")); return; }
    if (t.hasAttribute("data-ch")) { goChapter(+t.getAttribute("data-ch")); if (narrowScreen()) { S.sheet = false; } if (!S.playing) play(); else controls(); return; }
    if (t.hasAttribute("data-tab")) { setTab(t.getAttribute("data-tab")); return; }
    if (t.matches(".dcb-tx p")) { const L = LINES[+t.getAttribute("data-l")]; if (L) seek(L.start); return; }
    act(t.getAttribute("data-act"));
  }
  function act(a) {
    if (a === "close") close();
    else if (a === "toggle") toggle();
    else if (a === "play") play();
    else if (a === "resume") { seek(S.saved || 0); play(); }
    else if (a === "prev") { const L = lineAt(S.t); goChapter(L.ci - (S.t - CH[L.ci].start > 2 ? 0 : 1)); }
    else if (a === "next") goChapter(lineAt(S.t).ci + 1);
    else if (a === "restart") { seek(0); play(); }
    else if (a === "rehearse") { const i = rehearseAt(); if (i >= 0) { goChapter(i); play(); } }
    else if (a === "cc") { S.cc = !S.cc; controls(); paint(true); }
    else if (a === "voice") setVoice(!S.voice);
    else if (a === "speed") setRate(RATES[(RATES.indexOf(S.rate) + 1) % RATES.length]);
    else if (a === "side") {
      if (narrowScreen()) S.sheet = !S.sheet; else S.side = !S.side;
      controls();
      if (S.sheet || S.side) setTab(S.tab);
      if (S.sheet) { const c = el.querySelector('.dcb-tabs [aria-selected="true"]'); if (c) c.focus(); }
    } else if (a === "keys") showKeys(!S.keys);
    else if (a === "fs") {
      if (document.fullscreenElement) document.exitFullscreen().catch(() => { /* already left */ });
      else if (el.requestFullscreen) el.requestFullscreen().catch((e) => console.warn("For PDX briefing: full screen was refused.", e));
    }
  }
  /* The shortcuts list pauses the briefing while it is open and carries on when it closes. */
  function showKeys(on) {
    S.keys = !!on;
    const k = $(".dcb-keys");
    if (!k) return;
    k.hidden = !S.keys;
    if (S.keys) {
      if (S.playing) { S.keysResume = true; pause(); }
      S.keysFrom = document.activeElement; const x = k.querySelector(".dcb-x"); if (x) x.focus();
    } else {
      if (S.keysFrom && S.keysFrom.isConnected) S.keysFrom.focus();
      if (S.keysResume) { S.keysResume = false; play(); }
    }
  }
  function setTab(k, focus) {
    S.tab = k;
    el.querySelectorAll(".dcb-tabs [role=tab]").forEach((b) => { const on = b.getAttribute("data-tab") === k; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus(); });
    el.querySelectorAll("[data-pane]").forEach((p) => { p.hidden = p.getAttribute("data-pane") !== k; });
    if (k === "chapters") density();
    const cur = el.querySelector(k === "tx" ? ".dcb-tx p.dcb-cur" : ".dcb-ch.dcb-cur");
    if (cur) { const box = cur.closest(".dcb-tx,.dcb-list"); if (box) box.scrollTop = cur.offsetTop - box.offsetTop - box.clientHeight / 2 + cur.offsetHeight / 2; }
  }
  /* Filter the transcript to the lines that mention what was typed. */
  function find(q) {
    S.find = q = String(q || "").trim();
    const rx = q ? new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi") : null;
    let hits = 0;
    el.querySelectorAll(".dcb-tx section").forEach((sec) => {
      let any = false;
      sec.querySelectorAll("p").forEach((p) => {
        const L = LINES[+p.getAttribute("data-l")];
        const m = !rx || rx.test(L.txt);
        if (rx) rx.lastIndex = 0;
        p.hidden = !m;
        p.innerHTML = rx && m ? esc(L.txt).replace(new RegExp(esc(q).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi"), (x) => "<mark>" + x + "</mark>") : esc(L.txt);
        if (m) { any = true; if (rx) hits++; }
      });
      sec.hidden = !any;
    });
    const n = $(".dcb-findn");
    if (n) n.textContent = q ? hits + (hits === 1 ? " line" : " lines") : "";
  }
  /* Opens the screen the chapter talks about. The briefing keeps its place; the
     launcher brings it back. */
  function goLive(hash) {
    pause(); close();
    if (window.DEMO && typeof window.DEMO.go === "function") window.DEMO.go(hash);
    else location.hash = hash;
  }

  /* ---------------------------------------------------------------- keyboard */
  function onKey(e) {
    if (!S.open || !el) return;
    const k = e.key;
    const typing = e.target && e.target.matches && e.target.matches("input,textarea,select,[contenteditable='true']");
    let hit = true;
    if (S.keys && (k === "Escape" || k === "?")) showKeys(false);
    else if (k === "Escape") {
      if (typing && e.target.value) { e.target.value = ""; find(""); }
      else if (S.sheet) { S.sheet = false; controls(); const b = $(".dcb-sideb"); if (b) b.focus(); }
      else close();
    } else if (k === "Tab") {
      hit = false;
      const root = S.keys ? $(".dcb-keys") : el;
      const f = Array.prototype.filter.call(root.querySelectorAll("button,input,[tabindex='0']"), (x) => !x.closest("[hidden]") && x.offsetParent && x.tabIndex >= 0 && getComputedStyle(x).visibility !== "hidden");
      if (f.length) {
        const i = f.indexOf(document.activeElement);
        if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && (i === f.length - 1 || i < 0)) { e.preventDefault(); f[0].focus(); }
      }
    } else if (typing || e.ctrlKey || e.metaKey || e.altKey) hit = false;
    else if (S.keys) hit = false;
    else if (k === " " || k === "Spacebar" || k === "k" || k === "K") {
      if (e.target && e.target.matches && e.target.matches("button:not(.dcb-play):not(.dcb-big)") && k !== "k" && k !== "K") hit = false;   // Space presses the focused button
      else toggle();
    }
    else if (k === "ArrowRight" || k === "l" || k === "L") seek(S.t + 10);
    else if (k === "ArrowLeft" || k === "j" || k === "J") seek(S.t - 10);
    else if (k === ".") goLine(lineAt(S.t).n + 1);
    else if (k === ",") { const L = lineAt(S.t); goLine(L.n - (S.t - L.start > 1 ? 0 : 1)); }
    else if (k === "]" || k === "PageDown") goChapter(lineAt(S.t).ci + 1);
    else if (k === "[" || k === "PageUp") goChapter(lineAt(S.t).ci - 1);
    else if (k === "Home") seek(0);
    else if (k === "End") seek(TOTAL);
    else if (k === "-" || k === "_" || k === "<") nudgeRate(-1);
    else if (k === "=" || k === "+" || k === ">") nudgeRate(1);
    else if (k === "c" || k === "C") act("cc");
    else if ((k === "m" || k === "M") && CLIPS) act("voice");
    else if (k === "t" || k === "T") { if (narrowScreen() && !S.sheet) { S.sheet = true; controls(); } else if (!narrowScreen() && !S.side) { S.side = true; controls(); } setTab(S.tab === "tx" ? "chapters" : "tx"); }
    else if (k === "f" || k === "F") act("fs");
    else if (k === "?") showKeys(true);
    else hit = false;
    if (hit) e.preventDefault();
    e.stopImmediatePropagation();   // the prototype behind never sees keys while the briefing is open
  }

  /* ---------------------------------------------------------------- launcher */
  function isShot() {
    return /[?&#]shot=1(?:[&#]|$)/.test(location.hash || "") || /[?&]shot=1(?:&|$)/.test(location.search || "") ||
      document.documentElement.classList.contains("dc-shot");
  }
  function syncLauncher() {
    if (isShot()) { if (launcher && launcher.isConnected) launcher.remove(); return; }
    if (!launcher) {
      launcher = document.createElement("button");
      launcher.type = "button";
      launcher.id = "dcb-launcher";
      launcher.className = "dcb-launcher";
      launcher.setAttribute("aria-label", "For PDX: internal briefing for PhoenixDX consultants, " + minutes(TOTAL));
      launcher.title = "Internal briefing for PhoenixDX people. Close it before you share your screen.";
      launcher.innerHTML = "<i aria-hidden=\"true\"></i><span>For PDX</span>";
      launcher.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); open(); });
      document.addEventListener("scroll", placeLauncherSoon, true);
    }
    if (!launcher.isConnected && document.body) { document.body.appendChild(launcher); whenSettled(placeLauncher); }
  }
  /* The launcher never sits on the page's own words or controls. Once the page has settled,
     and after every route change, resize or scroll, it looks at what is under it
     (document.elementsFromPoint), with a little air. The full "For PDX" pill stays where it
     covers nothing at all (in the corner, or a little higher); otherwise it stands up as a
     labelled tab on the window's left edge, still reading "For PDX"; where even that would
     touch words or controls, it closes up to a 28 px round badge, and last to a slim tab on the
     edge. Its name stays in aria-label, and hover or focus opens the badge and the slim tab. */
  let placeT = 0;
  function placeLauncherSoon() { clearTimeout(placeT); placeT = setTimeout(placeLauncher, 450); }
  function whenSettled(fn) {
    let n = 0;
    const wait = () => { if (document.documentElement.getAttribute("data-demo-ready") === "1" || ++n > 50) setTimeout(fn, 400); else setTimeout(wait, 100); };
    wait();
  }
  const INTERACTIVE = "a[href],button,input,select,textarea,summary,[role=button],[role=slider],[role=tab],[role=link],[role=switch],[role=checkbox]";
  /* strict: words, controls or pictures under it; otherwise words and controls only */
  function covers(r0, strict, air) {
    if (!document.elementsFromPoint || !r0.width) return false;
    const m = air == null ? 6 : air, r = { left: r0.left - m, right: r0.right + m, top: r0.top - m, bottom: r0.bottom + m, width: r0.width + 2 * m, height: r0.height + 2 * m };
    const rng = document.createRange();
    for (let i = 0; i <= 4; i++) for (let j = 0; j <= 2; j++) {
      const x = r.left + 2 + (r.width - 4) * i / 4, y = r.top + 2 + (r.height - 4) * j / 2;
      const e = document.elementsFromPoint(x, y).filter((n) => n !== launcher && !launcher.contains(n))[0];
      if (!e || e === document.documentElement || e === document.body) continue;
      if (e.closest(INTERACTIVE)) return true;
      if (strict && (/^(IMG|CANVAS|VIDEO)$/.test(e.tagName) || e.closest("svg"))) return true;
      for (const n of e.childNodes) {
        if (n.nodeType !== 3 || !n.nodeValue.trim()) continue;
        rng.selectNodeContents(n);
        for (const q of rng.getClientRects()) if (q.width && q.left < r.right && r.left < q.right && q.top < r.bottom && r.top < q.bottom) return true;
      }
    }
    return false;
  }
  function launcherClearNow() {
    if (!launcher || !launcher.isConnected) return false;
    const edge = launcher.classList.contains("dcb-edge");
    return !covers(launcher.getBoundingClientRect(), !edge, edge ? 2 : 6);
  }
  function placeLauncher() {
    if (!launcher || !launcher.isConnected || S.open || isShot()) return;
    launcher.classList.remove("dcb-mini", "dcb-edge", "dcb-tab"); launcher.style.bottom = "";
    const box = () => launcher.getBoundingClientRect();
    const base = parseFloat(getComputedStyle(launcher).bottom) || 12;
    const tryUp = (max, strict, air) => { for (let up = 0; up <= max; up += 8) { launcher.style.bottom = up ? (base + up) + "px" : ""; if (!covers(box(), strict, air)) return true; } return false; };
    if (tryUp(48, true)) return;                       // the labelled pill
    launcher.classList.add("dcb-tab");                 // stood up on the left edge, still labelled
    if (tryUp(64, true)) return;
    launcher.classList.replace("dcb-tab", "dcb-mini"); // a round badge
    if (tryUp(64, true)) return;
    launcher.classList.replace("dcb-mini", "dcb-edge");   // a slim tab on the edge: never on words or controls
    if (tryUp(240, false, 2)) return;
    launcher.style.bottom = "";
  }
  function onLocation() {
    if (isShot() && S.open) close();
    syncLauncher();
    placeLauncherSoon();
  }

  function state() {
    const L = lineAt(S.t);
    return { open: S.open, playing: S.playing, t: +S.t.toFixed(3), total: +TOTAL.toFixed(3), rate: S.rate,
      chapter: L.ci, chapterId: CH[L.ci].id, line: L.n, key: L.key, word: S.word, words: L.words.length,
      voice: S.voice, clips: CLIPS, sentences: LINES.length, captions: S.cc, launcher: !!(launcher && launcher.isConnected),
      audio: S.au ? { key: S.auKey, time: +S.au.currentTime.toFixed(3), paused: S.au.paused } : null };
  }

  ready(init);   // last, so every const above is defined before init can run
})();
