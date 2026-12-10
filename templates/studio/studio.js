/* Demo Studio: small enhancements only. The page reads fully without them. Inlined by build_studio.py. */
(function () {
  'use strict';
  var D = document;

  function store(key, value) {
    try {
      if (value === undefined) return window.localStorage.getItem('dc-studio-' + key);
      window.localStorage.setItem('dc-studio-' + key, value);
    } catch (e) { return null; }
    return null;
  }

  /* Countdown: recomputed against the viewer's own today, so an old page never shows a wrong count. */
  var cd = D.querySelector('[data-demo-date]');
  if (cd) {
    var p = cd.getAttribute('data-demo-date').split('-');
    var demo = Date.UTC(+p[0], +p[1] - 1, +p[2]);
    var now = new Date();
    var today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    var days = Math.round((demo - today) / 86400000);
    var big = cd.querySelector('.big'), small = cd.querySelector('.small-t');
    if (big && small) {
      if (days > 1) { big.textContent = days; small.textContent = 'days to the demo'; }
      else if (days === 1) { big.textContent = '1'; small.textContent = 'day to the demo'; }
      else if (days === 0) { big.textContent = 'Today'; small.textContent = 'is demo day'; }
      else if (days === -1) { big.textContent = '1'; small.textContent = 'day since the demo'; }
      else { big.textContent = -days; small.textContent = 'days since the demo'; }
    }
  }

  /* Instant Expert readiness, kept by the pack itself in this browser (same origin as this page). */
  var er = D.querySelector('[data-ready-key]');
  if (er) {
    var saved0 = null;
    try { saved0 = JSON.parse(window.localStorage.getItem(er.getAttribute('data-ready-key')) || 'null'); } catch (e) { saved0 = null; }
    if (saved0 && typeof saved0.readiness === 'number' && isFinite(saved0.readiness)) {
      var pct = Math.max(0, Math.min(100, Math.round(saved0.readiness)));
      var slot = er.querySelector('.ring-slot');
      var svg = er.querySelector('svg.ring');
      var fg = svg && svg.querySelector('.fg');
      var c = 2 * Math.PI * 25;
      if (fg) fg.setAttribute('stroke-dasharray', (c * pct / 100).toFixed(1) + ' ' + c.toFixed(1));
      var tx = svg && svg.querySelector('text');
      if (tx) tx.textContent = pct + '%';
      if (slot) slot.hidden = false;
      var b = er.querySelector('.rt b'), s = er.querySelector('.rt span');
      if (b) b.textContent = 'Readiness';
      if (s) {
        var bits = [];
        if (typeof saved0.quizBest === 'number') bits.push('best quiz score ' + Math.round(saved0.quizBest) + '%');
        if (saved0.known && saved0.known.length) bits.push(saved0.known.length + ' words learned');
        var line = bits.join(', ');
        s.textContent = line ? line.charAt(0).toUpperCase() + line.slice(1) + '.' : 'From what you have read and practised so far.';
      }
    }
  }

  /* Gallery tabs */
  var tabs = D.querySelectorAll('[role="tab"]');
  function show(id) {
    var found = false;
    tabs.forEach(function (t) {
      var on = t.getAttribute('aria-controls') === id;
      if (on) found = true;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      var panel = D.getElementById(t.getAttribute('aria-controls'));
      if (panel) panel.hidden = !on;
    });
    if (found) store('tab', id);
    return found;
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { show(t.getAttribute('aria-controls')); });
    t.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      var list = Array.prototype.slice.call(tabs);
      var next = list[(i + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length];
      show(next.getAttribute('aria-controls'));
      next.focus();
    });
  });
  var saved = store('tab');
  if (saved && D.getElementById(saved)) show(saved);

  /* "Show all" under a long gallery */
  D.querySelectorAll('[data-more]').forEach(function (b) {
    b.addEventListener('click', function () {
      b.parentNode.querySelectorAll('.more-hidden, .m-hide').forEach(function (el) { el.classList.remove('more-hidden', 'm-hide'); });
      b.hidden = true;
    });
  });

  /* Lightbox for screenshots: the thumbnail itself opens the prototype at that screen. */
  var lb = D.getElementById('lb');
  if (lb && typeof lb.showModal === 'function') {
    var img = lb.querySelector('img'), cap = lb.querySelector('.lbcap'), open = lb.querySelector('.lbopen');
    D.addEventListener('click', function (e) {
      var z = e.target.closest ? e.target.closest('.zoom') : null;
      if (z) {
        e.preventDefault();
        e.stopPropagation();
        img.src = z.getAttribute('data-full');
        img.alt = z.getAttribute('data-title') || '';
        cap.textContent = z.getAttribute('data-title') || '';
        if (z.getAttribute('data-href')) { open.href = z.getAttribute('data-href'); open.hidden = false; }
        else open.hidden = true;
        lb.showModal();
        return;
      }
      if (e.target === lb || (e.target.closest && e.target.closest('.lbclose'))) lb.close();
    });
  } else {
    D.querySelectorAll('.zoom').forEach(function (z) { z.hidden = true; });
  }

  /* ---------------------------------------------------------------- the Research wall */
  /* Motion follows DESIGN 16.4: entrances and moves use the CSS tokens; number count-ups take
     COUNT_MS (inside the 900 to 1400 ms allowance); story beats hold for reading time. With
     reduced motion asked for, numbers, bars and tips simply show their final state. */
  var COUNT_MS = 1200;
  var STAGGER_MS = 90;
  var reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var wall = D.getElementById('research-wall');
  var memKey = 'dc-studio:' + location.pathname + ':';
  function mem(key, value) {
    try {
      if (value === undefined) return JSON.parse(window.sessionStorage.getItem(memKey + key) || 'null');
      window.sessionStorage.setItem(memKey + key, JSON.stringify(value));
    } catch (e) { return null; }
    return null;
  }
  function easeOut(t) { return 1 - Math.pow(1 - t, 3); }

  if (wall) {
    var seen = mem('seen');            // numbers and bar widths from the last time this tab showed the page
    var first = !seen;
    seen = seen || { counts: {}, grow: {}, latest: '' };

    /* Count-ups: from the number shown last time (or from zero on the first look) to the new one. */
    var counts = {};
    var counting = [];
    var settled = false;
    wall.querySelectorAll('[data-count]').forEach(function (el) {
      var id = el.getAttribute('data-count'), to = parseInt(el.textContent, 10);
      if (!isFinite(to)) return;
      counts[id] = to;
      var from = first ? 0 : (typeof seen.counts[id] === 'number' ? seen.counts[id] : to);
      if (reduce || from === to || !window.requestAnimationFrame) return;
      var start = null;
      el.textContent = from;
      counting.push([el, to]);
      window.requestAnimationFrame(function step(ts) {
        if (settled) { el.textContent = to; return; }
        if (start === null) start = ts;
        var t = Math.min(1, (ts - start) / COUNT_MS);
        el.textContent = Math.round(from + (to - from) * easeOut(t));
        if (t < 1) window.requestAnimationFrame(step);
      });
    });

    /* A hidden or throttled tab may hold animation frames back: the true numbers always land. */
    if (counting.length) {
      window.setTimeout(function () {
        settled = true;
        counting.forEach(function (c) { c[0].textContent = c[1]; });
      }, COUNT_MS + 400);
    }

    /* Coverage bars grow from where they were (CSS: width over --dur-story). */
    var grow = {};
    var growing = [];
    wall.querySelectorAll('[data-grow]').forEach(function (el) {
      var id = el.getAttribute('data-grow'), to = el.style.width;
      grow[id] = to;
      var from = first ? '0%' : (seen.grow[id] || to);
      if (reduce || from === to) return;
      el.style.width = from;
      growing.push([el, to]);
    });
    if (growing.length) {
      void wall.offsetWidth;   // commit the starting widths, so the change below is a transition
      growing.forEach(function (g) { g[0].style.width = g[1]; });
    }

    /* New findings rise in, newest first; on the first look the top few cascade in. */
    var newest = seen.latest || '';
    var fresh = 0;
    wall.querySelectorAll('.feed li[data-ts]').forEach(function (li) {
      var ts = li.getAttribute('data-ts') || '';
      if (!reduce && ((first && fresh < 4) || (!first && ts > seen.latest))) {
        li.classList.add('is-new');
        li.style.animationDelay = (fresh * STAGGER_MS) + 'ms';
        fresh += 1;
      }
      if (ts > newest) newest = ts;
    });
    mem('seen', { counts: counts, grow: grow, latest: newest });

    /* "4 minutes ago", kept current while the page is open: a clock, not a story beat. */
    var agoEls = wall.querySelectorAll('time[data-ago]');
    var tickAgoTimes = function () {
      var now = Date.now();
      agoEls.forEach(function (t) {
        var at = Date.parse(t.getAttribute('data-ago'));
        if (!isFinite(at)) return;
        var mins = Math.floor((now - at) / 60000);
        if (mins < 0 || mins > 180) return;          // keep the server's own wording
        var hrs = Math.floor(mins / 60);
        t.textContent = mins < 1 ? 'just now' : mins === 1 ? '1 minute ago' : mins < 60 ? mins + ' minutes ago'
          : (hrs === 1 ? 'an hour ago' : hrs + ' hours ago');
      });
    };
    if (agoEls.length) { tickAgoTimes(); window.setInterval(tickAgoTimes, 30000); }

    /* Learn while you wait: one tip at a time, each held long enough to read it
       (2.5 s plus 230 ms a word, never more than 14 s), paused on hover, focus or the pause button. */
    var tick = wall.querySelector('[data-tick]');
    var tips = [];
    try { tips = JSON.parse((tick && tick.querySelector('[data-tick-list]') || {}).textContent || '[]'); } catch (e) { tips = []; }
    if (tick && tips.length > 1) {
      var box = tick.querySelector('[data-tick-text]'), lab = box.querySelector('.tk-l'), txt = box.querySelector('.tk-x');
      var pauseBtn = tick.querySelector('[data-tick-pause]'), nextBtn = tick.querySelector('[data-tick-next]');
      var at = 0, timer = null, held = false, paused = reduce || mem('tipsPaused') === true;
      if (reduce) pauseBtn.hidden = true;
      var label = function () {
        pauseBtn.setAttribute('aria-pressed', paused ? 'true' : 'false');
        pauseBtn.setAttribute('aria-label', paused ? 'Play the tips' : 'Pause the tips');
      };
      label();
      var holdFor = function (i) {
        var words = (tips[i][0] + ' ' + tips[i][1]).split(/\s+/).length;
        return Math.min(14000, 2500 + 230 * words);
      };
      var put = function (i) {
        lab.textContent = tips[i][0];
        lab.hidden = !tips[i][0];
        txt.textContent = tips[i][1];
      };
      var showTip = function (i) {
        at = (i + tips.length) % tips.length;
        if (reduce) { put(at); return; }
        box.classList.add('out');
        window.setTimeout(function () { put(at); box.classList.remove('out'); }, 240);
      };
      var schedule = function () {
        window.clearTimeout(timer);
        if (paused || held) return;
        timer = window.setTimeout(function () {
          if (!D.hidden) showTip(at + 1);
          schedule();
        }, holdFor(at));
      };
      pauseBtn.addEventListener('click', function () {
        paused = !paused;
        mem('tipsPaused', paused);       // a live reload keeps the choice
        label();
        schedule();
      });
      nextBtn.addEventListener('click', function () { showTip(at + 1); schedule(); });
      ['mouseenter', 'focusin'].forEach(function (ev) { tick.addEventListener(ev, function () { held = true; schedule(); }); });
      ['mouseleave', 'focusout'].forEach(function (ev) { tick.addEventListener(ev, function () { held = false; schedule(); }); });
      schedule();
    }

    /* While research runs, the page reloads itself when nobody is using it, so the wall fills in
       live (the research skill rebuilds this page after each batch of findings). The scroll
       position survives the reload. Once the stage is done the rebuilt page no longer asks for it. */
    var every = parseInt(wall.getAttribute('data-live-reload') || '0', 10);
    var back = mem('scroll');
    if (back && typeof back.y === 'number' && Date.now() - back.at < 120000) {
      try { window.scrollTo({ top: back.y, left: 0, behavior: 'instant' }); } catch (e) { window.scrollTo(0, back.y); }
      mem('scroll', null);
    }
    if (every >= 10) {
      var idleSince = Date.now();
      ['scroll', 'wheel', 'pointermove', 'pointerdown', 'keydown', 'touchstart'].forEach(function (ev) {
        window.addEventListener(ev, function () { idleSince = Date.now(); }, { passive: true });
      });
      window.setInterval(function () {
        if (D.hidden || (lb && lb.open) || Date.now() - idleSince < 12000) return;
        mem('scroll', { y: window.scrollY || 0, at: Date.now() });
        window.location.reload();
      }, every * 1000);
    }
  }
})();
