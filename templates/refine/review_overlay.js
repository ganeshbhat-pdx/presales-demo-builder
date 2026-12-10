/* Demo Creator review overlay (templates/refine/review_overlay.js), docs/DESIGN.md section 17.2.

   Review copies only: make_review.py inlines this (and review_overlay.css) into a copy of an HTML
   artefact. It never ships in a deliverable. Classic script, no imports, no network.

   What it does: a calm Feedback button bottom right. Feedback mode highlights what you point at;
   click (or Tab to it and press Enter) to drop a numbered pin and type a note (Enter saves, Esc
   cancels). Pins persist in localStorage["dc-review"] as one array shared by every review copy on
   this origin; each pin carries the page and project it belongs to:
     {id, n, page, project, artefact, route, selector, text, tag, rect{x,y,w,h}, at{fx,fy}, viewport{w,h},
      note, ts, updatedAt, status: "open"|"done", doneAt}
   Claude reads them with the javascript tool (templates/refine/read_pins.js) and marks them done.

   One global: window.DCReview. Every id and class starts with "dcr". It never blocks the app:
   nothing is intercepted unless feedback mode is on, and every handler is guarded. */
(function () {
  'use strict';
  if (window.DCReview && window.DCReview.version) { return; }

  var KEY = 'dc-review';
  var VERSION = '1.0';
  var CFG = (window.DCReviewConfig && typeof window.DCReviewConfig === 'object') ? window.DCReviewConfig : {};
  var PAGE = location.pathname;
  var HOOKS = ['data-testid', 'data-test', 'data-qa', 'data-k', 'data-key', 'data-id', 'data-scene',
    'data-section', 'data-screen', 'data-step', 'data-part', 'data-role', 'data-name', 'data-tab'];
  var SKIP_DATA = /^data-(dcr|state|open|active|selected|sel|expanded|flip|autofocus|static|hover|focus|tip|tooltip|anim|motion|style|v|ver|reactid|reactroot|n|i|idx|index|x|y|w|h)$/;
  var NOISE_PARAMS = { shot: 1, replay: 1, focus: 1, r: 1, v: 1, dcr: 1 };
  var ICON = {
    chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/><path d="M12 8v5M9.5 10.5h5"/></svg>',
    list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.2" fill="currentColor"/><circle cx="4.5" cy="12" r="1.2" fill="currentColor"/><circle cx="4.5" cy="18" r="1.2" fill="currentColor"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    tick: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
  };

  var st = {
    picking: false, panel: false, hoverEl: null, kbEl: null, comp: null, route: null,
    queued: false, toastTimer: 0, storageOk: true, mem: null, built: false, lastFocus: null,
    gen: 0, cache: {}, settleT: 0, settleT2: 0, lift: 0, left: false
  };
  var R = {};

  /* ---------- small helpers ---------- */
  function guard(fn) {
    return function () {
      try { return fn.apply(this, arguments); } catch (err) { try { console.warn('[review overlay]', err); } catch (e2) { /* nothing */ } }
    };
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (text != null) { n.textContent = text; }
    return n;
  }
  function inUi(node) { return !!(node && R.root && node.nodeType === 1 && R.root.contains(node)); }
  function clean(s) { return String(s == null ? '' : s).replace(/\s+/g, ' ').trim(); }
  function cut(s, n) { s = clean(s); return s.length > n ? s.slice(0, n - 3).replace(/\s+\S*$/, '') + '...' : s; }
  function now() { return new Date().toISOString(); }
  function newId() { return 'p' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function cssEsc(v) {
    if (window.CSS && CSS.escape) { return CSS.escape(v); }
    return String(v).replace(/[^a-zA-Z0-9_\u00A0-\uFFFF-]/g, function (c) { return '\\' + c; });
  }
  function attrEsc(v) { return String(v).replace(/\\/g, '\\\\').replace(/"/g, '\\"'); }
  function count(sel) { try { return document.querySelectorAll(sel).length; } catch (e) { return -1; } }
  function reduced() { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } }

  /* ---------- storage: every call wrapped; a blocked store falls back to memory ---------- */
  function readAll() {
    var raw = null;
    try { raw = window.localStorage.getItem(KEY); st.storageOk = true; } catch (e) { st.storageOk = false; }
    if (!st.storageOk) { return (st.mem || []).slice(); }
    if (raw == null) { return (st.mem || []).slice(); }
    try { var a = JSON.parse(raw); return Array.isArray(a) ? a : []; } catch (e) { return []; }
  }
  function writeAll(a) {
    st.mem = a.slice();
    try { window.localStorage.setItem(KEY, JSON.stringify(a)); st.storageOk = true; } catch (e) { st.storageOk = false; }
  }
  /* this page's pins: the same address on the same project (projects can share a preview port) */
  function mine(p) { return (!p.page || p.page === PAGE) && (!CFG.project || !p.project || p.project === CFG.project); }
  function pagePins() { return readAll().filter(mine).sort(function (a, b) { return (a.n || 0) - (b.n || 0); }); }
  function update(id, fn) {
    var all = readAll(), hit = null;
    for (var i = 0; i < all.length; i++) { if (all[i] && all[i].id === id) { hit = all[i]; fn(hit, all, i); break; } }
    writeAll(all.filter(Boolean));
    return hit;
  }

  /* ---------- routes: "#/screen?..." is a route; any other hash is a scroll anchor ---------- */
  function decode(h) { try { return decodeURIComponent(h || ''); } catch (e) { return h || ''; } }
  function isRouted(h) { return /^#!?\//.test(h || ''); }
  function routeKey(h) {
    h = decode(h);
    if (!isRouted(h)) { return ''; }
    var m = /^#!?\/([^?]*)(?:\?(.*))?$/.exec(h);
    if (!m) { return h; }
    var path = m[1].replace(/\/+$/, '');
    var parts = (m[2] || '').split('&').filter(function (kv) { return kv && !NOISE_PARAMS[kv.split('=')[0]]; });
    return '#/' + path + (parts.length ? '?' + parts.join('&') : '');
  }
  function screenOf(h) {
    h = decode(h);
    if (!isRouted(h)) { return ''; }
    var m = /^#!?\/([^?]*)/.exec(h);
    return m ? m[1].replace(/\/+$/, '') : '';
  }
  function routeLabel(h) {
    var s = screenOf(h);
    if (!s) { return 'the first screen'; }
    if (/^(welcome|home|start|opening)$/i.test(s)) { return 'the opening page'; }
    var role = /[?&]role=([^&]+)/.exec(decode(h));
    return s.replace(/[-_]+/g, ' ') + (role ? ', as ' + role[1].replace(/[-_]+/g, ' ') : '');
  }

  /* ---------- what an element is and says ---------- */
  var INTERACTIVE = 'a[href],button,input,select,textarea,summary,label,[role="button"],[role="link"],[role="tab"],[role="menuitem"],[role="option"],[role="checkbox"],[role="switch"],[tabindex]:not([tabindex="-1"])';
  function lift(node) {
    if (!node || node.nodeType !== 1) { node = node && node.parentElement; }
    if (!node || node === document.documentElement) { return document.body; }
    var svg = node.closest && node.closest('svg');
    if (svg && svg !== node) { node = svg; }
    if (node.tagName && node.tagName.toLowerCase() === 'svg' && node.parentElement && clean(node.parentElement.textContent).length < 80) { node = node.parentElement; }
    var inter = node.closest && node.closest(INTERACTIVE);
    if (inter && inter !== document.body && inter.contains(node)) {
      var depth = 0, cur = node;
      while (cur && cur !== inter && depth < 4) { cur = cur.parentElement; depth++; }
      if (cur === inter) { node = inter; }
    }
    return node;
  }
  function textOf(node) {
    if (!node) { return ''; }
    var t = '';
    try { t = node.innerText; } catch (e) { t = ''; }
    if (!clean(t)) { t = node.textContent || ''; }
    t = clean(t);
    if (!t) {
      t = clean(node.getAttribute('aria-label') || node.getAttribute('title') || node.getAttribute('alt') ||
        node.getAttribute('placeholder') || ('value' in node && typeof node.value === 'string' ? node.value : ''));
    }
    if (!t) {
      var lab = node.querySelector && node.querySelector('[aria-label],[alt],[title]');
      if (lab) { t = clean(lab.getAttribute('aria-label') || lab.getAttribute('alt') || lab.getAttribute('title')); }
    }
    return cut(t, 140);
  }
  function kindOf(node) {
    if (!node || !node.tagName) { return 'Part of the page'; }
    var t = node.tagName.toLowerCase(), role = (node.getAttribute('role') || '').toLowerCase();
    if (t === 'button' || role === 'button') { return 'Button'; }
    if (t === 'a' || role === 'link') { return 'Link'; }
    if (/^h[1-6]$/.test(t) || role === 'heading') { return 'Heading'; }
    if (t === 'img' || t === 'svg' || t === 'picture' || t === 'canvas' || role === 'img') { return 'Picture'; }
    if (t === 'input' || t === 'select' || t === 'textarea') { return 'Field'; }
    if (t === 'td' || t === 'th') { return 'Table cell'; }
    if (t === 'tr') { return 'Table row'; }
    if (t === 'table') { return 'Table'; }
    if (t === 'li') { return 'List item'; }
    if (t === 'label') { return 'Label'; }
    if (role === 'tab') { return 'Tab'; }
    if (t === 'nav') { return 'Menu'; }
    if (t === 'header') { return 'Header'; }
    if (t === 'footer') { return 'Footer'; }
    if (t === 'p' || t === 'span' || t === 'b' || t === 'strong' || t === 'em' || t === 'small') { return 'Text'; }
    return 'Area';
  }
  function describe(node) {
    var t = textOf(node);
    return kindOf(node) + (t ? ': "' + cut(t, 60) + '"' : '');
  }
  function onWhat(node) {
    var t = textOf(node), k = kindOf(node).toLowerCase();
    if (k === 'part of the page' || k === 'area') { return t ? 'On "' + cut(t, 48) + '"' : 'On this part of the page'; }
    return 'On the ' + k + (t ? ' "' + cut(t, 48) + '"' : '');
  }

  /* ---------- a selector that survives: id, then data hooks, then a nth-of-type path ---------- */
  function goodId(id) {
    return id && !/^dcr/i.test(id) && id.length < 64 && !/\d{4,}/.test(id) && !/^[:_]|[:]/.test(id) && !/^[a-f0-9]{8,}$/i.test(id);
  }
  function hookAttrs(node) {
    var out = [];
    HOOKS.forEach(function (h) { var v = node.getAttribute(h); if (v && v.length < 80) { out.push([h, v]); } });
    var attrs = node.attributes || [];
    for (var i = 0; i < attrs.length; i++) {
      var a = attrs[i];
      if (a.name.indexOf('data-') === 0 && HOOKS.indexOf(a.name) < 0 && !SKIP_DATA.test(a.name) &&
        a.value && a.value.length < 60 && !/[{}\[\]<>]/.test(a.value)) { out.push([a.name, a.value]); }
    }
    return out;
  }
  function stepFor(node) {
    var tag = node.tagName.toLowerCase();
    if (goodId(node.id) && count('#' + cssEsc(node.id)) === 1) { return { s: '#' + cssEsc(node.id), anchor: true, unique: true }; }
    var hooks = hookAttrs(node);
    for (var i = 0; i < hooks.length; i++) {
      var s = tag + '[' + hooks[i][0] + '="' + attrEsc(hooks[i][1]) + '"]';
      var c = count(s);
      if (c === 1) { return { s: s, anchor: true, unique: true }; }
    }
    var par = node.parentElement, idx = 1, same = 0;
    if (par) {
      for (var k = 0; k < par.children.length; k++) {
        var sib = par.children[k];
        if (sib.tagName === node.tagName) { same++; if (sib === node) { idx = same; } }
      }
    }
    var base = hooks.length ? tag + '[' + hooks[0][0] + '="' + attrEsc(hooks[0][1]) + '"]' : tag;
    if (same > 1) { base += ':nth-of-type(' + idx + ')'; }
    return { s: base, anchor: !!hooks.length, unique: false };
  }
  function selectorFor(node) {
    if (!node || node.nodeType !== 1) { return ''; }
    if (node === document.body) { return 'body'; }
    if (node === document.documentElement) { return 'html'; }
    var parts = [], cur = node, guardN = 0;
    while (cur && cur.nodeType === 1 && cur !== document.body && cur !== document.documentElement && guardN < 40) {
      var step = stepFor(cur);
      parts.unshift(step.s);
      if (step.unique && parts.length === 1) { return step.s; }
      var sel = parts.join(' > ');
      if (step.anchor && count(sel) === 1) { return sel; }
      cur = cur.parentElement; guardN++;
    }
    var full = 'body > ' + parts.join(' > ');
    return count(full) === 1 ? full : parts.join(' > ');
  }

  /* ---------- find a pin's element again ---------- */
  function sameText(a, b) {
    a = clean(a).toLowerCase(); b = clean(b).toLowerCase();
    if (!a || !b) { return false; }
    var n = Math.min(a.length, b.length, 40);
    return a.slice(0, n) === b.slice(0, n);
  }
  function byText(pin) {
    if (!pin.text || !pin.tag) { return null; }
    var list;
    try { list = document.querySelectorAll(pin.tag); } catch (e) { return null; }
    if (list.length > 4000) { return null; }
    var hits = [], probe = clean(pin.text).replace(/\.\.\.$/, '').slice(0, 24).toLowerCase();
    for (var i = 0; i < list.length && hits.length < 3; i++) {
      var tc = (list[i].textContent || '').replace(/\s+/g, ' ').toLowerCase();
      if (probe && tc.indexOf(probe) < 0) { continue; }
      if (!inUi(list[i]) && textOf(list[i]) === pin.text) { hits.push(list[i]); }
    }
    return hits.length === 1 ? hits[0] : null;
  }
  function locate(pin) {
    var c = st.cache[pin.id];
    if (c && c.gen === st.gen && c.sel === pin.selector && (!c.node || c.node.isConnected)) { return c.node; }
    var node = findNode(pin);
    st.cache[pin.id] = { gen: st.gen, sel: pin.selector, node: node };
    return node;
  }
  function findNode(pin) {
    var node = null;
    try { node = pin.selector ? document.querySelector(pin.selector) : null; } catch (e) { node = null; }
    if (node && inUi(node)) { node = null; }
    if (node && pin.text && !sameText(textOf(node), pin.text) && /nth-of-type/.test(pin.selector || '')) {
      var alt = byText(pin);
      if (alt) { node = alt; }
    }
    if (!node) { node = byText(pin); }
    return node;
  }
  function visibleRect(node) {
    if (!node || !node.isConnected) { return null; }
    var r = node.getBoundingClientRect();
    if (r.width < 1 && r.height < 1) { return null; }
    return r;
  }
  function onThisView(pin) {
    var cur = location.hash;
    if (routeKey(pin.route) === routeKey(cur)) { return true; }
    if (screenOf(pin.route) && screenOf(pin.route) === screenOf(cur)) {
      var n = locate(pin);
      return !!(n && sameText(textOf(n), pin.text));
    }
    return false;
  }

  /* ---------- building the overlay ---------- */
  function ensureStyle() {
    if (document.getElementById('dcr-style')) { return; }
    var src = CFG.cssHref || '';
    if (!src) {
      var me = document.currentScript || document.querySelector('script[src*="review_overlay"]');
      if (me && me.src) { src = me.src.replace(/\.js(\?.*)?$/, '.css'); }
    }
    if (src) {
      var link = el('link'); link.rel = 'stylesheet'; link.href = src; link.id = 'dcr-style';
      (document.head || document.documentElement).appendChild(link);
    }
  }
  function build() {
    if (st.built) { return; }
    ensureStyle();
    var root = el('div'); root.id = 'dcr-root'; root.setAttribute('data-dc-review', VERSION);
    R.root = root;
    R.layer = el('div', 'dcr-layer'); R.layer.setAttribute('aria-hidden', 'false');
    R.hl = el('div', 'dcr-hl'); R.hl.setAttribute('aria-hidden', 'true');
    R.hlLabel = el('span', 'dcr-hl-label'); R.hl.appendChild(R.hlLabel);
    R.layer.appendChild(R.hl);
    R.pins = el('div', 'dcr-pins'); R.layer.appendChild(R.pins);

    R.hint = el('div', 'dcr-hint dcr-ui'); R.hint.hidden = true; R.hint.setAttribute('aria-hidden', 'true');
    R.hint.innerHTML = '<span class="dcr-wide"><b>Click anything to pin a note.</b> Or Tab to it and press <span class="dcr-kbd">Enter</span>. <span class="dcr-kbd">Esc</span> to stop.</span>' +
      '<span class="dcr-narrow"><b>Tap anything to pin a note.</b> Tap Feedback again to stop.</span>';

    R.dock = el('div', 'dcr-dock dcr-ui');
    R.tag = el('span', 'dcr-tag', CFG.label || 'REVIEW COPY');
    R.tag.title = 'This is a review copy. Your notes stay in this browser; the real file is not changed.';
    R.notes = el('button', 'dcr-notes'); R.notes.type = 'button'; R.notes.hidden = true;
    R.notes.setAttribute('aria-expanded', 'false'); R.notes.setAttribute('aria-controls', 'dcr-panel');
    R.notes.innerHTML = ICON.list + '<span>Notes</span>';
    R.count = el('span', 'dcr-count', '0'); R.notes.appendChild(R.count);
    R.fab = el('button', 'dcr-fab'); R.fab.type = 'button'; R.fab.setAttribute('aria-pressed', 'false');
    R.fab.innerHTML = '<span class="dcr-fab-ic">' + ICON.chat + '</span><span class="dcr-dot"></span><span>Feedback</span>';
    R.dock.appendChild(R.tag); R.dock.appendChild(R.notes); R.dock.appendChild(R.fab);

    R.panel = el('section', 'dcr-panel dcr-ui'); R.panel.id = 'dcr-panel'; R.panel.hidden = true;
    R.panel.setAttribute('role', 'region'); R.panel.setAttribute('aria-labelledby', 'dcr-p-title');
    var head = el('div', 'dcr-p-head');
    var ht = el('div'); ht.style.flex = '1'; ht.style.minWidth = '0';
    var h2 = el('h2', 'dcr-p-title', 'Your notes'); h2.id = 'dcr-p-title'; h2.tabIndex = -1; R.pTitle = h2;
    R.sub = el('span', 'dcr-p-sub', '');
    ht.appendChild(h2); ht.appendChild(R.sub);
    R.close = el('button', 'dcr-x'); R.close.type = 'button'; R.close.setAttribute('aria-label', 'Close the notes');
    R.close.innerHTML = ICON.x;
    head.appendChild(ht); head.appendChild(R.close);
    R.pHint = el('p', 'dcr-p-hint', 'Feedback is on: click anything on the page to pin a note. Esc stops.'); R.pHint.hidden = true;
    R.body = el('div', 'dcr-p-body');
    R.foot = el('div', 'dcr-p-foot', '');
    R.panel.appendChild(head); R.panel.appendChild(R.pHint); R.panel.appendChild(R.body); R.panel.appendChild(R.foot);

    R.comp = el('div', 'dcr-composer dcr-ui'); R.comp.hidden = true;
    R.comp.setAttribute('role', 'dialog'); R.comp.setAttribute('aria-modal', 'false'); R.comp.setAttribute('aria-labelledby', 'dcr-c-title');
    var ch = el('div', 'dcr-c-head');
    R.cN = el('span', 'dcr-n', '1'); R.cN.setAttribute('aria-hidden', 'true');
    R.cTitle = el('span', 'dcr-c-title', 'Pin 1'); R.cTitle.id = 'dcr-c-title';
    R.cOn = el('span', 'dcr-c-on', '');
    ch.appendChild(R.cN); ch.appendChild(R.cTitle); ch.appendChild(R.cOn);
    R.input = el('textarea', 'dcr-input'); R.input.rows = 3; R.input.setAttribute('aria-label', 'Your note');
    R.input.placeholder = 'What should change here?';
    var cf = el('div', 'dcr-c-foot');
    R.keys = el('span', 'dcr-c-keys', 'Enter saves, Esc cancels');
    R.cCancel = el('button', 'dcr-btn', 'Cancel'); R.cCancel.type = 'button';
    R.cSave = el('button', 'dcr-btn dcr-primary', 'Save'); R.cSave.type = 'button';
    cf.appendChild(R.keys); cf.appendChild(R.cCancel); cf.appendChild(R.cSave);
    R.comp.appendChild(ch); R.comp.appendChild(R.input); R.comp.appendChild(cf);

    R.toast = el('div', 'dcr-toast dcr-ui'); R.toast.hidden = true; R.toast.setAttribute('role', 'status');
    R.sr = el('div', 'dcr-sr'); R.sr.setAttribute('aria-live', 'polite');

    root.appendChild(R.layer); root.appendChild(R.hint); root.appendChild(R.dock); root.appendChild(R.panel);
    root.appendChild(R.comp); root.appendChild(R.toast); root.appendChild(R.sr);
    document.body.appendChild(root);
    st.built = true;
    wire();
  }
  function syncHint() { if (R.hint) { R.hint.hidden = !st.picking || st.panel || !!st.comp; } if (R.pHint) { R.pHint.hidden = !st.picking; } }
  function say(msg) { if (R.sr) { R.sr.textContent = ''; setTimeout(function () { R.sr.textContent = msg; }, 30); } }

  /* ---------- feedback mode ---------- */
  function setPicking(on) {
    on = !!on;
    if (st.picking === on) { return; }
    st.picking = on;
    document.documentElement.classList.toggle('dcr-picking', on);
    R.fab.setAttribute('aria-pressed', on ? 'true' : 'false');
    syncHint();
    schedule();
    if (!on) { st.hoverEl = null; st.kbEl = null; if (!st.comp) { showHl(null); } }
    say(on ? 'Feedback is on. Click anything to pin a note, or Tab to it and press Enter. Escape stops.' : 'Feedback is off.');
  }
  function showHl(node, locked) {
    var r = node ? visibleRect(node) : null;
    if (!r) { R.hl.classList.remove('dcr-show'); return; }
    var s = R.hl.style;
    s.left = Math.round(r.left - 2) + 'px'; s.top = Math.round(r.top - 2) + 'px';
    s.width = Math.round(r.width + 4) + 'px'; s.height = Math.round(r.height + 4) + 'px';
    R.hlLabel.textContent = describe(node);
    R.hl.classList.toggle('dcr-below', r.top < 34);
    R.hl.classList.toggle('dcr-locked', !!locked);
    R.hl.classList.add('dcr-show');
  }

  /* ---------- pins on the page ---------- */
  function pinPoint(pin, node) {
    var r = node ? visibleRect(node) : null;
    var fx = pin.at && isFinite(pin.at.fx) ? pin.at.fx : 0, fy = pin.at && isFinite(pin.at.fy) ? pin.at.fy : 0;
    if (r) { return { x: r.left + fx * r.width, y: r.top + fy * r.height, r: r }; }
    return null;
  }
  function drawPins() {
    var pins = pagePins(), seen = {};
    var vw = window.innerWidth, vh = window.innerHeight;
    pins.forEach(function (pin) {
      var here = onThisView(pin);
      var node = here ? locate(pin) : null;
      var pt = here ? pinPoint(pin, node) : null;
      var b = R.pins.querySelector('[data-dcr-pin="' + attrEsc(pin.id) + '"]');
      if (!pt || pt.x < -14 || pt.y < -14 || pt.x > vw + 14 || pt.y > vh + 14) { if (b) { b.hidden = true; } return; }
      if (!b) {
        b = el('button', 'dcr-pin'); b.type = 'button'; b.setAttribute('data-dcr-pin', pin.id);
        R.pins.appendChild(b);
      }
      seen[pin.id] = 1;
      b.hidden = false;
      var done = pin.status === 'done';
      b.classList.toggle('dcr-done', done);
      if (b.getAttribute('data-n') !== String(pin.n) + (done ? 'd' : '')) {
        b.setAttribute('data-n', String(pin.n) + (done ? 'd' : ''));
        if (done) { b.innerHTML = ICON.tick; } else { b.textContent = String(pin.n); }
      }
      b.setAttribute('aria-label', 'Pin ' + pin.n + (done ? ', done' : '') + ': ' + cut(pin.note, 90) + '. Press to edit.');
      b.title = 'Pin ' + pin.n + (done ? ' (done)' : '') + ': ' + cut(pin.note, 120);
      var x = Math.max(4, Math.min(vw - 32, pt.x - 4)), y = Math.max(4, Math.min(vh - 32, pt.y - 28));
      b.style.left = Math.round(x) + 'px'; b.style.top = Math.round(y) + 'px';
    });
    Array.prototype.slice.call(R.pins.querySelectorAll('[data-dcr-pin]')).forEach(function (b) {
      var id = b.getAttribute('data-dcr-pin');
      if (!seen[id] && !b.hidden) { b.hidden = true; }
      if (!pins.some(function (p) { return p.id === id; })) { b.parentNode.removeChild(b); }
    });
    if (st.comp && st.comp.draft) { drawDraft(); }
  }
  function drawDraft() {
    var c = st.comp, r = c.node ? visibleRect(c.node) : null;
    var b = R.pins.querySelector('[data-dcr-pin="draft"]');
    if (!r) { if (b) { b.hidden = true; } return; }
    if (!b) {
      b = el('button', 'dcr-pin dcr-draft dcr-new'); b.type = 'button'; b.setAttribute('data-dcr-pin', 'draft');
      b.tabIndex = -1; b.setAttribute('aria-hidden', 'true'); R.pins.appendChild(b);
    }
    b.hidden = false; b.textContent = String(c.n);
    var x = r.left + c.at.fx * r.width - 4, y = r.top + c.at.fy * r.height - 28;
    b.style.left = Math.round(Math.max(4, Math.min(window.innerWidth - 32, x))) + 'px';
    b.style.top = Math.round(Math.max(4, Math.min(window.innerHeight - 32, y))) + 'px';
    showHl(c.node, true);
  }
  function removeDraft() {
    var b = R.pins.querySelector('[data-dcr-pin="draft"]');
    if (b) { b.parentNode.removeChild(b); }
  }
  /* never sit on the page's own buttons. A control that stays put (in a fixed or sticky bar, or on
     a page that does not scroll) under the bottom right corner moves the dock: to the bottom left
     when that is clear, else up and clear of it. Scrolling content is not a reason to move. */
  function stuck(n, still) {
    if (still) { return true; }
    for (var i = 0; n && n !== document.body && i < 8; i++, n = n.parentElement) {
      var pos = getComputedStyle(n).position;
      if (pos === 'fixed' || pos === 'sticky') { return true; }
    }
    return false;
  }
  function covered(left, lift, w, h, edge, still) {
    var vw = window.innerWidth, vh = window.innerHeight, hits = [], top = vh;
    var x0 = left ? edge : vw - edge - w, y0 = vh - edge - lift - h;
    for (var i = 0; i < 6; i++) {
      for (var j = 0; j < 2; j++) {
        var list = document.elementsFromPoint(x0 + (i + 0.5) * w / 6, y0 + (j + 0.5) * h / 2) || [];
        for (var k = 0; k < list.length; k++) {
          var e = list[k];
          if (inUi(e) || e === R.root) { continue; }
          var hit = e.closest && e.closest(INTERACTIVE);
          if (hit && hit !== document.body && hits.indexOf(hit) < 0 && stuck(hit, still)) {
            hits.push(hit); top = Math.min(top, hit.getBoundingClientRect().top);
          }
          break;
        }
      }
    }
    return { n: hits.length, top: top };
  }
  function avoid() {
    if (!document.elementsFromPoint) { return; }
    var vw = window.innerWidth, vh = window.innerHeight, edge = vw <= 640 ? 10 : 16;
    var w = Math.max(200, R.dock.offsetWidth || 240), h = R.dock.offsetHeight || 42;
    var still = document.documentElement.scrollHeight <= vh + 2;
    var best = { left: false, lift: 0 }, here = covered(false, 0, w, h, edge, still);
    if (here.n) {
      var lift = Math.max(0, Math.min(Math.round(vh * 0.4), Math.round(vh - here.top - edge + 10)));
      var opts = [{ left: true, lift: 0 }, { left: false, lift: lift }];
      var score = here.n;
      for (var i = 0; i < opts.length && score; i++) {
        if (opts[i].left && vw <= 640) { continue; }
        var c = covered(opts[i].left, opts[i].lift, w, h, edge, still);
        if (c.n < score) { score = c.n; best = opts[i]; }
      }
    }
    if (best.lift !== st.lift) { st.lift = best.lift; R.root.style.setProperty('--dcr-lift', best.lift + 'px'); }
    if (best.left !== st.left) { st.left = best.left; R.root.classList.toggle('dcr-left', best.left); }
  }
  function place() {
    st.queued = false;
    if (!st.built) { return; }
    avoid();
    if (location.hash !== st.route) { st.route = location.hash; if (st.panel) { renderList(); } }
    drawPins();
    if (!R.hint.hidden) {
      var fr = R.fab.getBoundingClientRect(), hr = R.hint.getBoundingClientRect();
      R.hint.style.setProperty('--dcr-arrow-x', Math.round(Math.max(12, Math.min(hr.width - 24, fr.left + fr.width / 2 - hr.left - 6))) + 'px');
    }
    if (st.picking && !st.comp) { showHl(st.kbEl || st.hoverEl); }
    if (st.comp) { positionComposer(); }
    refreshCount();
  }
  function schedule() {
    if (st.queued) { return; }
    st.queued = true;
    var ran = false;
    var run = guard(function () { if (ran) { return; } ran = true; place(); });
    /* the next frame, or soon after when frames are throttled (a hidden or background pane) */
    if (window.requestAnimationFrame) { window.requestAnimationFrame(run); }
    setTimeout(run, 64);
  }
  function settleSoon() {
    st.gen++;
    schedule();
    clearTimeout(st.settleT); clearTimeout(st.settleT2);
    st.settleT = setTimeout(function () { st.gen++; schedule(); st.settleT2 = setTimeout(function () { st.gen++; schedule(); }, 440); }, 280);
  }

  /* ---------- the composer ---------- */
  function openComposer(opts) {
    st.lastFocus = opts.returnTo || document.activeElement;
    st.comp = opts;
    R.cN.textContent = String(opts.n);
    R.cTitle.textContent = (opts.pin ? 'Edit pin ' : 'Pin ') + opts.n;
    R.cOn.textContent = opts.label || '';
    R.cOn.title = opts.label || '';
    R.input.value = opts.pin ? (opts.pin.note || '') : '';
    R.keys.textContent = 'Enter saves, Esc cancels';
    R.keys.classList.remove('dcr-warn');
    R.comp.hidden = false;
    syncHint();
    positionComposer();
    if (opts.draft) { drawDraft(); }
    try { R.input.focus({ preventScroll: true }); } catch (e) { R.input.focus(); }
    R.input.setSelectionRange(R.input.value.length, R.input.value.length);
  }
  function positionComposer() {
    var c = st.comp; if (!c) { return; }
    if (window.innerWidth <= 640) { R.comp.style.left = ''; R.comp.style.top = ''; return; }
    var W = 320, H = R.comp.offsetHeight || 170, vw = window.innerWidth, vh = window.innerHeight - st.lift, x, y;
    var r = c.node ? visibleRect(c.node) : null;
    if (r) {
      /* keep what is being pinned in sight: below it, else above it, else beside the pin */
      var px = r.left + c.at.fx * r.width, py = r.top + c.at.fy * r.height;
      x = px - 24;
      if (r.bottom + 12 + H <= vh - 76) { y = r.bottom + 12; }
      else if (r.top - 12 - H >= 12) { y = r.top - 12 - H; }
      else {
        y = py + 12; x = px + 16;
        if (x + W > vw - 12) { x = px - W - 16; }
        if (y + H > vh - 76) { y = py - H - 20; }
      }
    } else if (c.from && c.from.getBoundingClientRect) {
      var fr = c.from.getBoundingClientRect();
      x = Math.max(12, fr.left - W - 12); y = Math.max(12, Math.min(vh - H - 76, fr.top - 10));
    } else { x = vw - W - 24; y = vh - H - 140; }
    R.comp.style.left = Math.round(Math.max(12, Math.min(vw - W - 12, x))) + 'px';
    R.comp.style.top = Math.round(Math.max(12, Math.min(vh - H - 12, y))) + 'px';
  }
  function closeComposer(focusBack) {
    if (!st.comp) { return; }
    var back = st.lastFocus;
    st.comp = null;
    R.comp.hidden = true;
    syncHint();
    removeDraft();
    showHl(st.picking ? (st.kbEl || null) : null);
    if (focusBack !== false && back && back.focus && document.contains(back) && back !== document.body) {
      try { back.focus({ preventScroll: true }); } catch (e) { /* nothing */ }
    }
    schedule();
  }
  function saveComposer() {
    var c = st.comp; if (!c) { return; }
    var note = R.input.value.replace(/\s+$/, '').replace(/^\s+/, '');
    if (!note) {
      R.keys.textContent = 'Type a note first, or Esc to cancel';
      R.keys.classList.add('dcr-warn');
      R.input.focus();
      return;
    }
    if (c.pin) {
      update(c.pin.id, function (p) { p.note = note; p.updatedAt = now(); });
      closeComposer();
      say('Pin ' + c.n + ' updated.');
    } else {
      var pin = makePin(c.node, c.at, note, c.n);
      var all = readAll(); all.push(pin); writeAll(all);
      closeComposer(true);
      say('Pin ' + pin.n + ' saved.' + (st.picking ? ' Click the next thing, or Esc to stop.' : ''));
      flashNew(pin.id);
    }
    renderList(); schedule();
  }
  function flashNew(id) {
    schedule();
    setTimeout(function () {
      var b = R.pins.querySelector('[data-dcr-pin="' + attrEsc(id) + '"]');
      if (b && !reduced()) { b.classList.add('dcr-new'); setTimeout(function () { b.classList.remove('dcr-new'); }, 400); }
    }, 20);
  }
  function nextN() {
    var n = 0; pagePins().forEach(function (p) { n = Math.max(n, p.n || 0); }); return n + 1;
  }
  function makePin(node, at, note, n) {
    var r = node.getBoundingClientRect();
    return {
      id: newId(), n: n || nextN(), page: PAGE, project: CFG.project || null, artefact: CFG.artefact || null, stage: CFG.stage || null,
      route: location.hash || '', selector: selectorFor(node), text: textOf(node), tag: node.tagName.toLowerCase(),
      rect: { x: Math.round(r.left + window.scrollX), y: Math.round(r.top + window.scrollY), w: Math.round(r.width), h: Math.round(r.height) },
      at: { fx: Math.round(at.fx * 1000) / 1000, fy: Math.round(at.fy * 1000) / 1000 },
      viewport: { w: window.innerWidth, h: window.innerHeight },
      note: note, ts: now(), updatedAt: now(), status: 'open'
    };
  }
  function startPin(node, clientX, clientY, returnTo) {
    node = lift(node);
    if (!node || inUi(node)) { return; }
    var r = node.getBoundingClientRect();
    var at = { fx: 0, fy: 0 };
    if (clientX != null && r.width > 0 && r.height > 0) {
      at.fx = Math.max(0, Math.min(1, (clientX - r.left) / r.width));
      at.fy = Math.max(0, Math.min(1, (clientY - r.top) / r.height));
    } else {
      at.fx = Math.min(1, 12 / Math.max(1, r.width)); at.fy = 0;
    }
    openComposer({ node: node, at: at, n: nextN(), draft: true, label: onWhat(node), returnTo: returnTo });
  }
  function editPin(id, from) {
    var pin = null; pagePins().forEach(function (p) { if (p.id === id) { pin = p; } });
    if (!pin) { return; }
    var node = onThisView(pin) ? locate(pin) : null;
    openComposer({ pin: pin, node: node, at: pin.at || { fx: 0, fy: 0 }, n: pin.n, label: node ? onWhat(node) : (pin.text ? 'On "' + cut(pin.text, 48) + '"' : ''), from: from, returnTo: from || document.activeElement });
  }

  /* ---------- the notes list ---------- */
  function refreshCount() {
    var pins = pagePins(), open = pins.filter(function (p) { return p.status !== 'done'; }).length;
    R.notes.hidden = pins.length === 0 && !st.panel;
    R.count.textContent = String(open);
    R.count.classList.toggle('dcr-zero', open === 0);
    R.notes.setAttribute('aria-label', 'Notes, ' + open + ' open' + (pins.length - open ? ', ' + (pins.length - open) + ' done' : ''));
  }
  function setPanel(on) {
    st.panel = !!on;
    R.panel.hidden = !st.panel;
    syncHint();
    R.notes.setAttribute('aria-expanded', st.panel ? 'true' : 'false');
    if (st.panel) { renderList(); }
    refreshCount();
  }
  function itemFor(pin, here) {
    var li = el('li', 'dcr-item' + (pin.status === 'done' ? ' dcr-done' : ''));
    li.setAttribute('data-dcr-item', pin.id);
    var n = el('span', 'dcr-n'); n.setAttribute('aria-hidden', 'true');
    if (pin.status === 'done') { n.innerHTML = ICON.tick; } else { n.textContent = String(pin.n); }
    var note = el('p', 'dcr-note', pin.note || '');
    if (pin.status === 'done') { var bd = el('span', 'dcr-badge', 'Done'); note.appendChild(bd); }
    var found = here && !!visibleRect(locate(pin));
    var where = el('p', 'dcr-where', (pin.text ? 'On "' + cut(pin.text, 60) + '"' : 'On this page') + (here ? '' : ', ' + routeLabel(pin.route)) +
      (here && !found ? ' (not on the page right now)' : ''));
    var acts = el('div', 'dcr-acts');
    var lab = 'pin ' + pin.n;
    function act(text, cls, aria, fn) {
      var b = el('button', 'dcr-act' + (cls ? ' ' + cls : ''), text); b.type = 'button'; b.setAttribute('aria-label', aria);
      b.addEventListener('click', guard(function (e) { e.preventDefault(); fn(b); }));
      acts.appendChild(b);
    }
    if (here && found) { act('Show', '', 'Show ' + lab + ' on the page', function () { showPin(pin.id); }); }
    else if (isRouted(pin.route)) { act('Go there', '', 'Go to the screen of ' + lab, function () { goTo(pin); }); }
    act('Edit', '', 'Edit ' + lab, function (b) { editPin(pin.id, b); });
    if (pin.status === 'done') { act('Reopen', '', 'Reopen ' + lab, function () { setStatus([pin.id], 'open'); }); }
    act('Delete', 'dcr-danger', 'Delete ' + lab, function () { removePin(pin.id); });
    li.appendChild(n); li.appendChild(note); li.appendChild(where); li.appendChild(acts);
    li.addEventListener('mouseenter', guard(function () { if (here && !st.comp) { var nd = locate(pin); if (nd) { showHl(nd); } } }));
    li.addEventListener('mouseleave', guard(function () { if (!st.comp && !st.picking) { showHl(null); } }));
    return li;
  }
  function renderList() {
    if (!st.built) { return; }
    var pins = pagePins(), here = [], there = [];
    pins.forEach(function (p) { (onThisView(p) ? here : there).push(p); });
    var open = pins.filter(function (p) { return p.status !== 'done'; }).length;
    R.sub.textContent = pins.length ? open + ' open' + (pins.length - open ? ', ' + (pins.length - open) + ' done' : '') : 'No notes yet';
    R.body.textContent = '';
    if (!pins.length) {
      R.body.appendChild(el('p', 'dcr-empty', 'Press Feedback, then click anything on the page to pin a note. You can also just type your notes in the chat.'));
    }
    if (here.length) {
      if (there.length) { R.body.appendChild(el('p', 'dcr-group', isRouted(location.hash) ? 'ON THIS SCREEN' : 'ON THIS PAGE')); }
      var ol = el('ol', 'dcr-list'); here.forEach(function (p) { ol.appendChild(itemFor(p, true)); }); R.body.appendChild(ol);
    }
    if (there.length) {
      R.body.appendChild(el('p', 'dcr-group', 'ON OTHER SCREENS'));
      var ol2 = el('ol', 'dcr-list'); there.forEach(function (p) { ol2.appendChild(itemFor(p, false)); }); R.body.appendChild(ol2);
    }
    R.foot.textContent = st.storageOk ?
      'Notes are kept in this browser. Tell Claude when you are ready and it reads them.' :
      'This browser will not keep notes after a reload. Tell Claude your notes in the chat too.';
  }
  function showPin(id) {
    var pin = null; pagePins().forEach(function (p) { if (p.id === id) { pin = p; } });
    var node = pin && locate(pin);
    if (!node) { return; }
    try { node.scrollIntoView({ block: 'center', behavior: reduced() ? 'auto' : 'smooth' }); } catch (e) { node.scrollIntoView(); }
    showHl(node, true);
    settleSoon();
    setTimeout(function () { if (!st.comp && !st.picking) { showHl(null); } }, 3200);
  }
  function goTo(pin) {
    if (!isRouted(pin.route)) { return; }
    location.hash = pin.route;
    settleSoon();
  }
  function setStatus(ids, status) {
    var n = 0, all = readAll();
    all.forEach(function (p) {
      if (p && ids.indexOf(p.id) >= 0 && p.status !== status) {
        p.status = status; p.updatedAt = now(); n++;
        if (status === 'done') { p.doneAt = now(); } else { delete p.doneAt; }
      }
    });
    writeAll(all);
    renderList(); schedule();
    return n;
  }
  function removePin(id) {
    var all = readAll(), gone = null, at = -1;
    all.forEach(function (p, i) { if (p && p.id === id) { gone = p; at = i; } });
    if (!gone) { return; }
    all.splice(at, 1); writeAll(all);
    renderList(); schedule();
    toast('Pin ' + gone.n + ' deleted.', 'Undo', function () {
      var a = readAll(); a.splice(Math.min(at, a.length), 0, gone); writeAll(a); renderList(); schedule(); say('Pin ' + gone.n + ' is back.');
    });
    say('Pin ' + gone.n + ' deleted. Undo is in the message at the bottom.');
  }
  function toast(msg, actLabel, fn) {
    clearTimeout(st.toastTimer);
    R.toast.textContent = '';
    R.toast.appendChild(el('span', '', msg));
    if (actLabel) {
      var b = el('button', 'dcr-btn', actLabel); b.type = 'button';
      b.addEventListener('click', guard(function () { R.toast.hidden = true; fn(); }));
      R.toast.appendChild(b);
    }
    R.toast.hidden = false;
    st.toastTimer = setTimeout(function () { R.toast.hidden = true; }, 6000);
  }

  /* ---------- keyboard walk while picking: arrows move between elements ---------- */
  function walk(key) {
    var cur = st.kbEl || st.hoverEl || (document.activeElement && document.activeElement !== document.body && !inUi(document.activeElement) ? document.activeElement : null) ||
      document.querySelector('main, [role="main"], #app, #main') || document.body;
    var next = null;
    function ok(n) { return n && n.nodeType === 1 && !inUi(n) && visibleRect(n); }
    if (key === 'ArrowUp') { next = cur.parentElement; while (next && !ok(next) && next !== document.body) { next = next.parentElement; } }
    if (key === 'ArrowDown') { next = cur.firstElementChild; while (next && !ok(next)) { next = next.nextElementSibling; } }
    if (key === 'ArrowRight') { next = cur.nextElementSibling; while (next && !ok(next)) { next = next.nextElementSibling; } }
    if (key === 'ArrowLeft') { next = cur.previousElementSibling; while (next && !ok(next)) { next = next.previousElementSibling; } }
    if (next && next !== document.documentElement && !inUi(next)) {
      st.kbEl = next; showHl(next);
      var r = next.getBoundingClientRect();
      if (r.top < 0 || r.bottom > window.innerHeight) { try { next.scrollIntoView({ block: 'nearest' }); } catch (e) { /* nothing */ } }
      say(describe(next));
    }
  }

  /* ---------- events ---------- */
  function swallow(e) { e.preventDefault(); e.stopPropagation(); if (e.stopImmediatePropagation) { e.stopImmediatePropagation(); } }
  function wire() {
    R.fab.addEventListener('click', guard(function () {
      if (st.comp) { closeComposer(false); }
      setPicking(!st.picking);
    }));
    R.notes.addEventListener('click', guard(function () {
      setPanel(!st.panel);
      if (st.panel) { try { R.pTitle.focus({ preventScroll: true }); } catch (e) { /* nothing */ } }
    }));
    R.close.addEventListener('click', guard(function () { setPanel(false); try { R.notes.focus(); } catch (e) { /* nothing */ } }));
    R.cSave.addEventListener('click', guard(saveComposer));
    R.cCancel.addEventListener('click', guard(function () { closeComposer(); }));
    R.input.addEventListener('keydown', guard(function (e) {
      e.stopPropagation();
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); saveComposer(); }
      else if (e.key === 'Escape') { e.preventDefault(); closeComposer(); say('Note cancelled.'); }
    }));
    R.pins.addEventListener('click', guard(function (e) {
      var b = e.target.closest && e.target.closest('[data-dcr-pin]');
      if (!b || b.getAttribute('data-dcr-pin') === 'draft') { return; }
      e.preventDefault();
      editPin(b.getAttribute('data-dcr-pin'), b);
    }));
    R.pins.addEventListener('mouseover', guard(function (e) {
      var b = e.target.closest && e.target.closest('[data-dcr-pin]');
      if (!b || st.comp || b.getAttribute('data-dcr-pin') === 'draft') { return; }
      var id = b.getAttribute('data-dcr-pin'), pin = null;
      pagePins().forEach(function (p) { if (p.id === id) { pin = p; } });
      var node = pin && locate(pin); if (node) { showHl(node); }
    }));
    R.pins.addEventListener('mouseout', guard(function () { if (!st.comp && !st.picking) { showHl(null); } }));
    R.root.addEventListener('keydown', guard(function (e) {
      if (e.key === 'Escape' && st.panel && !st.comp && !st.picking) {
        e.stopPropagation(); setPanel(false); try { R.notes.focus(); } catch (e2) { /* nothing */ }
      }
    }));
    /* keep the overlay's own clicks and keys away from the app's document listeners */
    ['click', 'keydown', 'keyup', 'pointerdown', 'mousedown', 'input'].forEach(function (t) {
      R.root.addEventListener(t, function (e) { e.stopPropagation(); }, false);
    });

    /* feedback mode: capture on window so the app never sees a picking click */
    var block = ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'dblclick', 'auxclick', 'contextmenu', 'dragstart', 'submit', 'touchend'];
    block.forEach(function (t) {
      window.addEventListener(t, guard(function (e) {
        if (!st.picking || inUi(e.target)) { return; }
        if (t === 'touchend') { e.stopPropagation(); return; }
        swallow(e);
      }), true);
    });
    window.addEventListener('touchstart', guard(function (e) { if (st.picking && !inUi(e.target)) { e.stopPropagation(); } }), { capture: true, passive: true });
    window.addEventListener('click', guard(function (e) {
      if (!st.picking || inUi(e.target)) { return; }
      swallow(e);
      if (st.comp) {
        if (clean(R.input.value)) { R.input.focus(); R.keys.textContent = 'Save or cancel this note first'; R.keys.classList.add('dcr-warn'); return; }
        closeComposer(false);
      }
      startPin(e.target, e.clientX, e.clientY, null);
    }), true);
    window.addEventListener('mousemove', guard(function (e) {
      if (!st.picking || st.comp) { return; }
      if (inUi(e.target)) { showHl(null); st.hoverEl = null; return; }
      var n = lift(e.target);
      if (n !== st.hoverEl) { st.hoverEl = n; st.kbEl = null; showHl(n); }
    }), true);
    document.addEventListener('mouseleave', guard(function () { if (st.picking && !st.comp) { st.hoverEl = null; showHl(null); } }));
    window.addEventListener('focusin', guard(function (e) {
      if (!st.picking || st.comp || inUi(e.target) || e.target === document.body) { return; }
      st.kbEl = e.target; showHl(e.target);
    }), true);
    window.addEventListener('keydown', guard(function (e) {
      if (!st.picking) { return; }
      if (st.comp) { return; }
      if (inUi(e.target)) {
        if (e.key === 'Escape') { swallow(e); setPicking(false); }
        return;
      }
      if (e.key === 'Escape') { swallow(e); setPicking(false); try { R.fab.focus(); } catch (e2) { /* nothing */ } return; }
      if (e.key === 'Enter' || (e.key === ' ' && !/^(input|textarea|select)$/i.test(e.target.tagName || ''))) {
        var target = st.kbEl || (e.target !== document.body ? e.target : null);
        if (target) { swallow(e); startPin(target, null, null, e.target); }
        return;
      }
      if (/^Arrow(Up|Down|Left|Right)$/.test(e.key) && !/^(input|textarea|select)$/i.test(e.target.tagName || '') && !e.target.isContentEditable) {
        swallow(e); walk(e.key);
      }
    }), true);

    window.addEventListener('hashchange', guard(function () { if (st.comp && st.comp.draft) { closeComposer(false); } settleSoon(); }));
    window.addEventListener('popstate', guard(settleSoon));
    window.addEventListener('resize', guard(settleSoon));
    window.addEventListener('scroll', guard(schedule), { capture: true, passive: true });
    window.addEventListener('load', guard(settleSoon));
    window.addEventListener('storage', guard(function (e) { if (!e || e.key === KEY || e.key == null) { st.mem = null; st.gen++; renderList(); schedule(); } }));
    if (window.MutationObserver) {
      new MutationObserver(guard(function (recs) {
        for (var i = 0; i < recs.length; i++) { if (!inUi(recs[i].target) && recs[i].target !== R.root) { settleSoon(); return; } }
      })).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class', 'style', 'hidden', 'open'] });
    }
  }

  /* ---------- public API ---------- */
  var api = {
    version: VERSION,
    key: KEY,
    page: PAGE,
    pins: function () { return pagePins(); },
    open: function () { return pagePins().filter(function (p) { return p.status !== 'done'; }); },
    all: function () { return readAll(); },
    refresh: guard(function () { st.mem = null; st.gen++; renderList(); schedule(); refreshCount(); return pagePins().length; }),
    markDone: function (ids) { return setStatus([].concat(ids || []), 'done'); },
    reopen: function (ids) { return setStatus([].concat(ids || []), 'open'); },
    remove: guard(function (ids) {
      ids = [].concat(ids || []);
      writeAll(readAll().filter(function (p) { return !(p && ids.indexOf(p.id) >= 0); }));
      renderList(); schedule(); return ids.length;
    }),
    add: guard(function (target, note) {
      var node = typeof target === 'string' ? document.querySelector(target) : target;
      if (!node) { return null; }
      var pin = makePin(lift(node), { fx: 0, fy: 0 }, String(note || ''), nextN());
      var a = readAll(); a.push(pin); writeAll(a); renderList(); schedule(); return pin;
    }),
    feedback: function (on) { setPicking(on == null ? !st.picking : on); return st.picking; },
    panel: function (on) { setPanel(on == null ? !st.panel : on); return st.panel; },
    selectorFor: selectorFor,
    locate: function (pin) { return locate(pin); },
    routeKey: routeKey,
    state: function () { return { picking: st.picking, panel: st.panel, composing: !!st.comp, storage: st.storageOk, route: location.hash, page: PAGE, lift: st.lift, left: st.left, config: CFG }; }
  };
  window.DCReview = api;

  /* a review copy says so in the tab too, even when the page sets its own title later */
  function keepTitle() {
    if (!CFG.source) { return; }
    var t = document.title || '';
    if (t && !/^Review copy/i.test(t)) { document.title = 'Review copy: ' + t; }
  }
  function start() {
    if (!document.body) { return; }
    build();
    keepTitle();
    if (window.MutationObserver && document.head) {
      new MutationObserver(guard(keepTitle)).observe(document.head, { childList: true, subtree: true, characterData: true });
    }
    st.route = location.hash;
    renderList(); refreshCount(); settleSoon();
  }
  try {
    if (document.body) { start(); } else { document.addEventListener('DOMContentLoaded', guard(start)); }
  } catch (err) {
    try { console.warn('[review overlay] did not start', err); } catch (e) { /* nothing */ }
  }
})();
