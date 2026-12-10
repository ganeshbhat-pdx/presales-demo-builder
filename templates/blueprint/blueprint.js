/* Solution Blueprint page script: classic script, no network, every feature degrades without it.
   Sets data-bp-ready="1" on <html> when set up, and data-bp-errors to the number of script errors. */
(function () {
  "use strict";
  var doc = document, root = doc.documentElement, errors = 0;
  window.addEventListener("error", function (e) {
    /* the browser's own ResizeObserver notice is not a script error */
    if (e && e.message && /ResizeObserver loop/.test(e.message)) return;
    errors++; root.setAttribute("data-bp-errors", String(errors));
  });
  var reduce = false;
  try { reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { reduce = false; }
  function $$(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }

  /* ---------- stages: a fixed design width scaled to fit its tile ---------- */
  function fit(tile) {
    var inner = tile.firstElementChild;
    if (!inner) return;
    inner.style.transform = "none";
    tile.style.width = "";
    var w = tile.clientWidth, iw = inner.offsetWidth || 1;
    /* in the zoom view a wide component never shrinks below readable: it pans sideways instead */
    var floor = tile.closest(".bp-modal") ? 0.62 : 0;
    var k = Math.max(floor, Math.min(1, w / iw));
    inner.style.transform = "scale(" + k.toFixed(4) + ")";
    if (iw * k > w + 1) tile.style.width = Math.ceil(iw * k) + "px";
    tile.style.height = Math.ceil(inner.offsetHeight * k) + "px";
  }
  function fitAll(scope) { $$(".bp-stage", scope).forEach(fit); }
  if (window.ResizeObserver) {
    var ro = new ResizeObserver(function (entries) {
      window.requestAnimationFrame(function () { entries.forEach(function (en) { fit(en.target); }); });
    });
    $$(".bp-stage").forEach(function (t) { ro.observe(t); });
  } else {
    window.addEventListener("resize", function () { fitAll(); });
  }
  fitAll();

  /* ---------- section highlight in the side nav and the jump menu: the last section whose top has passed ---------- */
  var links = $$("[data-nav]"), secs = [], ticking = false;
  links.forEach(function (a) { var s = doc.getElementById(a.getAttribute("data-nav")); if (s && secs.indexOf(s) < 0) secs.push(s); });
  function spy() {
    ticking = false;
    var cur = secs.length ? secs[0].id : "", line = Math.max(140, window.innerHeight * 0.35);
    secs.forEach(function (s) { if (s.getBoundingClientRect().top <= line) cur = s.id; });
    if (window.innerHeight + window.pageYOffset >= doc.documentElement.scrollHeight - 4 && secs.length) cur = secs[secs.length - 1].id;
    links.forEach(function (a) { a.setAttribute("aria-current", a.getAttribute("data-nav") === cur ? "true" : "false"); });
  }
  window.addEventListener("scroll", function () { if (!ticking) { ticking = true; window.requestAnimationFrame(spy); } }, { passive: true });
  window.addEventListener("hashchange", spy);
  window.addEventListener("load", spy);
  spy();
  var jump = doc.querySelector(".bp-jump");
  if (jump) jump.addEventListener("click", function (e) { if (e.target.closest("a")) jump.removeAttribute("open"); });

  /* ---------- count-ups: numbers land in 900 to 1400 ms ---------- */
  function countUp(el, to) {
    var dur = 1200, start = null, from = 0;
    if (reduce || !window.requestAnimationFrame) { el.textContent = String(to); return; }
    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min(1, (ts - start) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = String(Math.round(from + (to - from) * e));
      if (p < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }
  $$(".bp-stat b[data-count]").forEach(function (b) { countUp(b, parseInt(b.getAttribute("data-count"), 10) || 0); });

  /* ---------- motion tokens, demonstrated live ---------- */
  var motion = doc.querySelector(".bp-motion"), once = null;
  function playMotion() {
    var dots = $$(".bp-mo-dot", motion), n = doc.querySelector(".bp-count-n");
    if (once) { once.disconnect(); once = null; }
    if (reduce) {
      dots.forEach(function (d) { d.classList.add("bp-mo-end"); });
      var note = motion && motion.querySelector(".bp-rm-note"); if (note) note.hidden = false;
      if (n) n.textContent = n.getAttribute("data-to");
      return;
    }
    dots.forEach(function (d) {
      if (d.getAnimations) d.getAnimations().forEach(function (x) { x.cancel(); });
      d.classList.remove("bp-mo-end");
      var t = d.parentNode, dist = t.clientWidth - d.offsetWidth - 10;
      var ms = parseInt(d.getAttribute("data-ms"), 10) || 240, ease = d.getAttribute("data-ease") || "ease";
      if (d.animate) {
        var an = d.animate([{ transform: "translateX(0)" }, { transform: "translateX(" + dist + "px)" }], { duration: ms, easing: ease, fill: "forwards" });
        /* the end position is then held by a class, so it stays right when the window is resized */
        an.onfinish = function () { d.classList.add("bp-mo-end"); an.cancel(); };
      } else {
        d.classList.add("bp-mo-end");
      }
    });
    if (n) countUp(n, parseInt(n.getAttribute("data-to"), 10) || 0);
  }
  if (motion) {
    var pb = motion.querySelector('[data-act="play-motion"]');
    if (pb) pb.addEventListener("click", playMotion);
    if (window.IntersectionObserver) {
      once = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { if (en.isIntersecting && once) playMotion(); });
      }, { threshold: 0.45 });
      once.observe(motion);
    }
  }

  /* ---------- gallery filters ---------- */
  var gal = doc.getElementById("components");
  if (gal) {
    var cat = "all", scr = "";
    var empty = gal.querySelector(".bp-empty-f");
    function apply() {
      var shown = 0;
      $$(".bp-comp", gal).forEach(function (c) {
        var okc = cat === "all" || c.getAttribute("data-cat") === cat;
        var screens = (c.getAttribute("data-screens") || "").split(" ");
        var oks = !scr || screens.indexOf(scr) >= 0 || !c.getAttribute("data-screens");
        c.hidden = !(okc && oks);
        if (!c.hidden) shown++;
      });
      if (empty) empty.hidden = shown > 0;
      fitAll(gal);
    }
    $$(".bp-fchip", gal).forEach(function (b) {
      b.addEventListener("click", function () {
        cat = b.getAttribute("data-f");
        $$(".bp-fchip", gal).forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        apply();
      });
    });
    var sel = gal.querySelector('select[data-act="screen"]');
    if (sel) sel.addEventListener("change", function () { scr = sel.value; apply(); });
    gal.addEventListener("click", function (e) {
      var rp = e.target.closest('[data-act="replay"]');
      if (rp) {
        var card = rp.closest(".bp-comp");
        $$(".bp-tile", card).forEach(function (t) {
          var host = t.classList.contains("bp-stage") ? t.firstElementChild : t;
          host.innerHTML = host.innerHTML;
        });
        fitAll(card);
      }
    });
  }

  /* ---------- zoom any state or screenshot ---------- */
  var modal = doc.querySelector(".bp-modal"), mbody = modal && modal.querySelector(".bp-modal-b"), mtitle = modal && modal.querySelector(".bp-modal-t");
  var lastFocus = null;
  function openModal(title, node) {
    if (!modal) return;
    lastFocus = doc.activeElement;
    mtitle.textContent = title;
    mbody.innerHTML = "";
    mbody.appendChild(node);
    modal.hidden = false;
    fitAll(mbody);
    var c = modal.querySelector('[data-act="close"]'); if (c) c.focus();
  }
  function closeModal() {
    if (!modal || modal.hidden) return;
    modal.hidden = true; mbody.innerHTML = "";
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  doc.addEventListener("click", function (e) {
    var z = e.target.closest('[data-act="zoom"]');
    if (z) {
      var fig = z.closest(".bp-state"), card = z.closest(".bp-comp");
      var tile = fig.querySelector(".bp-tile").cloneNode(true);
      tile.style.height = "";
      var name = (card.querySelector("h3") || {}).textContent || "", st = (fig.querySelector("figcaption b") || {}).textContent || "";
      openModal(name + ": " + st, tile);
      return;
    }
    var s = e.target.closest('[data-act="shot"]');
    if (s) {
      var img = s.querySelector("img").cloneNode(true);
      openModal(img.getAttribute("alt") || "Screen", img);
      return;
    }
    if (e.target.closest('[data-act="close"]') || e.target === modal) closeModal();
  });
  doc.addEventListener("keydown", function (e) { if (e.key === "Escape") closeModal(); });
  window.addEventListener("resize", function () { if (modal && !modal.hidden) fitAll(mbody); });

  root.setAttribute("data-bp-ready", "1");
})();
