(function () {
  var box = document.getElementById('map');
  if (!box) return;
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var active = null;

  // coming from "See all": scroll to the list once the map has been drawn
  if (location.hash === '#needs') {
    var done = false, obs = null;
    var toList = function () {
      var n = document.getElementById('needs');
      if (n) n.scrollIntoView();
    };
    var go = function () {
      if (done || !box.querySelector('svg')) return;
      done = true;
      if (obs) obs.disconnect();
      requestAnimationFrame(toList);
      setTimeout(toList, 500);
    };
    obs = new MutationObserver(go);
    obs.observe(box, { childList: true, subtree: true });
    go();
  }

  function lift(p) {
    if (p === active) return;
    drop();
    active = p;
    var par = p.parentNode, last = p, sib = par.firstChild;
    while (sib) { if (sib.classList && sib.classList.contains('prov')) last = sib; sib = sib.nextSibling; }
    if (last !== p) par.insertBefore(p, last.nextSibling);
    p.classList.add('zoom');
    if (!calm) {
      var bb = p.getBBox(), size = Math.max(bb.width, bb.height) || 1;
      var s = Math.min(1.6, Math.max(1.1, 100 / size));
      p.style.transform = 'scale(' + s.toFixed(3) + ')';
    }
  }
  function drop() {
    if (!active) return;
    active.classList.remove('zoom');
    active.style.transform = '';
    active = null;
  }

  box.addEventListener('mousemove', function (e) {
    var t = e.target;
    if (t.classList && t.classList.contains('prov')) lift(t);
    else if (!(t.closest && t.closest('.dot'))) drop();
  });
  box.addEventListener('mouseleave', drop);
})();