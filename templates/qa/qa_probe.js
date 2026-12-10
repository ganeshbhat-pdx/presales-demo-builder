/* Demo Creator QA probe (templates/qa/qa_probe.js).
 *
 * Measures the page it runs in and returns defects as JSON. Nothing here
 * changes the app except a temporary "no motion" style and scroll positions,
 * both restored afterwards.
 *
 * Three ways to load it:
 *   1. Paste the whole file into a browser evaluate call. The file is one
 *      expression: it installs window.DC_QA and returns DC_QA.probe() for the
 *      current page.
 *   2. Over the preview server (cheap, no paste): evaluate
 *        () => new Promise((ok, no) => { const s = document.createElement('script');
 *          s.src = '/_tools/qa/qa_probe.js?v=' + Date.now(); s.onload = () => ok(!!window.DC_QA);
 *          s.onerror = () => no('probe not served'); document.head.appendChild(s); })
 *      then call DC_QA.probe() or DC_QA.walk({compact: true}).
 *   3. Headless, no browser tools needed: python _tools/qa/shots.py --probe
 *      (embeds this file in a temporary copy of the prototype).
 *
 * API
 *   DC_QA.probe(opts)        -> {ok, total, counts, defects[], viewport, ...}   (sync)
 *   DC_QA.walk(opts)         -> Promise of {ok, totals, matrix[], defects[] when compact}
 *   DC_QA.targets(opts)      -> [{id, kind, hash, role, screen}] from window.DEMO
 *   DC_QA.waitReady(ms)      -> Promise, resolves when window.DEMO.ready is true
 *   DC_QA.selfTest()         -> {contrast: 21, ok: true} (canvas round-trip sanity check)
 *   DC_QA.last / DC_QA.progress   last walk result and live progress (for polling)
 *
 * opts
 *   ignore: ["css selector", ...]   regions to skip (always skips [data-qa-ignore])
 *   leakTerms: true | ["term", ...] audience leak words to find in visible text
 *                                   (true = DC_QA.LEAK_TERMS)
 *   max: 30                         defects kept per type (counts stay exact)
 *   walk only: kinds ["opening","screen","scene"], roles [...], offset, limit,
 *              targets [{id, hash}], compact (dedupe across pages), settleMs,
 *              stepTimeout, readyTimeout, noMotion (default true)
 *
 * Defect types: pageOverflow, offViewport, overlap, covered, clippedText,
 * pageCut, doubleScrollbar, nestedScroll, stickyOverlap, stickyBroken,
 * contrast, imgNoAlt, unnamedControl, dash, externalResource, externalLink,
 * leak, jsError, navigation.
 */
(function () {
  'use strict';
  var VERSION = '1';
  var W = window, D = document;
  var DASH_RE = /[\u2012\u2013\u2014\u2015]/;
  var LEAK_TERMS = [
    'presenter', 'presenter notes', 'speaker notes', 'talk track', 'talking points', 'demo tip',
    'say this', 'now show', 'for pdx', 'pdx internal', 'phoenixdx internal',
    'internal', 'internal only', 'for internal use', 'do not share', 'not for the customer',
    'close this before you share', 'build plan', 'success agreement', 'brd',
    'business requirements document', 'sizing workbook', 'presales', 'pre-sales',
    'cost drivers', 'work package'
  ];
  var INTERACTIVE = 'a[href],area[href],button,input:not([type=hidden]),select,textarea,summary,' +
    '[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=radio],[role=switch],' +
    '[role=option],[role=combobox],[tabindex]:not([tabindex="-1"]),[contenteditable=""],[contenteditable=true]';

  /* ---------- small helpers ---------- */
  function cs(el) { return W.getComputedStyle(el); }
  function r0(n) { return Math.round(n); }
  function box(r) { return { x: r0(r.left), y: r0(r.top), w: r0(r.width), h: r0(r.height) }; }
  function snip(s, n) { s = String(s || '').replace(/\s+/g, ' ').trim(); n = n || 70; return s.length > n ? s.slice(0, n - 3) + '...' : s; }
  function esc(s) { return (W.CSS && CSS.escape) ? CSS.escape(s) : String(s).replace(/[^\w-]/g, '\\$&'); }

  function selector(el) {
    if (!el || el.nodeType !== 1) return '';
    var parts = [], cur = el;
    while (cur && cur.nodeType === 1 && parts.length < 5) {
      if (cur === D.documentElement) { parts.unshift('html'); break; }
      if (cur === D.body) { parts.unshift('body'); break; }
      if (cur.id && D.querySelectorAll('#' + esc(cur.id)).length === 1) { parts.unshift('#' + esc(cur.id)); break; }
      var part = cur.tagName.toLowerCase();
      var cls = (cur.getAttribute('class') || '').trim().split(/\s+/).filter(function (c) {
        return c && !/^(is-|has-)|active|open|hover|focus|selected|dc-qa/.test(c);
      }).slice(0, 2);
      if (cls.length) part += '.' + cls.map(esc).join('.');
      var parent = cur.parentElement;
      if (parent) {
        var same = Array.prototype.filter.call(parent.children, function (c) { return c.tagName === cur.tagName; });
        if (same.length > 1) part += ':nth-of-type(' + (same.indexOf(cur) + 1) + ')';
      }
      parts.unshift(part);
      cur = parent;
    }
    return parts.join(' > ');
  }

  function rendered(el) {
    if (!el || !el.isConnected) return false;
    if (el.checkVisibility) {
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true })) return false;
    } else {
      var s = cs(el);
      if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
    }
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }

  function srOnly(el, r) {
    r = r || el.getBoundingClientRect();
    if (r.width <= 2 || r.height <= 2) return true;
    var s = cs(el);
    return (s.clip && s.clip !== 'auto' && /rect\(0(px)?,? 0(px)?/.test(s.clip)) || /inset\(50%\)/.test(s.clipPath || '');
  }

  function ignoredFn(opts) {
    var sels = ['[data-qa-ignore]', '#dc-qa-runner', '[id^="dc-briefing"]', '[data-dc-briefing]', '[id^="dcb-"]', '[class^="dcb-"]', '[class*=" dcb-"]'].concat(opts.ignore || []);
    var joined = sels.join(',');
    return function (el) {
      try { return !!(el && el.closest && el.closest(joined)); } catch (e) { return false; }
    };
  }

  function inert(el) { return !!(el.closest && el.closest('[inert]')); }

  function modalRoot() {
    var dlg = null;
    try { dlg = D.querySelector('dialog[open]:modal'); } catch (e) { dlg = null; }
    if (dlg) return dlg;
    var all = D.querySelectorAll('[aria-modal="true"]');
    for (var i = 0; i < all.length; i++) if (rendered(all[i])) return all[i];
    return null;
  }

  function hasOwnText(el) {
    for (var n = el.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 && n.nodeValue.trim()) return true;
    return false;
  }

  function allElements() { return Array.prototype.slice.call(D.body ? D.body.querySelectorAll('*') : []); }

  /* ---------- colour through a 1x1 canvas ---------- */
  var cv = D.createElement('canvas');
  cv.width = cv.height = 1;
  var cx = cv.getContext('2d', { willReadFrequently: true });

  function parses(color) {
    cx.fillStyle = '#010203';
    cx.fillStyle = color;
    var v = String(cx.fillStyle).toLowerCase();
    return !(v === '#010203' && !/^#010203$|rgb\(\s*1,\s*2,\s*3\s*\)/i.test(color));
  }
  function pixel() { var d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3]]; }
  function alphaOf(color) {
    cx.globalAlpha = 1;
    cx.clearRect(0, 0, 1, 1);
    cx.fillStyle = color;
    cx.fillRect(0, 0, 1, 1);
    return pixel()[3] / 255;
  }
  function lum(p) {
    var c = p.slice(0, 3).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  function ratio(a, b) { var la = lum(a), lb = lum(b); return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05); }
  function hex(p) { return '#' + p.slice(0, 3).map(function (v) { return ('0' + v.toString(16)).slice(-2); }).join(''); }

  /* layers: [{color, alpha}] bottom first. Returns composited [r,g,b,a] on white. */
  function composite(layers) {
    cx.globalAlpha = 1;
    cx.globalCompositeOperation = 'source-over';
    cx.clearRect(0, 0, 1, 1);
    cx.fillStyle = '#ffffff';
    cx.fillRect(0, 0, 1, 1);
    for (var i = 0; i < layers.length; i++) {
      cx.globalAlpha = Math.max(0, Math.min(1, layers[i].alpha));
      cx.fillStyle = layers[i].color;
      cx.fillRect(0, 0, 1, 1);
    }
    cx.globalAlpha = 1;
    return pixel();
  }

  function selfTest() {
    var a = composite([{ color: '#000000', alpha: 1 }]);
    var b = composite([{ color: '#ffffff', alpha: 1 }]);
    var c = composite([{ color: 'rgba(0,0,0,0.5)', alpha: 1 }]);
    var r = Math.round(ratio(a, b) * 100) / 100;
    return { contrast: r, halfBlack: hex(c), ok: r === 21 && Math.abs(c[0] - 128) <= 1 };
  }

  function colorStops(bgImage) {
    var m = bgImage.match(/(rgba?|hsla?|oklab|oklch|lab|lch|color)\([^()]*\)|#[0-9a-f]{3,8}\b/gi);
    return m || [];
  }

  function cumulativeOpacity(el) {
    var o = 1;
    for (var cur = el; cur && cur.nodeType === 1; cur = cur.parentElement) {
      var v = parseFloat(cs(cur).opacity);
      if (!isNaN(v)) o *= v;
    }
    return o;
  }

  /* Background stack under el: returns {stacks: [[layers]], unknown: bool}. Gradients give one stack per stop. */
  function backgroundStacks(el) {
    var chain = [];
    var unknown = false;
    for (var cur = el; cur && cur.nodeType === 1; cur = cur.parentElement) {
      var s = cs(cur);
      var img = s.backgroundImage;
      var entry = { el: cur, color: s.backgroundColor, img: img && img !== 'none' ? img : null, alpha: cumulativeOpacity(cur) };
      chain.push(entry);
      if (entry.img && /url\(/.test(entry.img)) { unknown = true; break; }
      // an opaque solid colour at full opacity hides everything below it
      if (!entry.img && entry.alpha >= 1 && parses(entry.color) && alphaOf(entry.color) >= 1) break;
    }
    chain.reverse();
    var base = [];
    var stacks = [[]];
    chain.forEach(function (e) {
      var next = [];
      stacks.forEach(function (st) {
        var withColor = st.concat(parses(e.color) ? [{ color: e.color, alpha: e.alpha }] : []);
        if (e.img && !/url\(/.test(e.img)) {
          var stops = colorStops(e.img);
          if (!stops.length) next.push(withColor);
          stops.forEach(function (c) { next.push(withColor.concat(parses(c) ? [{ color: c, alpha: e.alpha }] : [])); });
        } else next.push(withColor);
      });
      stacks = next.slice(0, 12);
    });
    return { stacks: stacks.length ? stacks : [base], unknown: unknown };
  }

  /* ---------- the probe ---------- */
  function probe(opts) {
    opts = opts || {};
    var max = opts.max || 30;
    var isIgnored = ignoredFn(opts);
    var vw = W.innerWidth, vh = W.innerHeight;
    var de = D.documentElement, se = D.scrollingElement || de;
    var defects = [], counts = {}, seenKey = new Set();
    function add(type, d) {
      var key = type + '|' + (d.selector || '') + '|' + (d.other || '') + '|' + (d.detail || '') + '|' + (d.url || '');
      if (seenKey.has(key)) return;
      seenKey.add(key);
      counts[type] = (counts[type] || 0) + 1;
      if (counts[type] <= max) { d.type = type; defects.push(d); }
    }
    var modal = modalRoot();
    function inScope(el) { return !isIgnored(el) && !inert(el) && (!modal || modal.contains(el)); }

    var els = allElements().filter(function (el) { return !isIgnored(el); });
    var rects = new Map();
    function R(el) { var r = rects.get(el); if (!r) { r = el.getBoundingClientRect(); rects.set(el, r); } return r; }
    var visible = els.filter(function (el) { return rendered(el); });
    var visSet = new Set(visible);
    var styles = new Map();
    function S(el) { var s = styles.get(el); if (!s) { s = cs(el); styles.set(el, s); } return s; }

    /* 1. page-level horizontal overflow */
    if (se.scrollWidth > se.clientWidth + 1) {
      add('pageOverflow', { selector: 'html', detail: 'page is ' + se.scrollWidth + ' px wide in a ' + se.clientWidth + ' px viewport', scrollWidth: se.scrollWidth, viewportWidth: se.clientWidth });
    }

    /* scroll containers */
    function scrollerY(el) {
      if (el === de) return false;
      var s = S(el);
      if (el === D.body && S(de).overflowY === 'visible') return false;
      return /auto|scroll|overlay/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 1;
    }
    function scrollerX(el) {
      if (el === de) return false;
      var s = S(el);
      if (el === D.body && S(de).overflowX === 'visible') return false;
      return /auto|scroll|overlay/.test(s.overflowX) && el.scrollWidth > el.clientWidth + 1;
    }

    /* 2. elements crossing the viewport edge (outermost only, not inside a scroller or clipper that is itself inside) */
    function clippedByAncestor(el) {
      for (var a = el.parentElement; a && a !== D.body && a !== de; a = a.parentElement) {
        var s = S(a);
        if (s.overflowX !== 'visible' && R(a).right <= vw + 1 && R(a).left >= -1) return true;
      }
      return false;
    }
    function crossesX(el) {
      var r = R(el);
      var inView = r.right > 0 && r.left < vw;
      return inView && (r.right > vw + 1 || r.left < -1);
    }
    visible.forEach(function (el) {
      var s = S(el);
      if (s.position === 'fixed' || s.position === 'sticky' || el.tagName === 'DIALOG') {
        var rf = R(el);
        if (s.position === 'fixed' || el.tagName === 'DIALOG') {
          var partY = rf.bottom > 0 && rf.top < vh && (rf.bottom > vh + 1 || rf.top < -1);
          if (partY && !srOnly(el, rf)) add('offViewport', { selector: selector(el), edge: rf.bottom > vh + 1 ? 'bottom' : 'top', detail: 'fixed element runs ' + r0(rf.bottom > vh ? rf.bottom - vh : -rf.top) + ' px past the ' + (rf.bottom > vh + 1 ? 'bottom' : 'top') + ' of a ' + vh + ' px viewport and cannot be scrolled to', rect: box(rf) });
        }
      }
      if (!crossesX(el) || srOnly(el)) return;
      var p = el.parentElement;
      if (p && p !== D.body && p !== de && visSet.has(p) && crossesX(p)) return;
      if (clippedByAncestor(el)) return;
      var r = R(el);
      add('offViewport', { selector: selector(el), edge: r.right > vw + 1 ? 'right' : 'left', detail: 'extends ' + r0(r.right > vw ? r.right - vw : -r.left) + ' px past the ' + (r.right > vw + 1 ? 'right' : 'left') + ' edge (' + vw + ' px viewport)', rect: box(r) });
    });

    /* 3. overlapping and covered interactive elements */
    var inter = visible.filter(function (el) {
      if (!el.matches(INTERACTIVE) || !inScope(el)) return false;
      var r = R(el);
      return r.width >= 1 && r.height >= 1 && !srOnly(el, r) && S(el).pointerEvents !== 'none';
    });
    for (var i = 0; i < inter.length; i++) {
      var a = inter[i], ra = R(a);
      for (var j = i + 1; j < inter.length; j++) {
        var b = inter[j];
        if (a.contains(b) || b.contains(a)) continue;
        var rb = R(b);
        var iw = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        var ih = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (iw > 2 && ih > 2) {
          add('overlap', { selector: selector(a), other: selector(b), detail: 'two controls overlap by ' + r0(iw) + 'x' + r0(ih) + ' px', overlap: { w: r0(iw), h: r0(ih) }, rect: box(ra), otherRect: box(rb) });
        }
      }
    }
    inter.forEach(function (el) {
      var r = R(el);
      if (r.left < 0 || r.top < 0 || r.right > vw || r.bottom > vh) return;
      var x = r.left + r.width / 2, y = r.top + r.height / 2;
      var hit = D.elementFromPoint(x, y);
      if (!hit || el.contains(hit) || hit.contains(el)) return;
      var lab = el.labels && Array.prototype.some.call(el.labels, function (l) { return l.contains(hit); });
      if (lab || isIgnored(hit)) return;
      add('covered', { selector: selector(el), by: selector(hit), detail: 'the middle of this control is covered by another element', rect: box(r), byRect: box(hit.getBoundingClientRect()) });
    });

    /* 4. clipped text: text whose glyph boxes fall outside an overflow:hidden/clip box */
    var reportedText = new Set();
    visible.forEach(function (el) {
      if (!inScope(el)) return;
      var s = S(el);
      var clipX = /hidden|clip/.test(s.overflowX), clipY = /hidden|clip/.test(s.overflowY);
      if (!clipX && !clipY) return;
      if (el === D.body || el === de) return;
      if (!(el.textContent || '').trim()) return;
      var r = R(el);
      if (srOnly(el, r)) return;
      if (!(el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1 || s.textOverflow === 'ellipsis' || (s.webkitLineClamp && s.webkitLineClamp !== 'none'))) return;
      var bl = parseFloat(s.borderLeftWidth) || 0, bt = parseFloat(s.borderTopWidth) || 0;
      var inner = { left: r.left + bl, top: r.top + bt, right: r.left + bl + el.clientWidth, bottom: r.top + bt + el.clientHeight };
      var tw = D.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
      var n, seen = 0, range = D.createRange();
      while ((n = tw.nextNode()) && seen < 300) {
        if (!n.nodeValue.trim() || reportedText.has(n)) continue;
        var pe = n.parentElement;
        if (!pe || !visSet.has(pe) || isIgnored(pe)) continue;
        seen++;
        range.selectNodeContents(n);
        var rr = range.getBoundingClientRect();
        if (!rr.width && !rr.height) continue;
        var cutR = clipX && rr.right > inner.right + 1, cutB = clipY && rr.bottom > inner.bottom + 2;
        var cutL = clipX && rr.left < inner.left - 1, cutT = clipY && rr.top < inner.top - 2;
        if (cutR || cutB || cutL || cutT) {
          reportedText.add(n);
          var by = cutR ? r0(rr.right - inner.right) : cutB ? r0(rr.bottom - inner.bottom) : cutL ? r0(inner.left - rr.left) : r0(inner.top - rr.top);
          add('clippedText', { selector: selector(el), text: snip(n.nodeValue, 60), edge: cutR ? 'right' : cutB ? 'bottom' : cutL ? 'left' : 'top', detail: 'text cut off by ' + by + ' px' + (s.textOverflow === 'ellipsis' ? ' (ellipsis)' : '') + ((s.webkitLineClamp && s.webkitLineClamp !== 'none') ? ' (line clamp)' : ''), box: { w: el.clientWidth, h: el.clientHeight }, scroll: { w: el.scrollWidth, h: el.scrollHeight } });
          break;
        }
      }
      range.detach && range.detach();
    });
    var vOverflowY = S(de).overflowY !== 'visible' ? S(de).overflowY : S(D.body).overflowY;
    var vOverflowX = S(de).overflowX !== 'visible' ? S(de).overflowX : S(D.body).overflowX;
    if (/hidden|clip/.test(vOverflowY) && se.scrollHeight > vh + 1) {
      add('pageCut', { selector: 'html', detail: 'page content is ' + se.scrollHeight + ' px tall but page scrolling is switched off at ' + vh + ' px', scrollHeight: se.scrollHeight, viewportHeight: vh });
    }
    if (/hidden|clip/.test(vOverflowX) && se.scrollWidth > se.clientWidth + 1) {
      add('pageCut', { selector: 'html', detail: 'page content is ' + se.scrollWidth + ' px wide, horizontal scrolling is off, ' + (se.scrollWidth - se.clientWidth) + ' px cannot be reached' });
    }

    /* 5 and 6. double scrollbars and needless inner scrolling */
    var pageScrollsY = !/hidden|clip/.test(vOverflowY) && se.scrollHeight > se.clientHeight + 1;
    var scrollersY = visible.filter(function (el) { return scrollerY(el) && inScope(el); });
    var scrollersX = visible.filter(function (el) { return scrollerX(el) && inScope(el); });
    scrollersY.forEach(function (el) {
      if (el.matches('textarea,select,[data-qa-scroll-ok]')) return;
      var r = R(el);
      var big = el.clientHeight >= 0.5 * vh;
      var nestedIn = null;
      for (var a = el.parentElement; a && a !== de; a = a.parentElement) { if (scrollersY.indexOf(a) >= 0) { nestedIn = a; break; } }
      if (big && pageScrollsY) {
        add('doubleScrollbar', { selector: selector(el), detail: 'the page scrolls (' + se.scrollHeight + ' px) and this ' + el.clientHeight + ' px panel scrolls too (' + el.scrollHeight + ' px)', box: { w: el.clientWidth, h: el.clientHeight }, scroll: { h: el.scrollHeight }, page: { h: se.scrollHeight, viewport: vh } });
        return;
      }
      if (nestedIn && big && nestedIn.clientHeight >= 0.5 * vh) {
        add('doubleScrollbar', { selector: selector(el), other: selector(nestedIn), detail: 'a scrolling panel inside another scrolling panel', box: { w: el.clientWidth, h: el.clientHeight } });
        return;
      }
      var extra = el.scrollHeight - el.clientHeight;
      var room = !pageScrollsY && (r.top + el.scrollHeight + (parseFloat(S(el).borderBottomWidth) || 0)) <= vh;
      var reason = extra <= 24 ? 'only ' + extra + ' px of extra content: let the box grow' :
        room ? 'the content (' + el.scrollHeight + ' px) would fit on screen if the box grew' :
        nestedIn ? 'scrolls inside another scrolling area' : null;
      if (reason) add('nestedScroll', { selector: selector(el), detail: reason, box: { w: el.clientWidth, h: el.clientHeight }, scroll: { h: el.scrollHeight } });
    });
    scrollersX.forEach(function (el) {
      if (el.matches('textarea,select,[data-qa-scroll-ok]')) return;
      var extra = el.scrollWidth - el.clientWidth;
      if (extra <= 16) add('nestedScroll', { selector: selector(el), detail: 'scrolls sideways for only ' + extra + ' px', box: { w: el.clientWidth, h: el.clientHeight }, scroll: { w: el.scrollWidth } });
    });
    visible.forEach(function (el) {
      if (el === de) return;
      var s = S(el);
      if (s.overflowY === 'scroll' && el.scrollHeight <= el.clientHeight + 1 && el.clientHeight >= 0.3 * vh && inScope(el)) {
        add('doubleScrollbar', { selector: selector(el), detail: 'overflow-y: scroll draws an empty scrollbar track on a panel that does not overflow', box: { w: el.clientWidth, h: el.clientHeight } });
      }
    });

    /* 7. sticky and fixed bars */
    var bars = visible.filter(function (el) {
      var s = S(el);
      if (s.position !== 'sticky' && s.position !== 'fixed') return false;
      if (!inScope(el) || el.closest('dialog')) return false;
      // toasts and live regions come and go; a toast over a control still shows up as 'covered'
      if (el.matches('[aria-live],[role=status],[role=alert],[role=log]') || /toast/i.test(el.id + ' ' + (el.getAttribute('class') || ''))) return false;
      var r = R(el);
      return r.width >= 0.4 * vw && r.height >= 16 && r.height < 0.5 * vh;
    });
    var contentEls = visible.filter(function (el) { return inScope(el) && (hasOwnText(el) || el.matches(INTERACTIVE)); });
    bars.forEach(function (bar) {
      var br = R(bar);
      var hits = 0, first = null;
      for (var k = 0; k < contentEls.length; k++) {
        var c = contentEls[k];
        if (bar.contains(c) || c.contains(bar)) continue;
        if (S(c).position === 'fixed' || S(c).position === 'sticky') continue;
        var cr = R(c);
        var ih = Math.min(br.bottom, cr.bottom) - Math.max(br.top, cr.top);
        var iw = Math.min(br.right, cr.right) - Math.max(br.left, cr.left);
        if (ih > 4 && iw > 4) {
          var px = Math.max(br.left, cr.left) + iw / 2, py = Math.max(br.top, cr.top) + ih / 2;
          var top = D.elementFromPoint(px, py);
          if (top && bar.contains(top)) { hits++; if (!first) first = { el: c, h: ih }; }
        }
      }
      if (hits) add('stickyOverlap', { selector: selector(bar), other: selector(first.el), detail: 'this sticky/fixed bar covers ' + hits + ' piece(s) of content at rest, by ' + r0(first.h) + ' px', rect: box(br) });
    });
    // scroll each big scroller (and the page) to see sticky bars collide or stop sticking
    var scrollTargets = [];
    if (pageScrollsY) scrollTargets.push(se);
    scrollersY.forEach(function (el) { if (el.clientHeight >= 0.4 * vh) scrollTargets.push(el); });
    var stickies = visible.filter(function (el) { return S(el).position === 'sticky' && inScope(el); });
    var allBars = bars.concat(stickies.filter(function (s) { return bars.indexOf(s) < 0; }));
    scrollTargets.slice(0, 4).forEach(function (sc) {
      var before = sc.scrollTop;
      var dy = Math.min(400, sc.scrollHeight - sc.clientHeight);
      if (dy < 40) return;
      var tops = new Map();
      stickies.forEach(function (st) { tops.set(st, st.getBoundingClientRect().top); });
      sc.scrollTop = before + dy;
      var after = allBars.map(function (b) { return { el: b, r: b.getBoundingClientRect() }; });
      for (var p = 0; p < after.length; p++) {
        for (var q = p + 1; q < after.length; q++) {
          var A = after[p], B = after[q];
          if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
          var oh = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
          var ow = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
          if (oh > 4 && ow > 4 && A.r.height > 0 && B.r.height > 0) {
            add('stickyOverlap', { selector: selector(A.el), other: selector(B.el), detail: 'after scrolling ' + dy + ' px two sticky/fixed bars overlap by ' + r0(oh) + ' px', rect: box(A.r), otherRect: box(B.r) });
          }
        }
      }
      stickies.forEach(function (st) {
        if (!sc.contains(st) && sc !== se) return;
        var s = S(st);
        var topVal = parseFloat(s.top);
        if (isNaN(topVal)) return;
        var nr = st.getBoundingClientRect(), parent = st.parentElement;
        if (!parent) return;
        var pr = parent.getBoundingClientRect();
        var scTop = sc === se ? 0 : sc.getBoundingClientRect().top;
        var shouldStick = tops.get(st) - dy < scTop + topVal - 1 && pr.bottom > scTop + topVal + nr.height + 1;
        if (shouldStick && nr.top < scTop + topVal - 1) {
          add('stickyBroken', { selector: selector(st), detail: 'position: sticky does not stick (an ancestor with overflow hidden or auto usually stops it); it scrolled ' + r0(scTop + topVal - nr.top) + ' px out of place' });
        }
      });
      sc.scrollTop = before;
    });

    /* 8. contrast (WCAG AA), composited through the canvas */
    var st = selfTest();
    var unknownBg = 0;
    if (!st.ok) {
      add('contrast', { selector: 'canvas', detail: 'contrast self-test failed (black on white measured ' + st.contrast + ', expected 21); contrast not checked' });
    } else {
      var groups = new Map();
      visible.forEach(function (el) {
        if (!inScope(el) || !hasOwnText(el)) return;
        if (el.closest('[aria-hidden="true"]')) return;
        if (el.matches(':disabled') || el.closest('[aria-disabled="true"],fieldset:disabled')) return;
        var s = S(el), r = R(el);
        if (srOnly(el, r)) return;
        var fgColor = (el instanceof SVGElement) ? s.fill : s.color;
        if (!fgColor || /url\(/.test(fgColor) || !parses(fgColor)) return;
        var bgs = backgroundStacks(el);
        if (bgs.unknown) { unknownBg++; return; }
        var size = parseFloat(s.fontSize) || 16, weight = parseInt(s.fontWeight, 10) || 400;
        var large = size >= 24 || (size >= 18.66 && weight >= 700);
        var need = large ? 3 : 4.5;
        var op = cumulativeOpacity(el);
        var worst = null;
        bgs.stacks.forEach(function (layers) {
          var bg = composite(layers);
          var fg = composite(layers.concat([{ color: fgColor, alpha: op }]));
          var rt = ratio(fg, bg);
          if (!worst || rt < worst.ratio) worst = { ratio: rt, fg: hex(fg), bg: hex(bg) };
        });
        if (!worst || worst.ratio >= need - 0.005) return;
        var key = worst.fg + '/' + worst.bg + '/' + need;
        var g = groups.get(key);
        if (!g) { g = { fg: worst.fg, bg: worst.bg, ratio: Math.round(worst.ratio * 100) / 100, need: need, n: 0, items: [] }; groups.set(key, g); }
        g.n++;
        if (g.items.length < 3) g.items.push({ selector: selector(el), text: snip(el.textContent, 40), size: size + 'px/' + weight });
      });
      groups.forEach(function (g) {
        add('contrast', { selector: g.items[0].selector, text: g.items[0].text, detail: 'contrast ' + g.ratio + ':1 (needs ' + g.need + ':1), text ' + g.fg + ' on ' + g.bg + ', ' + g.n + ' element(s)', ratio: g.ratio, need: g.need, fg: g.fg, bg: g.bg, count: g.n, examples: g.items });
      });
    }

    /* 9. images without alt */
    visible.forEach(function (el) {
      if (!inScope(el)) return;
      if ((el.tagName === 'IMG' || el.tagName === 'AREA' || (el.tagName === 'INPUT' && el.type === 'image')) && !el.hasAttribute('alt')) {
        add('imgNoAlt', { selector: selector(el), detail: 'image has no alt attribute (use alt="" if it is decoration)', src: snip(el.getAttribute('src') || '', 60) });
      } else if (el.getAttribute('role') === 'img' && !accName(el)) {
        add('imgNoAlt', { selector: selector(el), detail: 'role="img" without a name' });
      }
    });

    /* 10. controls without an accessible name */
    function accName(el) {
      var ids = (el.getAttribute('aria-labelledby') || '').trim();
      if (ids) {
        var t = ids.split(/\s+/).map(function (id) { var x = D.getElementById(id); return x ? x.textContent : ''; }).join(' ').trim();
        if (t) return t;
      }
      var al = (el.getAttribute('aria-label') || '').trim();
      if (al) return al;
      if (el.tagName === 'INPUT') {
        var ty = (el.type || '').toLowerCase();
        if (/button|submit|reset/.test(ty)) return (el.value || el.getAttribute('title') || (ty === 'submit' ? 'Submit' : ty === 'reset' ? 'Reset' : '')).trim();
        if (ty === 'image') return (el.getAttribute('alt') || '').trim();
      }
      if (el.labels && el.labels.length) {
        var lt = Array.prototype.map.call(el.labels, function (l) { return l.textContent; }).join(' ').trim();
        if (lt) return lt;
      }
      if (/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return (el.getAttribute('title') || el.getAttribute('placeholder') || '').trim();
      var txt = (el.innerText || el.textContent || '').trim();
      if (txt) return txt;
      var inner = el.querySelector('img[alt]:not([alt=""]),[aria-label],svg title,[title]');
      if (inner) return (inner.getAttribute('alt') || inner.getAttribute('aria-label') || inner.getAttribute('title') || inner.textContent || '').trim();
      return (el.getAttribute('title') || '').trim();
    }
    visible.forEach(function (el) {
      if (!inScope(el)) return;
      if (!el.matches('a[href],button,[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=switch],input:not([type=hidden]),select,textarea')) return;
      if (srOnly(el) && !el.matches('input,select,textarea')) return;
      if (!accName(el)) add('unnamedControl', { selector: selector(el), detail: el.tagName.toLowerCase() + (el.getAttribute('role') ? '[role=' + el.getAttribute('role') + ']' : '') + ' has no accessible name (text, aria-label or label)', rect: box(R(el)) });
    });

    /* 11 and 13. dashes and audience leaks in visible text */
    var leakRe = null;
    var terms = opts.leakTerms === true ? LEAK_TERMS : (Array.isArray(opts.leakTerms) ? opts.leakTerms : null);
    if (terms && terms.length) {
      leakRe = new RegExp('(^|[^A-Za-z0-9])(' + terms.slice().sort(function (a, b) { return b.length - a.length; }).map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+'); }).join('|') + ')(?=$|[^A-Za-z0-9])', 'i');
    }
    function checkText(text, el, where) {
      var m = DASH_RE.exec(text);
      if (m) add('dash', { selector: selector(el), text: snip(text.slice(Math.max(0, m.index - 30), m.index + 30), 70), detail: (text.charCodeAt(m.index) === 0x2014 ? 'em dash' : text.charCodeAt(m.index) === 0x2013 ? 'en dash' : 'dash character') + ' in ' + where });
      if (leakRe) {
        var lm = leakRe.exec(text);
        if (lm) add('leak', { selector: selector(el), term: lm[2], text: snip(text.slice(Math.max(0, lm.index - 25), lm.index + 40), 70), detail: '"' + lm[2] + '" on a customer-visible screen (' + where + ')' });
      }
    }
    checkText(D.title || '', de, 'the page title');
    if (D.body) {
      var tw2 = D.createTreeWalker(D.body, NodeFilter.SHOW_TEXT, null), tn;
      var perEl = new Set();
      while ((tn = tw2.nextNode())) {
        var v = tn.nodeValue;
        if (!v || !v.trim()) continue;
        var pe = tn.parentElement;
        if (!pe || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(pe.tagName) || !visSet.has(pe) || !inScope(pe)) continue;
        if (perEl.has(pe)) continue;
        if (DASH_RE.test(v) || (leakRe && leakRe.test(v))) { perEl.add(pe); checkText(v, pe, 'text'); }
      }
    }
    visible.forEach(function (el) {
      if (!inScope(el)) return;
      ['title', 'aria-label', 'alt', 'placeholder'].forEach(function (at) {
        var v = el.getAttribute(at);
        if (v && (DASH_RE.test(v) || (leakRe && leakRe.test(v)))) checkText(v, el, at);
      });
      if ((el.tagName === 'INPUT' && /^(button|submit|reset|text|search)?$/.test(el.type || '')) && el.value && DASH_RE.test(el.value)) checkText(el.value, el, 'value');
    });

    /* 12. external resources and links */
    var seenUrl = new Set();
    function external(u) {
      try {
        var url = new URL(u, location.href);
        if (!/^https?:$/.test(url.protocol)) return false;
        if (/^https?:\/\/www\.w3\.org\//.test(url.href)) return false;
        return location.protocol === 'file:' || url.origin !== location.origin;
      } catch (e) { return false; }
    }
    function addUrl(type, u, el, how) {
      if (!u || seenUrl.has(type + u) || !external(u)) return;
      if (/qa_probe\.js/.test(u)) return;
      seenUrl.add(type + u);
      add(type, { selector: el ? selector(el) : '', url: snip(u, 120), detail: how });
    }
    Array.prototype.forEach.call(D.querySelectorAll('[src],[srcset],[poster],link[href],[data],[action],[formaction],use[href],image[href]'), function (el) {
      if (isIgnored(el)) return;
      ['src', 'poster', 'data', 'action', 'formaction'].forEach(function (at) { var v = el.getAttribute(at); if (v) addUrl('externalResource', v, el, el.tagName.toLowerCase() + ' ' + at); });
      var ss = el.getAttribute('srcset');
      if (ss) ss.split(',').forEach(function (part) { addUrl('externalResource', part.trim().split(/\s+/)[0], el, 'srcset'); });
      if (el.tagName === 'LINK' || el.tagName.toLowerCase() === 'use' || el.tagName.toLowerCase() === 'image') addUrl('externalResource', el.getAttribute('href'), el, el.tagName.toLowerCase() + ' href');
    });
    Array.prototype.forEach.call(D.querySelectorAll('a[href],area[href]'), function (el) {
      if (isIgnored(el)) return;
      addUrl('externalLink', el.getAttribute('href'), el, 'link to an outside site');
    });
    Array.prototype.forEach.call(D.querySelectorAll('[style*="url("]'), function (el) {
      var m, re = /url\(\s*['"]?([^'")]+)/g, sv = el.getAttribute('style');
      while ((m = re.exec(sv))) addUrl('externalResource', m[1], el, 'inline style url()');
    });
    Array.prototype.forEach.call(D.styleSheets, function (sh) {
      if (sh.href) addUrl('externalResource', sh.href, sh.ownerNode, 'stylesheet');
      var rules;
      try { rules = sh.cssRules; } catch (e) { return; }
      Array.prototype.forEach.call(rules || [], function (rule) {
        var t = rule.cssText || '';
        if (t.indexOf('url(') < 0 && t.indexOf('@import') < 0) return;
        var m, re = /url\(\s*['"]?([^'")]+)|@import\s+['"]([^'"]+)/g;
        while ((m = re.exec(t))) addUrl('externalResource', m[1] || m[2], sh.ownerNode, 'CSS ' + (m[2] ? '@import' : 'url()'));
      });
    });

    try {
      (performance.getEntriesByType('resource') || []).forEach(function (e) { addUrl('externalResource', e.name, null, 'loaded over the network (' + (e.initiatorType || 'resource') + ')'); });
    } catch (e) { /* no timing API */ }
    var total = Object.keys(counts).reduce(function (s, k) { return s + counts[k]; }, 0);
    return {
      probe: 'dc-qa', version: VERSION, url: location.href.split('#')[0].replace(/^.*\//, ''), hash: location.hash,
      viewport: { w: vw, h: vh, dpr: W.devicePixelRatio || 1 },
      selfTest: st, contrastUnknownBackground: unknownBg,
      ok: total === 0, total: total, counts: counts, defects: defects
    };
  }

  /* ---------- the walker ---------- */
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function frame() {
    return new Promise(function (r) {
      var done = false;
      function fin() { if (!done) { done = true; r(); } }
      try { requestAnimationFrame(function () { requestAnimationFrame(fin); }); } catch (e) { /* none */ }
      setTimeout(fin, 120);
    });
  }
  function withTimeout(p, ms, what) {
    return Promise.race([Promise.resolve(p), new Promise(function (_, no) { setTimeout(function () { no(new Error(what + ' took longer than ' + ms + ' ms')); }, ms); })]);
  }
  function waitReady(ms) {
    ms = ms || 15000;
    var t0 = Date.now();
    return new Promise(function (ok, no) {
      (function tick() {
        if (W.DEMO && W.DEMO.ready === true) return ok(W.DEMO);
        if (Date.now() - t0 > ms) return no(new Error(W.DEMO ? 'window.DEMO.ready never became true' : 'window.DEMO is missing'));
        setTimeout(tick, 50);
      })();
    });
  }
  function slug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'x'; }

  function targets(opts) {
    opts = opts || {};
    var demo = W.DEMO || {};
    var kinds = opts.kinds || ['opening', 'screen', 'scene'];
    var roles = (demo.roles || []).map(function (r) { return r.id; });
    if (opts.roles) roles = roles.filter(function (r) { return opts.roles.indexOf(r) >= 0; });
    var out = [], ids = new Set();
    function push(t) { var id = t.id, n = 2; while (ids.has(id)) id = t.id + '-' + (n++); t.id = id; ids.add(id); out.push(t); }
    if (kinds.indexOf('opening') >= 0) push({ id: 'opening', kind: 'opening', hash: '#/', role: null, screen: 'opening' });
    if (kinds.indexOf('screen') >= 0) {
      (demo.screens || []).forEach(function (s) {
        var allowed = s.roles && s.roles.length ? s.roles : roles;
        allowed.filter(function (r) { return roles.indexOf(r) >= 0; }).forEach(function (r) {
          push({ id: slug(r) + '-' + slug(s.id), kind: 'screen', hash: '#/' + s.id + '?role=' + encodeURIComponent(r), role: r, screen: s.id, title: s.title || s.id });
        });
      });
    }
    if (kinds.indexOf('scene') >= 0) {
      (demo.scenes || []).forEach(function (sc) {
        if (!sc.hash) return;
        if (opts.roles && sc.role && opts.roles.indexOf(sc.role) < 0) return;
        push({ id: 'scene-' + slug(sc.id), kind: 'scene', hash: sc.hash, role: sc.role || null, screen: (String(sc.hash).match(/^#\/([^?]*)/) || [])[1] || '', title: sc.title || sc.id });
      });
    }
    return out;
  }

  function noMotion(on) {
    var id = 'dc-qa-nomotion', el = D.getElementById(id);
    if (on && !el) {
      el = D.createElement('style');
      el.id = id;
      el.textContent = '*,*::before,*::after{transition-duration:0s!important;transition-delay:0s!important;animation-duration:0s!important;animation-delay:0s!important;scroll-behavior:auto!important}';
      (D.head || D.documentElement).appendChild(el);
    } else if (!on && el) el.remove();
  }

  function walk(opts) {
    opts = opts || {};
    var api = W.DC_QA;
    return waitReady(opts.readyTimeout).then(function () {
      var list = opts.targets || targets(opts);
      var start = opts.offset || 0;
      var end = opts.limit ? Math.min(list.length, start + opts.limit) : list.length;
      var errs = [];
      function onErr(e) { errs.push(snip((e && (e.message || (e.reason && (e.reason.message || e.reason)))) || 'error', 160)); }
      W.addEventListener('error', onErr);
      W.addEventListener('unhandledrejection', onErr);
      if (opts.noMotion !== false) noMotion(true);
      var out = { probe: 'dc-qa-walk', version: VERSION, demoVersion: (W.DEMO && W.DEMO.version) || null,
        viewport: { w: W.innerWidth, h: W.innerHeight, dpr: W.devicePixelRatio || 1 },
        targets: list.length, from: start, to: end, matrix: [] };
      api.progress = { done: 0, of: end - start, running: true };
      var i = start;
      function step() {
        if (i >= end) return Promise.resolve();
        var t = list[i++];
        var before = errs.length;
        return withTimeout(W.DEMO.go(t.hash), opts.stepTimeout || 10000, 'opening ' + t.hash)
          .then(function () { return frame(); })
          .then(function () { return sleep(opts.settleMs == null ? 120 : opts.settleMs); })
          .then(function () {
            var r = probe(opts);
            var row = { id: t.id, kind: t.kind, hash: t.hash, role: t.role || null, total: r.total, counts: r.counts };
            if (errs.length > before) { row.jsErrors = errs.slice(before, before + 5); row.total += row.jsErrors.length; row.counts.jsError = row.jsErrors.length; }
            row.defects = r.defects;
            if (row.jsErrors) row.jsErrors.forEach(function (m) { row.defects.push({ type: 'jsError', selector: '', detail: m }); });
            out.matrix.push(row);
          }, function (e) {
            out.matrix.push({ id: t.id, kind: t.kind, hash: t.hash, role: t.role || null, total: 1, counts: { navigation: 1 },
              defects: [{ type: 'navigation', selector: '', detail: snip(e && e.message || e, 160) }] });
          })
          .then(function () { api.progress.done++; return step(); });
      }
      return step().then(function () {
        W.removeEventListener('error', onErr);
        W.removeEventListener('unhandledrejection', onErr);
        if (opts.noMotion !== false) noMotion(false);
        var totals = {}, sum = 0;
        out.matrix.forEach(function (row) { Object.keys(row.counts).forEach(function (k) { totals[k] = (totals[k] || 0) + row.counts[k]; sum += row.counts[k]; }); });
        out.totals = totals;
        out.total = sum;
        out.ok = sum === 0;
        out.pagesWithDefects = out.matrix.filter(function (r) { return r.total > 0; }).length;
        if (opts.compact) {
          var map = new Map();
          out.matrix.forEach(function (row) {
            (row.defects || []).forEach(function (d) {
              var key = d.type + '|' + d.selector + '|' + (d.detail || '') + '|' + (d.url || '');
              var e = map.get(key);
              if (!e) { e = Object.assign({}, d, { pages: [] }); map.set(key, e); }
              if (e.pages.length < 8) e.pages.push(row.id);
              else e.morePages = (e.morePages || 0) + 1;
            });
            delete row.defects;
          });
          out.defects = Array.from(map.values());
        }
        api.progress.running = false;
        api.last = out;
        return out;
      });
    });
  }

  var api = {
    version: VERSION, probe: probe, walk: walk, targets: targets, waitReady: waitReady,
    selfTest: selfTest, selector: selector, LEAK_TERMS: LEAK_TERMS, last: null, progress: null
  };
  W.DC_QA = api;
  if (W.DC_QA_NO_AUTORUN || D.readyState === 'loading') return { installed: true, version: VERSION };
  return probe({});
})();
