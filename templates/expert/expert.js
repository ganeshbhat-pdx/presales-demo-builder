/* Instant Expert page behaviour. Classic script, no network, no modules.
   Reads its data from <script id="dc-expert-data" type="application/json">.
   Progress (sections explored, words known, best quiz score) is kept in
   localStorage under D.storageKey; every read and write is wrapped so a
   blocked or private browser still gets a working page. */
(function () {
  'use strict';
  var root = document.documentElement;
  var errors = 0;
  root.setAttribute('data-expert-errors', '0');
  window.addEventListener('error', function () { errors++; root.setAttribute('data-expert-errors', String(errors)); });

  var D = JSON.parse(document.getElementById('dc-expert-data').textContent);
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function inView(el) {
    var r = el.getBoundingClientRect();
    return r.bottom > 80 && r.top < window.innerHeight - 80;
  }
  function typing(e) {
    var t = e.target;
    return t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
  }

  /* ------------------------------------------------------------ saved progress */
  var KEY = D.storageKey;
  var S = (function () {
    var base = { v: 1, visited: [], known: [], learning: [], quizBest: null, quizLast: null, quizAttempts: 0 };
    try {
      var raw = window.localStorage.getItem(KEY);
      if (raw) {
        var o = JSON.parse(raw);
        Object.keys(base).forEach(function (k) { if (o && o[k] !== undefined && o[k] !== null) { base[k] = o[k]; } });
      }
    } catch (e) { /* storage blocked: progress lasts for this visit only */ }
    return base;
  })();
  function save() {
    S.readiness = readiness();
    S.updatedAt = new Date().toISOString();
    try { window.localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* storage blocked: keep going */ }
  }
  function has(list, x) { return list.indexOf(x) >= 0; }
  function add(list, x) { if (!has(list, x)) { list.push(x); } }
  function drop(list, x) { var i = list.indexOf(x); if (i >= 0) { list.splice(i, 1); } }

  var termKeys = D.jargon.map(function (j) { return j.term.toLowerCase(); });

  /* ------------------------------------------------------------ readiness */
  function parts() {
    var nSec = D.sections.length;
    var visited = S.visited.filter(function (id) { return D.sections.some(function (s) { return s.id === id; }); }).length;
    var known = S.known.filter(function (t) { return has(termKeys, t); }).length;
    return {
      visited: visited, nSec: nSec, known: known, nTerms: termKeys.length, quizBest: S.quizBest,
      explored: nSec ? visited / nSec : 0, words: termKeys.length ? known / termKeys.length : 0,
      quiz: S.quizBest == null ? 0 : S.quizBest / 100
    };
  }
  function readiness() {
    var p = parts();
    return Math.round(100 * (0.2 * p.explored + 0.3 * p.words + 0.5 * p.quiz));
  }
  function verdict(r) {
    if (r >= 80) { return 'Ready to walk in. Skim the cheat sheet just before the meeting.'; }
    var p = parts();
    var lead = r >= 50 ? 'Nearly there. ' : r >= 20 ? 'Building up. ' : 'Just getting started. ';
    var next;
    if (p.visited < 2) { next = 'Read the customer and the industry first.'; }
    else if (p.quizBest == null) { next = 'Next: take the quiz.'; }
    else if (p.quizBest < 80) { next = 'Next: take the quiz again until you score 80 per cent.'; }
    else if (p.words < 0.6) { next = 'Next: practise the words with the flashcards.'; }
    else { next = 'Next: explore the sections without a tick.'; }
    return lead + next;
  }
  function setRing(svg, pct) {
    var v = svg && svg.querySelector('.val');
    if (v) { v.style.strokeDashoffset = String(100 - Math.max(0, Math.min(100, pct))); }
  }
  function updateReady() {
    var r = readiness(), p = parts();
    $$('.js-ready').forEach(function (el) { el.textContent = r + '%'; });
    $$('svg.ring').forEach(function (svg) { setRing(svg, r); });
    var v = $('#readyVerdict');
    if (v) { v.textContent = verdict(r); }
    function row(id, frac, label) {
      var el = document.getElementById(id);
      if (!el) { return; }
      el.querySelector('i').style.width = Math.round(frac * 100) + '%';
      el.parentNode.querySelector('em').textContent = label;
    }
    row('rbExplored', p.explored, p.visited + '/' + p.nSec);
    row('rbWords', p.words, p.known + '/' + p.nTerms);
    row('rbQuiz', p.quiz, p.quizBest == null ? 'none' : p.quizBest + '%');
    var mini = $('#readyMini');
    if (mini) { mini.setAttribute('aria-label', 'Your readiness: ' + r + ' per cent. ' + verdict(r)); }
  }

  /* ------------------------------------------------------------ section nav, scrollspy, explored */
  var navLinks = $$('.secnav a[data-sec]');
  var secs = D.sections.map(function (s) { return s.id; }).concat(['sources'])
    .map(function (id) { return document.getElementById(id); }).filter(Boolean);
  var navAll = $$('.secnav a');
  var active = null, visitTimer = null;
  function markSeen() {
    navLinks.forEach(function (a) { a.classList.toggle('seen', has(S.visited, a.getAttribute('data-sec'))); });
  }
  function visit(id) {
    if (!id || has(S.visited, id) || !D.sections.some(function (s) { return s.id === id; })) { return; }
    add(S.visited, id);
    save(); markSeen(); updateReady();
  }
  function setActive(id) {
    if (id === active) { return; }
    active = id;
    navAll.forEach(function (a) {
      var on = a.getAttribute('href') === '#' + id;
      a.classList.toggle('on', on);
      if (on) {
        a.setAttribute('aria-current', 'true');
        var ol = a.parentNode.parentNode;
        if (ol.scrollWidth > ol.clientWidth + 4) { ol.scrollLeft = Math.max(0, a.parentNode.offsetLeft - 24); }
      } else { a.removeAttribute('aria-current'); }
    });
    clearTimeout(visitTimer);
    visitTimer = setTimeout(function () { visit(id); }, 1200);
  }
  function spy() {
    var line = window.innerHeight * 0.35, cur = null;
    secs.forEach(function (s) { if (s.getBoundingClientRect().top <= line) { cur = s.id; } });
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4 && secs.length) {
      var last = secs[secs.length - 1];
      if (last.getBoundingClientRect().top < window.innerHeight) { cur = last.id; }
    }
    setActive(cur);
  }
  var ticking = false;
  window.addEventListener('scroll', function () {
    if (ticking) { return; }
    ticking = true;
    window.requestAnimationFrame(function () { ticking = false; spy(); });
  }, { passive: true });
  window.addEventListener('resize', spy);
  document.addEventListener('click', function (e) {
    var sec = e.target.closest && e.target.closest('.sec');
    if (sec && sec.id && D.sections.some(function (s) { return s.id === sec.id; })) { visit(sec.id); }
  });

  /* ------------------------------------------------------------ prototype links (one named window) */
  function openProto(href) {
    var w = window.open(href, 'dc-demo');
    if (w) { try { w.focus(); } catch (e) { /* another window owns focus */ } }
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a.proto');
    if (!a) { return; }
    e.preventDefault();
    openProto(a.getAttribute('href'));
  });
  function protoButton(hash, title, small) {
    if (!hash) { return ''; }
    var label = 'See it in the prototype';
    if (!D.prototype.found) {
      return '<span class="btn btn-line' + (small ? ' sm' : '') + '" aria-disabled="true" title="The prototype has not been built yet">' +
        'Planned: ' + esc(title || hash) + '</span>';
    }
    return '<a class="btn btn-red proto" target="dc-demo" href="' + esc(D.prototype.href + hash) + '">' + D.icons.play +
      '<span>' + label + '</span></a>' + (title ? '<div class="proto-note">Opens "' + esc(title) + '" in the prototype window</div>' : '');
  }

  /* ------------------------------------------------------------ value chain */
  function pickStage(id) {
    $$('.vc-svg .stage').forEach(function (g) { g.classList.toggle('on', g.getAttribute('data-vc') === id); });
    $$('.vc-card').forEach(function (c) { c.classList.toggle('on', c.getAttribute('data-vc') === id); });
  }
  $$('.vc-svg .stage').forEach(function (g) {
    g.addEventListener('click', function () { pickStage(g.getAttribute('data-vc')); });
    g.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pickStage(g.getAttribute('data-vc')); }
    });
  });

  /* ------------------------------------------------------------ processes */
  var procById = {};
  D.processes.forEach(function (p) { procById[p.id] = p; });
  function selectProc(pid, focus) {
    $$('.tab[data-proc]').forEach(function (t) {
      var on = t.getAttribute('data-proc') === pid;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      if (on && focus) { t.focus(); }
    });
    $$('.proc-panel').forEach(function (p) { p.hidden = p.getAttribute('data-proc') !== pid; });
  }
  function selectStep(pid, sid) {
    var p = procById[pid];
    if (!p) { return; }
    var idx = 0;
    p.steps.forEach(function (s, i) { if (s.id === sid) { idx = i; } });
    var s = p.steps[idx];
    $$('.lane-svg[data-proc="' + pid + '"] .step').forEach(function (g) { g.classList.toggle('on', g.getAttribute('data-step') === s.id); });
    var box = $('.step-detail[data-proc="' + pid + '"]');
    if (!box) { return; }
    var html = '<div><p class="sd-meta">Step ' + (idx + 1) + ' of ' + p.steps.length + ' &middot; ' + esc(s.actorName) + '</p>' +
      '<p class="sd-name">' + esc(s.name) + '</p>';
    if (s.wrong) { html += '<div class="sd-row"><b>What goes wrong</b><div class="sd-wrong">' + esc(s.wrong) + '</div></div>'; }
    if (s.who) { html += '<div class="sd-row"><b>Who feels it</b><div>' + esc(s.who) + '</div></div>'; }
    if (!s.wrong && !s.who) { html += '<p class="muted">This step usually runs smoothly. It sets up the steps that follow.</p>'; }
    html += '</div><div class="sd-side">' + (s.scene ? protoButton(s.scene, s.sceneTitle) :
      '<span class="proto-note">Not shown in the prototype</span>') +
      '<div class="sd-nav"><button class="btn btn-line" data-stepnav="-1"' + (idx === 0 ? ' disabled' : '') + '>Previous</button>' +
      '<button class="btn btn-line" data-stepnav="1"' + (idx === p.steps.length - 1 ? ' disabled' : '') + '>Next step</button></div></div>';
    box.innerHTML = html;
    box.setAttribute('data-step', s.id);
  }
  $$('.tab[data-proc]').forEach(function (t, i, all) {
    t.addEventListener('click', function () { selectProc(t.getAttribute('data-proc')); });
    t.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!d) { return; }
      e.preventDefault();
      selectProc(all[(i + d + all.length) % all.length].getAttribute('data-proc'), true);
    });
  });
  $$('.lane-svg .step').forEach(function (g) {
    var pid = g.closest('.lane-svg').getAttribute('data-proc');
    g.addEventListener('click', function () { selectStep(pid, g.getAttribute('data-step')); });
    g.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectStep(pid, g.getAttribute('data-step')); }
    });
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-stepnav]');
    if (!b) { return; }
    var box = b.closest('.step-detail'), pid = box.getAttribute('data-proc'), p = procById[pid];
    var idx = 0;
    p.steps.forEach(function (s, i) { if (s.id === box.getAttribute('data-step')) { idx = i; } });
    var n = Math.max(0, Math.min(p.steps.length - 1, idx + Number(b.getAttribute('data-stepnav'))));
    selectStep(pid, p.steps[n].id);
  });
  $$('.stepper .sbtn').forEach(function (b) {
    b.addEventListener('click', function () {
      var li = b.parentNode, open = !li.classList.contains('open');
      li.classList.toggle('open', open);
      b.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  D.processes.forEach(function (p) {
    var first = p.steps.filter(function (s) { return s.wrong; })[0] || p.steps[0];
    selectStep(p.id, first.id);
  });
  if (D.processes.length) { selectProc(D.processes[0].id); }

  /* ------------------------------------------------------------ jargon decoder */
  var jq = $('#jq'), cat = 'all';
  var termEls = $$('.term[data-i]');
  var hay = D.jargon.map(function (j) {
    return [j.term, j.plain, j.sentence, j.notToConfuse || '', j.pronounce || '', j.category || ''].join(' ').toLowerCase();
  });
  function visibleTerms() {
    var q = (jq && jq.value || '').trim().toLowerCase();
    return D.jargon.map(function (j, i) { return i; }).filter(function (i) {
      var okCat = cat === 'all' || (D.jargon[i].category || 'Other') === cat;
      return okCat && (!q || q.split(/\s+/).every(function (w) { return hay[i].indexOf(w) >= 0; }));
    });
  }
  function filterTerms() {
    var vis = visibleTerms();
    termEls.forEach(function (el) {
      var i = Number(el.getAttribute('data-i'));
      el.hidden = vis.indexOf(i) < 0;
      el.classList.toggle('known', has(S.known, termKeys[i]));
    });
    var c = $('#jcount');
    if (c) { c.textContent = vis.length === D.jargon.length ? '' : 'Showing ' + vis.length + ' of ' + D.jargon.length + ' words'; }
    var em = $('#jempty');
    if (em) { em.hidden = vis.length > 0; }
  }
  if (jq) { jq.addEventListener('input', filterTerms); }
  $$('.cat[data-cat]').forEach(function (b) {
    b.addEventListener('click', function () {
      cat = b.getAttribute('data-cat');
      $$('.cat[data-cat]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      filterTerms();
    });
  });

  /* flashcards */
  var flash = $('#flash'), deck = [], fi = 0, flipped = false;
  function shuffle(a) {
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function tally() {
    var k = 0, l = 0;
    deck.forEach(function (i) { if (has(S.known, termKeys[i])) { k++; } else if (has(S.learning, termKeys[i])) { l++; } });
    var n = deck.length || 1, left = deck.length - k - l;
    $('#tk').textContent = k; $('#tl').textContent = l; $('#tleft').textContent = left;
    $('#tbk').style.width = (100 * k / n) + '%';
    $('#tbl').style.width = (100 * l / n) + '%';
  }
  function showCard() {
    var box = $('#fbox');
    flipped = false;
    if (fi >= deck.length) {
      var k = deck.filter(function (i) { return has(S.known, termKeys[i]); }).length;
      box.innerHTML = '<div class="fdone"><b>You know ' + k + ' of ' + deck.length + ' words</b>' +
        '<p class="muted">' + (k === deck.length ? 'Every word in this set. Try the quiz next.' : 'Go round again with the ones you are still learning.') + '</p>' +
        '<div class="fctl">' + (k < deck.length ? '<button class="btn btn-primary" id="fAgain">Practise the rest</button>' : '') +
        '<button class="btn btn-line" id="fAll">Shuffle all and start again</button>' +
        '<a class="btn btn-line" href="#quiz">Go to the quiz</a></div></div>';
      $('#fctl').hidden = true;
      var again = $('#fAgain');
      if (again) { again.addEventListener('click', function () { startFlash(true); }); }
      $('#fAll').addEventListener('click', function () { startFlash(false, true); });
      tally();
      return;
    }
    $('#fctl').hidden = false;
    var j = D.jargon[deck[fi]];
    box.innerHTML = '<div class="fcard" id="fcard"><div class="fcard-in" tabindex="0" role="button" aria-label="Flip the card">' +
      '<div class="face front"><div class="ft">' + esc(j.term) + '</div>' +
      (j.pronounce ? '<div class="fp">Say it: ' + esc(j.pronounce) + '</div>' : '') +
      '<div class="fh">Card ' + (fi + 1) + ' of ' + deck.length + '. What does it mean? Click or press Space to check.</div></div>' +
      '<div class="face back" aria-hidden="true"><div class="bt">' + esc(j.term) + '</div><p class="bp">' + esc(j.plain) + '</p>' +
      '<p class="bs">' + esc(j.sentence) + '</p>' + (j.notToConfuse ? '<p class="bn"><b>Not to be confused with:</b> ' + esc(j.notToConfuse) + '</p>' : '') +
      '</div></div></div>';
    var inner = $('#fcard .fcard-in');
    inner.addEventListener('click', flip);
    inner.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); flip(); }
    });
    if (flash.contains(document.activeElement) || document.activeElement === document.body) {
      inner.focus({ preventScroll: true });
    }
    tally();
  }
  function flip() {
    var c = $('#fcard');
    if (!c) { return; }
    flipped = !flipped;
    c.classList.toggle('flipped', flipped);
    c.querySelector('.front').setAttribute('aria-hidden', flipped ? 'true' : 'false');
    c.querySelector('.back').setAttribute('aria-hidden', flipped ? 'false' : 'true');
  }
  function mark(knowIt) {
    if (fi >= deck.length) { return; }
    var t = termKeys[deck[fi]];
    if (knowIt) { add(S.known, t); drop(S.learning, t); } else { add(S.learning, t); drop(S.known, t); }
    save(); updateReady(); filterTerms();
    fi++;
    showCard();
  }
  function startFlash(onlyLearning, reshuffle) {
    var vis = visibleTerms();
    if (!vis.length) { vis = D.jargon.map(function (j, i) { return i; }); }
    if (onlyLearning) { vis = vis.filter(function (i) { return !has(S.known, termKeys[i]); }); }
    var fresh = vis.filter(function (i) { return !has(S.known, termKeys[i]); });
    var knownOnes = vis.filter(function (i) { return has(S.known, termKeys[i]); });
    deck = reshuffle ? shuffle(vis.slice()) : shuffle(fresh).concat(shuffle(knownOnes));
    fi = 0;
    flash.classList.add('on');
    $('#jgrid').hidden = true;
    $('#flashBtn').setAttribute('aria-pressed', 'true');
    $('#flashBtn span').textContent = 'Back to the word list';
    showCard();
    var fc = $('#fcard .fcard-in');
    if (fc) { fc.focus({ preventScroll: true }); }
    var r = flash.getBoundingClientRect();
    if (r.top < 0 || r.top > window.innerHeight * 0.5) { flash.scrollIntoView({ block: 'start' }); }
  }
  function stopFlash() {
    flash.classList.remove('on');
    $('#jgrid').hidden = false;
    $('#flashBtn').setAttribute('aria-pressed', 'false');
    $('#flashBtn span').textContent = 'Practise with flashcards';
  }
  if (flash) {
    $('#flashBtn').addEventListener('click', function () { if (flash.classList.contains('on')) { stopFlash(); } else { startFlash(false); } });
    $('#fKnow').addEventListener('click', function () { mark(true); });
    $('#fLearn').addEventListener('click', function () { mark(false); });
    $('#fFlip').addEventListener('click', flip);
    $('#fShuffle').addEventListener('click', function () { startFlash(false, true); });
  }

  /* ------------------------------------------------------------ tough questions */
  function setAcc(btn, open) {
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    document.getElementById(btn.getAttribute('aria-controls')).classList.toggle('open', open);
  }
  $$('.acc button.q').forEach(function (b) {
    b.addEventListener('click', function () { setAcc(b, b.getAttribute('aria-expanded') !== 'true'); });
  });
  var accAll = $('#accAll');
  if (accAll) {
    accAll.addEventListener('click', function () {
      var open = accAll.getAttribute('aria-pressed') !== 'true';
      $$('.acc button.q').forEach(function (b) { setAcc(b, open); });
      accAll.setAttribute('aria-pressed', open ? 'true' : 'false');
      accAll.textContent = open ? 'Close all answers' : 'Open all answers';
    });
  }

  /* ------------------------------------------------------------ quiz */
  var Q = { i: 0, picks: [], done: false };
  var qbox = $('#qbox');
  var LETTERS = 'ABCDE';
  function dots() {
    return '<div class="dots" aria-hidden="true">' + D.quiz.map(function (q, i) {
      var c = (Q.picks[i] == null ? '' : (Q.picks[i] === q.answer ? 'ok' : 'no')) + (i === Q.i && !Q.done ? ' cur' : '');
      return '<i class="' + c + '"></i>';
    }).join('') + '</div>';
  }
  function renderQ() {
    if (!qbox) { return; }
    if (Q.done) { return renderResult(); }
    var q = D.quiz[Q.i], picked = Q.picks[Q.i], answered = picked != null;
    var h = '<div class="qhead"><span>Question ' + (Q.i + 1) + ' of ' + D.quiz.length + '</span>' + dots() + '</div>' +
      '<div class="qcard"><p class="qq" id="qq">' + esc(q.q) + '</p><div class="opts" role="group" aria-labelledby="qq">';
    q.options.forEach(function (o, k) {
      var cls = 'opt';
      if (answered && k === q.answer) { cls += ' right'; }
      if (answered && k === picked && picked !== q.answer) { cls += ' wrong'; }
      h += '<button class="' + cls + '" data-k="' + k + '"' + (answered ? ' disabled' : '') + '><span class="L">' + LETTERS[k] + '</span><span>' + esc(o) + '</span></button>';
    });
    h += '</div>';
    if (answered) {
      var ok = picked === q.answer;
      h += '<div class="why on ' + (ok ? 'ok' : 'no') + '" role="status"><b>' + (ok ? 'Right.' : 'Not quite. The answer is ' + LETTERS[q.answer] + '.') + '</b>' + esc(q.why) + '</div>';
    } else {
      h += '<div class="why" role="status"></div>';
    }
    h += '<div class="qnav"><span class="hint">Press ' + LETTERS.slice(0, q.options.length).split('').join(', ') + ' or 1 to ' + q.options.length +
      (answered ? ', then Enter' : '') + '</span><span>' +
      (Q.i > 0 ? '<button class="btn btn-line" id="qPrev">Back</button> ' : '') +
      '<button class="btn btn-primary" id="qNext"' + (answered ? '' : ' disabled') + '>' + (Q.i === D.quiz.length - 1 ? 'See my score' : 'Next question') + '</button></span></div></div>';
    qbox.innerHTML = h;
    $$('.opt', qbox).forEach(function (b) { b.addEventListener('click', function () { answer(Number(b.getAttribute('data-k'))); }); });
    $('#qNext').addEventListener('click', next);
    var prev = $('#qPrev');
    if (prev) { prev.addEventListener('click', function () { Q.i--; renderQ(); }); }
  }
  function answer(k) {
    if (Q.done || Q.picks[Q.i] != null || k >= D.quiz[Q.i].options.length) { return; }
    Q.picks[Q.i] = k;
    visit('quiz');
    renderQ();
    var n = $('#qNext');
    if (n) { n.focus({ preventScroll: true }); }
  }
  function next() {
    if (Q.picks[Q.i] == null) { return; }
    if (Q.i < D.quiz.length - 1) { Q.i++; renderQ(); return; }
    Q.done = true;
    var right = D.quiz.filter(function (q, i) { return Q.picks[i] === q.answer; }).length;
    var pct = Math.round(100 * right / D.quiz.length);
    S.quizLast = pct;
    S.quizAttempts = (S.quizAttempts || 0) + 1;
    S.quizBest = S.quizBest == null ? pct : Math.max(S.quizBest, pct);
    save(); updateReady();
    renderQ();
  }
  function renderResult() {
    var right = D.quiz.filter(function (q, i) { return Q.picks[i] === q.answer; }).length;
    var pct = Math.round(100 * right / D.quiz.length);
    var v = pct >= 80 ? 'Strong. You know this world.' : pct >= 60 ? 'Close. Read the ones you missed, then try again.' : 'Worth another look before the demo.';
    var missed = D.quiz.map(function (q, i) { return { q: q, i: i }; }).filter(function (x) { return Q.picks[x.i] !== x.q.answer; });
    var h = '<div class="qhead"><span>Your result</span>' + dots() + '</div><div class="qcard qresult">' +
      '<div class="score">' + pct + '%</div><p class="verdict">' + esc(v) + '</p><p class="muted">' + right + ' of ' + D.quiz.length + ' right</p>' +
      '<div class="fctl"><button class="btn btn-primary" id="qAgain">Try again</button><a class="btn btn-line" href="#cheat">Open the cheat sheet</a></div>' +
      '<p class="qbest">Best score on this computer: ' + S.quizBest + '% after ' + S.quizAttempts + ' attempt' + (S.quizAttempts === 1 ? '' : 's') + '</p>';
    if (missed.length) {
      h += '<ol class="missed">' + missed.map(function (x) {
        return '<li><b>' + esc(x.q.q) + '</b><br><span class="ra">' + esc(x.q.options[x.q.answer]) + '.</span> ' + esc(x.q.why) + '</li>';
      }).join('') + '</ol>';
    }
    qbox.innerHTML = h + '</div>';
    $('#qAgain').addEventListener('click', function () { Q = { i: 0, picks: [], done: false }; renderQ(); });
  }

  /* ------------------------------------------------------------ keyboard */
  document.addEventListener('keydown', function (e) {
    if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) { return; }
    var k = e.key;
    if (flash && flash.classList.contains('on') && (active === 'jargon' || flash.contains(document.activeElement) || inView(flash))) {
      if (k === ' ' || k === 'Enter') { if (document.activeElement && document.activeElement.tagName === 'BUTTON') { return; } e.preventDefault(); flip(); return; }
      if (k === 'k' || k === 'K' || k === 'ArrowRight') { e.preventDefault(); mark(true); return; }
      if (k === 'l' || k === 'L' || k === 'ArrowLeft') { e.preventDefault(); mark(false); return; }
      if (k === 's' || k === 'S') { e.preventDefault(); startFlash(false, true); return; }
      if (k === 'Escape') { e.preventDefault(); stopFlash(); return; }
    }
    if (active === 'quiz' && !Q.done && qbox) {
      var n = '12345'.indexOf(k), L = 'abcde'.indexOf(k.toLowerCase());
      var idx = n >= 0 ? n : L;
      if (idx >= 0 && k.length === 1) { e.preventDefault(); answer(idx); return; }
      if (k === 'Enter' && Q.picks[Q.i] != null && (!document.activeElement || document.activeElement.tagName !== 'BUTTON')) { e.preventDefault(); next(); }
    }
  });

  /* ------------------------------------------------------------ misc */
  $$('[data-print]').forEach(function (b) { b.addEventListener('click', function () { window.print(); }); });
  var cd = $('[data-countdown]');
  if (cd) {
    var parts0 = cd.getAttribute('data-countdown').split('-');
    var t = Date.UTC(+parts0[0], +parts0[1] - 1, +parts0[2]);
    var now = new Date(), today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    var days = Math.round((t - today) / 86400000);
    cd.textContent = days > 1 ? '(in ' + days + ' days)' : days === 1 ? '(tomorrow)' : days === 0 ? '(today)' : '(' + Math.abs(days) + ' days ago)';
  }
  var mini = $('#readyMini');
  if (mini) {
    mini.addEventListener('click', function () {
      var card = document.getElementById('readyCard');
      if (card) { card.scrollIntoView({ block: 'center' }); }
    });
  }

  markSeen();
  filterTerms();
  renderQ();
  updateReady();
  spy();
  root.setAttribute('data-expert-ready', '1');
})();
