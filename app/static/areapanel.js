(function () {
  if (!document.getElementById('map')) return;
  var drawer = null, scrim = null, opener = null, current = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function safeUrl(u) { return typeof u === 'string' && u.indexOf('https://') === 0; }

  function build() {
    if (drawer) return;
    scrim = el('div', 'scrim');
    scrim.addEventListener('click', close);
    drawer = el('aside', 'drawer');
    drawer.setAttribute('role', 'dialog');
    drawer.setAttribute('aria-modal', 'true');
    drawer.setAttribute('aria-labelledby', 'dr-title');
    drawer.tabIndex = -1;
    document.body.appendChild(scrim);
    document.body.appendChild(drawer);
    drawer.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab') return;
      var f = drawer.querySelectorAll('a[href], button');
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
  }

  function head(name) {
    var h = el('div', 'dr-head');
    var t = el('h2', '', name);
    t.id = 'dr-title';
    var x = el('button', 'dr-close', 'Close');
    x.type = 'button';
    x.addEventListener('click', close);
    h.appendChild(t); h.appendChild(x);
    return h;
  }

  function boardLink(name, text) {
    var a = el('a', 'dr-all', text);
    a.href = '/board?province=' + encodeURIComponent(name) + '#needs';
    return a;
  }

  function loading(name) {
    drawer.textContent = '';
    drawer.appendChild(head(name));
    var b = el('div', 'dr-body');
    b.appendChild(el('p', 'dr-note', 'Loading...'));
    drawer.appendChild(b);
  }

  function failed(name) {
    drawer.textContent = '';
    drawer.appendChild(head(name));
    var b = el('div', 'dr-body');
    b.appendChild(el('p', 'dr-lead', 'Could not load this area.'));
    b.appendChild(boardLink(name, 'Open the board for ' + name));
    drawer.appendChild(b);
    drawer.querySelector('.dr-close').focus();
  }

  function render(name, d) {
    drawer.textContent = '';
    drawer.appendChild(head(name));
    var body = el('div', 'dr-body');

    body.appendChild(el('p', 'dr-eyebrow', 'About this area'));
    if (d.profile) {
      body.appendChild(el('p', 'dr-lead', d.profile.headline));
      var ul = el('ul', 'dr-facts');
      d.profile.points.forEach(function (p) {
        var li = el('li');
        li.appendChild(el('p', '', p.text));
        var s = el('p', 'dr-src');
        if (safeUrl(p.url)) {
          var a = el('a', '', p.source + ', ' + p.year);
          a.href = p.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
          s.appendChild(a);
        } else {
          s.textContent = p.source + ', ' + p.year;
        }
        li.appendChild(s);
        ul.appendChild(li);
      });
      body.appendChild(ul);
      body.appendChild(el('p', 'dr-note', 'This context comes from public sources. It is not written by the people who posted needs.'));
    } else {
      body.appendChild(el('p', 'dr-lead', 'There is no area profile for ' + name + ' yet.'));
      body.appendChild(el('p', 'dr-note', 'We only show context that we can source.'));
    }

    body.appendChild(el('hr', 'dr-rule'));
    body.appendChild(el('h3', '', 'Needs on AidBridge'));
    if (d.count === 0) {
      body.appendChild(el('p', 'dr-sub', 'No open needs here right now.'));
    } else {
      var sum = d.summary.map(function (x) { return x.label + ' (' + x.count + ')'; }).join(', ');
      body.appendChild(el('p', 'dr-sub', d.count + (d.count === 1 ? ' open need in ' : ' open needs in ') + name + ': ' + sum));
    }

    d.needs.forEach(function (n) {
      var card = el('article', 'dr-card');
      var h4 = el('h4');
      var link = el('a', '', n.label);
      link.href = '/board/' + n.id;
      h4.appendChild(link);
      card.appendChild(h4);
      card.appendChild(el('p', 'dr-sub', n.place + ' | ' + n.goal + (n.month ? ' | posted ' + n.month : '')));
      var bar = el('div', 'ledger');
      var a1 = el('span', 'conf'); a1.style.width = n.conf_pct + '%';
      var a2 = el('span', 'more'); a2.style.width = n.more_pct + '%';
      bar.appendChild(a1); bar.appendChild(a2);
      card.appendChild(bar);
      card.appendChild(el('p', 'dr-sub', n.funding));
      var noun = n.kind === 'item' ? (n.donors === 1 ? 'offer' : 'offers') : (n.donors === 1 ? 'donor' : 'donors');
      card.appendChild(el('span', 'dr-pledges', n.donors + ' ' + noun));
      card.appendChild(document.createTextNode(' '));
      var go = el('a', 'btn', 'View details');
      go.href = '/board/' + n.id;
      card.appendChild(go);
      body.appendChild(card);
    });

    if (d.count > d.needs.length) {
      body.appendChild(el('p', 'dr-note', 'Showing the newest ' + d.needs.length + ' of ' + d.count + '.'));
    }
    body.appendChild(boardLink(name, 'Open the board filtered to ' + name));
    drawer.appendChild(body);
    drawer.querySelector('.dr-close').focus();
  }

  function open(name, trigger) {
    build();
    opener = trigger || null;
    current = name;
    loading(name);
    document.documentElement.style.overflow = 'hidden';
    void drawer.offsetWidth;
    scrim.classList.add('open');
    drawer.classList.add('open');
    drawer.querySelector('.dr-close').focus();
    fetch('/board/area/' + encodeURIComponent(name), { headers: { Accept: 'application/json' } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { if (current === name) render(name, d); })
      .catch(function () { if (current === name) failed(name); });
  }

  function close() {
    if (!drawer) return;
    current = null;
    drawer.classList.remove('open');
    scrim.classList.remove('open');
    document.documentElement.style.overflow = '';
    if (opener && opener.focus) { try { opener.focus(); } catch (e) {} }
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && drawer && drawer.classList.contains('open')) close();
  });

  // "See all N needs" in the map bubble opens the panel; the link still works without scripts
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest('.bubble a.btn') : null;
    if (!a) return;
    var m = /[?&]province=([^&#]+)/.exec(a.getAttribute('href') || '');
    if (!m) return;
    e.preventDefault();
    open(decodeURIComponent(m[1]), a);
  }, true);

  // clicking a province (or a dot) opens the panel for it
  var mapBox = document.getElementById('map');
  function nameOf(t) {
    var n = t.closest ? t.closest('.prov, .dot') : null;
    return n ? n.getAttribute('data-name') : null;
  }
  mapBox.addEventListener('click', function (e) {
    if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var name = nameOf(e.target);
    if (!name) return;
    e.stopPropagation();
    open(name, e.target.closest('.dot') || null);
  }, true);
  mapBox.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    var dot = e.target.closest ? e.target.closest('.dot') : null;
    if (!dot) return;
    e.preventDefault();
    open(dot.getAttribute('data-name'), dot);
  });
})();