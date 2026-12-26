/* doc-site: menu, search, glossary terms, filters, contents highlight and diagrams. Works from file://. */
(function () {
  "use strict";
  var body = document.body, root = body.dataset.root || "", page = body.dataset.page || "";

  function el(tag, attrs, text) {
    var e = document.createElement(tag);
    for (var k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function store(key, val) {
    try { if (val === undefined) return localStorage.getItem(key); localStorage.setItem(key, val); } catch (e) { return null; }
  }

  /* Menu */
  function contains(n) {
    if (n.u === page) return true;
    return (n.c || []).some(contains);
  }
  function renderNav(nodes, depth) {
    var ul = el("ul");
    nodes.forEach(function (n) {
      var li = el("li");
      if (n.c && n.c.length) {
        var d = el("details");
        if (depth === 0) d.className = "group";
        var key = "doc-site-open:" + n.t + ":" + depth;
        var saved = store(key);
        d.open = contains(n) || saved === "1" || (saved === null && depth === 0 && n.c.length <= 12);
        d.addEventListener("toggle", function () { store(key, d.open ? "1" : "0"); });
        var s = el("summary");
        if (n.u) {
          var a = el("a", { href: root + n.u }, n.t);
          if (n.u === page) a.className = "current";
          a.addEventListener("click", function (e) { e.stopPropagation(); });
          s.appendChild(a);
        } else s.appendChild(el("span", {}, n.t));
        d.appendChild(s);
        d.appendChild(renderNav(n.c, depth + 1));
        li.appendChild(d);
      } else {
        var a2 = el("a", { href: root + n.u }, n.t);
        if (n.u === page) a2.className = "current";
        li.appendChild(a2);
      }
      ul.appendChild(li);
    });
    return ul;
  }
  var nav = document.getElementById("nav");
  if (nav && window.DOCSITE_NAV) {
    nav.appendChild(renderNav(window.DOCSITE_NAV, 0));
    var cur = nav.querySelector("a.current");
    var sb = document.getElementById("sidebar");
    if (cur && sb) sb.scrollTop = Math.max(0, cur.getBoundingClientRect().top - sb.getBoundingClientRect().top - sb.clientHeight / 2);
  }
  var sidebar = document.getElementById("sidebar"), menu = document.querySelector(".menu");
  if (menu) menu.addEventListener("click", function () {
    var open = sidebar.classList.toggle("open");
    menu.setAttribute("aria-expanded", open ? "true" : "false");
  });

  /* Search: the index loads the first time the box is used. */
  var q = document.getElementById("q"), results = document.getElementById("results"), index = null, sel = -1;
  function loadIndex(cb) {
    if (index) return cb();
    var s = el("script", { src: root + "assets/search.js" });
    s.onload = function () { index = window.DOCSITE_SEARCH || []; cb(); };
    document.head.appendChild(s);
  }
  function snippet(text, term) {
    var i = text.toLowerCase().indexOf(term);
    var start = Math.max(0, i - 60), part = text.slice(start, start + 180);
    return (start > 0 ? "…" : "") + part + (start + 180 < text.length ? "…" : "");
  }
  function mark(node, text, terms) {
    var re = new RegExp("(" + terms.map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")", "ig");
    text.split(re).forEach(function (part, k) { node.appendChild(k % 2 ? el("mark", {}, part) : document.createTextNode(part)); });
  }
  function runSearch() {
    var v = q.value.trim().toLowerCase();
    results.innerHTML = "";
    sel = -1;
    if (v.length < 2) { results.hidden = true; return; }
    var terms = v.split(/\s+/).filter(Boolean), hits = [];
    index.forEach(function (e) {
      var t = e[0].toLowerCase(), s = (e[1] || "").toLowerCase(), x = (e[3] || "").toLowerCase(), score = 0;
      for (var k = 0; k < terms.length; k++) {
        var w = terms[k], inT = t.indexOf(w) >= 0, inS = s.indexOf(w) >= 0, n = x.split(w).length - 1;
        if (!inT && !inS && !n) return;
        score += (inT ? 8 : 0) + (inS ? 4 : 0) + Math.min(n, 6);
      }
      if (t === v || s === v) score += 20;
      hits.push([score, e]);
    });
    hits.sort(function (a, b) { return b[0] - a[0]; });
    if (!hits.length) { results.appendChild(el("p", {}, "Nothing found for “" + q.value + "”.")); }
    hits.slice(0, 30).forEach(function (h) {
      var e = h[1], a = el("a", { href: root + e[2] });
      var b = el("b"); mark(b, e[0] + (e[1] ? " › " + e[1] : ""), terms); a.appendChild(b);
      var sm = el("small"); mark(sm, snippet(e[3] || "", terms[0]), terms); a.appendChild(sm);
      results.appendChild(a);
    });
    results.hidden = false;
  }
  if (q) {
    q.addEventListener("focus", function () { loadIndex(function () {}); });
    q.addEventListener("input", function () { loadIndex(runSearch); });
    q.addEventListener("keydown", function (e) {
      var links = results.querySelectorAll("a");
      if (e.key === "Escape") { q.value = ""; results.hidden = true; q.blur(); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!links.length) return;
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
        links.forEach(function (l, k) { l.classList.toggle("sel", k === sel); });
        links[sel].scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" && links.length) { location.href = links[Math.max(sel, 0)].href; }
    });
    document.addEventListener("keydown", function (e) {
      var t = e.target.tagName;
      if (e.key === "/" && t !== "INPUT" && t !== "TEXTAREA") { e.preventDefault(); q.focus(); }
    });
    document.addEventListener("click", function (e) { if (!results.contains(e.target) && e.target !== q) results.hidden = true; });
  }

  /* Glossary terms: the first use of each term on a page shows its definition. */
  var terms = window.DOCSITE_TERMS || [], article = document.querySelector("article.doc");
  if (terms.length && article && !/glossary|terminology/i.test(page)) {
    var byLower = {};
    terms.forEach(function (t) { byLower[t[0].toLowerCase()] = t; });
    var sorted = terms.map(function (t) { return t[0]; }).sort(function (a, b) { return b.length - a.length; });
    var re = new RegExp("(^|[^\\w-])(" + sorted.map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")(?![\\w-])", "i");
    var seen = {}, marked = 0, nodes = [];
    var walker = document.createTreeWalker(article, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        for (var p = n.parentNode; p && p !== article; p = p.parentNode)
          if (/^(A|CODE|PRE|H1|H2|H3|H4|ABBR|TH|SCRIPT)$/.test(p.tagName) || (p.classList && p.classList.contains("idref"))) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      var text = node.nodeValue, offset = 0, last = 0, m, frag = null;
      while (marked < 150 && (m = re.exec(text.slice(offset)))) {
        var word = m[2], start = offset + m.index + m[1].length, t = byLower[word.toLowerCase()];
        /* An acronym must match its case. A single lowercase word, such as "event", is too common to mark;
           it is marked only where it is written with a capital, as a name. */
        var acronym = t && t[0] === t[0].toUpperCase();
        var exact = t && (acronym ? word === t[0] : (/\s/.test(t[0]) || /^[A-Z]/.test(word)));
        if (t && exact && !seen[t[0]]) {
          frag = frag || document.createDocumentFragment();
          frag.appendChild(document.createTextNode(text.slice(last, start)));
          frag.appendChild(el("abbr", { "class": "term", title: t[1] }, word));
          last = start + word.length;
          seen[t[0]] = 1; marked++;
        }
        offset = start + word.length;
      }
      if (frag) {
        frag.appendChild(document.createTextNode(text.slice(last)));
        node.parentNode.replaceChild(frag, node);
      }
    });
  }

  /* Filters: chips for each data attribute named in data-filters, plus a text box. */
  document.querySelectorAll("[data-filters]").forEach(function (box) {
    var keys = box.dataset.filters.split(","), rows = [].slice.call(box.querySelectorAll("[data-row]"));
    var state = {}, bar = box.querySelector(".filters"), input = el("input", { type: "search", placeholder: "Filter rows", "aria-label": "Filter rows" });
    function apply() {
      var v = input.value.toLowerCase(), shown = 0;
      rows.forEach(function (r) {
        var ok = keys.every(function (k) { return !state[k] || r.dataset[k] === state[k]; }) && (!v || r.textContent.toLowerCase().indexOf(v) >= 0);
        r.hidden = !ok; if (ok) shown++;
      });
      count.textContent = shown + " of " + rows.length;
    }
    keys.forEach(function (k) {
      var counts = {};
      rows.forEach(function (r) { var x = r.dataset[k]; if (x) counts[x] = (counts[x] || 0) + 1; });
      var vals = Object.keys(counts);
      if (vals.length < 2) return;
      var order = ["high", "medium", "low"];
      vals.sort(function (a, b) { var i = order.indexOf(a), j = order.indexOf(b); return i >= 0 && j >= 0 ? i - j : counts[b] - counts[a]; });
      var grp = el("div", { "class": "grp" }); grp.appendChild(el("span", {}, k));
      [""].concat(vals).forEach(function (val) {
        var b = el("button", { type: "button", "class": "fbtn" + (val ? "" : " on") }, val ? val + " " + counts[val] : "all");
        b.addEventListener("click", function () {
          state[k] = val;
          grp.querySelectorAll(".fbtn").forEach(function (x) { x.classList.toggle("on", x === b); });
          apply();
        });
        grp.appendChild(b);
      });
      bar.appendChild(grp);
    });
    var count = el("span", { "class": "muted" });
    input.addEventListener("input", apply);
    bar.appendChild(input); bar.appendChild(count);
    apply();
  });

  /* On this page: highlight the section in view. */
  var tocLinks = [].slice.call(document.querySelectorAll(".toc a"));
  if (tocLinks.length && "IntersectionObserver" in window) {
    var byId = {};
    tocLinks.forEach(function (a) { byId[decodeURIComponent(a.hash.slice(1))] = a; });
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && byId[en.target.id]) {
          tocLinks.forEach(function (a) { a.classList.remove("on"); });
          byId[en.target.id].classList.add("on");
        }
      });
    }, { rootMargin: "0px 0px -70% 0px" });
    Object.keys(byId).forEach(function (id) { var h = document.getElementById(id); if (h) obs.observe(h); });
  }

  /* Mermaid diagrams render when the library can be fetched; offline they stay as source. */
  if (body.dataset.mermaid && document.querySelector("pre.mermaid")) {
    var s = el("script", { src: "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js" });
    s.onload = function () {
      var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      window.mermaid.initialize({ startOnLoad: false, theme: dark ? "dark" : "default", securityLevel: "strict" });
      window.mermaid.run({ querySelector: "pre.mermaid" });
    };
    document.head.appendChild(s);
  }
})();
