(function () {
  "use strict";
  var root = document.documentElement;
  if (!root.classList.contains("intro-on")) return;

  var m = /[?&]slow=([0-9.]+)/.exec(location.search);
  var slow = Math.max(1, Math.min(10, m ? parseFloat(m[1]) || 1 : 1));
  // All times in milliseconds. Open /home?intro=1&slow=4 to watch it four times slower.
  var T = { holdMs: 900, zoomMs: 2600, fadeLead: 450, fadeMs: 800, dotLead: 150, dotMs: 480 };
  Object.keys(T).forEach(function (k) { T[k] *= slow; });
  var ZOOM_END = T.holdMs + T.zoomMs;
  var FADE_AT = ZOOM_END - T.fadeLead;
  var DOTS_AT = FADE_AT + T.dotLead;

  var NS = "http://www.w3.org/2000/svg";
  var SEA = "#D5E9E5", LAND = "#F5F8F5", INK = "#344B4A", ACCENT = "#167C80", PAGE = "#F5F8F5";
  var POP = [{ opacity: 0, transform: "scale(0.2)" },
             { opacity: 1, transform: "scale(1.2)", offset: 0.65 },
             { opacity: 1, transform: "scale(1)" }];

  var box = document.getElementById("map");
  var overlay = null, wsvg = null, dots = [], dotAnims = [], ended = false, skipping = false, raf = 0;

  function el(tag, cls) { var e = document.createElement(tag); if (cls) e.className = cls; return e; }
  function sv(tag, attrs) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  function inert(on) {
    [].slice.call(document.querySelectorAll("header.top, .wrap, footer.foot")).forEach(function (n) {
      if (on) n.setAttribute("inert", ""); else n.removeAttribute("inert");
    });
  }
  function onKey(e) { if (e.key === "Escape") skip(); }

  function cleanup() {
    if (ended) return;
    ended = true;
    if (raf) cancelAnimationFrame(raf);
    window.removeEventListener("resize", skip);
    document.removeEventListener("keydown", onKey);
    if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
    root.classList.remove("intro-on", "intro-live");
    inert(false);
  }

  function skip() {
    if (ended || skipping) return;
    skipping = true;
    if (raf) cancelAnimationFrame(raf);
    dotAnims.forEach(function (a) { a.cancel(); });
    dots.forEach(function (c, i) {
      c.animate(POP, { delay: i * 20, duration: 260, easing: "ease-out", fill: "backwards" });
    });
    if (!overlay) { cleanup(); return; }
    var f = overlay.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 260, easing: "ease-out", fill: "forwards" });
    f.onfinish = cleanup;
  }

  function ease(p) { return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; }

  function start(svg) {
    if (ended) return;
    var W = window.AB_WORLD;
    var ctm = svg.getScreenCTM();
    var vb = svg.viewBox && svg.viewBox.baseVal;
    if (!W || !ctm || !vb || !vb.width || !vb.height) { cleanup(); return; }

    try { sessionStorage.setItem("aidbridge-intro", "1"); } catch (e) {}
    root.style.scrollBehavior = "auto";
    window.scrollTo(0, 0);
    root.style.scrollBehavior = "";

    // where the live Turkey map is drawn on screen
    ctm = svg.getScreenCTM();
    var mw = vb.width * ctm.a, mh = vb.height * ctm.d;
    var mcx = ctm.e + mw / 2, mcy = ctm.f + mh / 2;
    var vw = root.clientWidth, vh = root.clientHeight;

    // camera: centre (cx, cy) in world units and scale sc (px per world unit)
    var tx = W.turkey[0], ty = W.turkey[1], tw = W.turkey[2], th = W.turkey[3];
    var tcx = tx + tw / 2, tcy = ty + th / 2;
    var sc1 = mw / tw;                         // final scale: Turkey fills the live map's box
    var cx1 = tcx - (mcx - vw / 2) / sc1;      // final centre: Turkey sits where the live map is
    var cy1 = tcy - (mcy - vh / 2) / sc1;
    var V = W.view;
    var sc0 = Math.min(vw / V[2], vh / V[3]);  // start: the whole world fits the window
    var cx0 = V[0] + V[2] / 2, cy0 = V[1] + V[3] / 2;
    if (sc1 <= sc0) { cleanup(); return; }

    overlay = el("div");
    overlay.id = "intro";
    overlay.setAttribute("aria-hidden", "true");
    overlay.style.backgroundColor = SEA;

    wsvg = sv("svg", { width: "100%", height: "100%", preserveAspectRatio: "xMidYMid meet" });
    wsvg.style.cssText = "position:absolute;inset:0;display:block";
    var land = sv("path", { d: W.d, fill: LAND, stroke: INK, "stroke-width": "0.8",
                            "stroke-opacity": "0.6", "stroke-linejoin": "round" });
    land.setAttribute("vector-effect", "non-scaling-stroke");
    var ring = sv("circle", { cx: tcx, cy: tcy, r: "3.2", fill: "rgba(22,124,128,.16)", stroke: ACCENT, "stroke-width": "2" });
    ring.setAttribute("vector-effect", "non-scaling-stroke");
    wsvg.appendChild(land);
    wsvg.appendChild(ring);
    overlay.appendChild(wsvg);

    var skipBtn = el("button", "intro-skip");
    skipBtn.type = "button";
    skipBtn.textContent = "Skip intro";
    skipBtn.addEventListener("click", function (e) { e.stopPropagation(); skip(); });
    overlay.appendChild(skipBtn);

    function frame(p) {                         // p: 0..1 progress of the zoom
      var e = ease(p), pan = 1 - Math.pow(1 - e, 2);   // pan leads, so Turkey stays near the middle
      var sc = sc0 * Math.pow(sc1 / sc0, e);
      var cx = cx0 + (cx1 - cx0) * pan, cy = cy0 + (cy1 - cy0) * pan;
      var w = vw / sc, h = vh / sc;
      wsvg.setAttribute("viewBox", (cx - w / 2) + " " + (cy - h / 2) + " " + w + " " + h);
    }
    frame(0);

    // the live need dots stay hidden until their pop animation starts (backwards fill)
    dots = [].slice.call(svg.querySelectorAll("circle.dot"));
    var step = Math.min(80, 900 / Math.max(1, dots.length)) * slow;
    dotAnims = dots.map(function (c, i) {
      return c.animate(POP, { delay: DOTS_AT + i * step, duration: T.dotMs, easing: "ease-out", fill: "backwards" });
    });

    document.body.appendChild(overlay);
    root.classList.add("intro-live");
    inert(true);
    window.addEventListener("resize", skip);
    document.addEventListener("keydown", onKey);
    overlay.addEventListener("click", skip);

    var t0 = performance.now();
    function tick(now) {
      if (ended || skipping) return;
      var p = Math.max(0, Math.min(1, (now - t0 - T.holdMs) / T.zoomMs));
      frame(p);
      if (p < 1) raf = requestAnimationFrame(tick);
    }
    raf = requestAnimationFrame(tick);

    ring.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 400, fill: "both" });
    ring.animate([{ opacity: 1 }, { opacity: 0 }], { delay: T.holdMs, duration: T.zoomMs * 0.35, fill: "forwards" });
    overlay.animate([{ backgroundColor: SEA }, { backgroundColor: PAGE }],
                    { delay: T.holdMs + T.zoomMs * 0.45, duration: T.zoomMs * 0.5, easing: "ease-in-out", fill: "both" });
    skipBtn.animate([{ opacity: 1 }, { opacity: 0 }], { delay: T.holdMs + T.zoomMs * 0.4, duration: T.zoomMs * 0.3, fill: "both" });
    var fade = overlay.animate([{ opacity: 1 }, { opacity: 0 }],
                               { delay: FADE_AT, duration: T.fadeMs, easing: "ease-in", fill: "both" });
    fade.onfinish = cleanup;

    try { skipBtn.focus({ preventScroll: true }); } catch (e) {}
  }

  if (!box) { cleanup(); return; }
  var first = box.querySelector("svg");
  if (first) {
    start(first);
  } else {
    var giveUp = null;
    var obs = new MutationObserver(function () {
      var s = box.querySelector("svg");
      if (s) { obs.disconnect(); clearTimeout(giveUp); start(s); }
    });
    obs.observe(box, { childList: true, subtree: true });
    giveUp = setTimeout(function () { obs.disconnect(); cleanup(); }, 4000);
  }
})();
