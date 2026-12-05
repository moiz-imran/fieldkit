"""Markdown to HTML for archdocs. Trimmed from the docsite skill's renderer: CommonMark plus GitHub tables,
task lists, callouts, definition lists, reference links and fenced code. Raw HTML is reduced to a safe set."""
import collections, csv, html, posixpath, re

SAFE_SCHEMES = {"http", "https", "mailto", "ftp", "tel"}


def slugify(text):
    s = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"[\s_-]+", "-", s)[:80].strip("-")

def humanize(name):
    name = re.sub(r"\.[a-z]+$", "", name)
    return re.sub(r"[-_]+", " ", name).strip().capitalize() or name

def esc(s, quote=True):
    return html.escape(str(s), quote=quote)

def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]

def parse_scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(x) for x in next(csv.reader([inner], skipinitialspace=True)) if x.strip()]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v

def parse_yaml(text):
    d, key = {}, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_][A-Za-z0-9_ .-]*):(?:\s+(.*))?$", line)
        if m and not line[0].isspace():
            key = m.group(1).strip().lower()
            d[key] = parse_scalar(m.group(2)) if m.group(2) else ""
        elif key and re.match(r"^\s+-\s+", line):
            if not isinstance(d[key], list):
                d[key] = [d[key]] if d[key] else []
            d[key].append(parse_scalar(line.strip()[1:]))
    return d

def split_front_matter(text):
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
    if m:
        return parse_yaml(m.group(1)), text[m.end():], m.group(0).count("\n")
    return {}, text, 0

FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^\s`]*)")
HEAD_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
HR_RE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+|$)")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
LINK_RE = re.compile(r"(!?)\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
REFDEF_RE = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*<?(\S+?)>?(?:\s+[\"'(].*[\"')])?\s*$")
CUSTOM_ID_RE = re.compile(r"\s*\{#([\w:.-]+)\}\s*$")


def plain(md):
    s = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", md or "")
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\[[^\]]*\]", r"\1", s)
    s = CUSTOM_ID_RE.sub("", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[*_`~]|\\(?=\S)", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, cur, code, k = [], "", False, 0
    while k < len(s):
        c = s[k]
        if c == "\\" and k + 1 < len(s) and s[k + 1] == "|":
            cur, k = cur + "\\|", k + 2
            continue
        if c == "`":
            code = not code
        if c == "|" and not code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += c
        k += 1
    cells.append(cur.strip())
    return cells

class Doc:
    def __init__(self, rel, text, prov=None):
        self.rel = rel
        self.fm, self.body, self.offset = split_front_matter(text)
        self.prov = prov or {}
        self.out = rel[:-3] + ".html"
        self.lines = self.body.split("\n")
        cf, fence = [], None
        for ln in self.lines:
            m = FENCE_RE.match(ln)
            if fence:
                if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence) and not m.group(3):
                    fence = None
                cf.append("")
                continue
            if m:
                fence = m.group(2)
                cf.append("")
                continue
            cf.append(re.sub(r"`[^`\n]*`", " ", ln))
        self.cf_lines = cf
        self.code_free = "\n".join(cf)
        self.headings = []
        for i, ln in enumerate(cf):
            m = HEAD_RE.match(ln)
            if m:
                self.headings.append((len(m.group(1)), m.group(2).strip(), i))
                continue
            sm = re.match(r"^\s{0,3}(=+|-+)\s*$", ln)
            prev = cf[i - 1] if i else ""
            if sm and prev.strip() and not (HEAD_RE.match(prev) or LIST_RE.match(prev) or "|" in prev
                                            or re.match(r"^\s{0,3}>", prev) or HR_RE.match(prev)) \
                    and (i < 2 or not cf[i - 2].strip()):
                self.headings.append((1 if sm.group(1)[0] == "=" else 2, prev.strip(), i - 1))
        h1 = next((t for lv, t, _ in self.headings if lv == 1), None)
        fm_title = self.fm.get("title")
        self.title = plain(h1) if h1 else (str(fm_title) if fm_title else humanize(posixpath.basename(rel)))
        self.words = len(re.findall(r"[A-Za-z]{2,}", plain(self.code_free)))
        self.links = [(m.group(2), i, bool(m.group(1))) for i, ln in enumerate(cf) for m in LINK_RE.finditer(ln)]
        self.links += [(m.group(2), i, False) for i, ln in enumerate(cf) for m in [REFDEF_RE.match(ln)] if m]
        self.rows = []
        for i, ln in enumerate(cf):
            if ln.strip().startswith("|") and not TABLE_SEP_RE.match(ln):
                header = i + 1 < len(cf) and bool(TABLE_SEP_RE.match(cf[i + 1])) and "|" in cf[i + 1]
                self.rows.append((split_row(ln), i, header))

    @property
    def is_index(self):
        return bool(re.search(r"(^|/)(readme|index)\.md$", self.rel, re.I))

    def line_no(self, i):
        return self.offset + i + 1

def rel_href(from_out, to_out):
    return posixpath.relpath(to_out, posixpath.dirname(from_out) or ".")


TAG_ALLOW = ["br", "kbd", "sub", "sup", "b", "i", "em", "strong", "u", "mark", "del", "s", "details", "summary",
             "small", "abbr"]
HTML_TAGS = ["p", "div", "span", "center", "font", "section", "picture", "source", "img", "a", "table", "thead",
             "tbody", "tr", "td", "th", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "blockquote",
             "pre", "code", "figure", "figcaption", "video", "audio", "iframe", "script", "style", "object", "embed",
             "form", "input", "button", "dl", "dt", "dd", "nav", "header", "footer", "article", "main", "aside",
             "label", "select", "option", "textarea", "svg", "path", "g", "meta", "link", "colgroup", "col", "caption",
             "tt", "big", "strike", "ins", "wbr", "nobr", "tfoot", "noscript"]
ALLOW_RE = re.compile(r"(?i)</?(?:%s)\s*/?>" % "|".join(TAG_ALLOW))
STRIP_RE = re.compile(r"(?i)</?(?:%s)\b[^>]*>" % "|".join(HTML_TAGS))


class Ctx:
    def __init__(self, site, doc):
        self.site, self.doc = site, doc
        self.headings, self.slugs, self.refdefs = [], collections.Counter(), {}
        self.in_heading = False
        self.mermaid = False

    def slug(self, text):
        base = slugify(text) or "section"
        self.slugs[base] += 1
        return base if self.slugs[base] == 1 else f"{base}-{self.slugs[base] - 1}"

    def href(self, target):
        kind, val, extra = self.site.resolve(self.doc, target)
        if kind == "ext":
            return val, ""
        if kind == "anchor":
            return "#" + val, ""
        if kind == "page":
            h = "" if val is self.doc else rel_href(self.doc.out, val.out)
            return (h + ("#" + extra if extra else "")) or "#", ""
        if kind == "file":
            return rel_href(self.doc.out, val), ""
        if kind == "src":
            return (val, "srcref") if val else (None, "srcref")
        return None, "broken"


def attr(tag, name):
    m = re.search(r"""\b%s\s*=\s*["']([^"']*)["']""" % name, tag, re.I)
    return m.group(1) if m else ""


def inline(text, ctx, links=True):
    ph = []
    text = text.replace("\x00", "")

    def keep(s):
        ph.append(s)
        return f"\x00{len(ph) - 1}\x00"

    def link_html(label_md, target, title=""):
        href, cls = ctx.href(target)
        # The label may hold this call's placeholders (code spans); park them so the nested call keeps them.
        inner = inline(re.sub(r"\x00(\d+)\x00", "\x01\\1\x01", label_md), ctx, links=False)
        inner = re.sub(r"\x01(\d+)\x01", "\x00\\1\x00", inner)
        t = f' title="{esc(title)}"' if title else ""
        if href is None:
            tip = "Broken link: " + target if cls == "broken" else "In the source repository: " + target
            return keep(f'<span class="{cls}" title="{esc(tip)}">{inner}</span>')
        c = f' class="{cls}"' if cls else ""
        return keep(f'<a href="{esc(href)}"{c}{t}>{inner}</a>')

    def image(m):
        href, cls = ctx.href(m.group(2))
        if href is None:
            return keep(f'<span class="broken" title="Missing image: {esc(m.group(2))}">[image: {esc(m.group(1))}]</span>')
        return keep(f'<img src="{esc(href)}" alt="{esc(m.group(1))}" loading="lazy">')

    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|<>~])", lambda m: keep(esc(m.group(1))), text)
    text = re.sub(r"(`+)(.+?)\1", lambda m: keep("<code>" + esc(m.group(2).strip(), False) + "</code>"), text)
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", "", text)
    text = re.sub(r"(?is)<!--.*?-->", "", text)
    text = re.sub(r"(?i)<img\b[^>]*>", lambda m: f"![{attr(m.group(0), 'alt')}]({attr(m.group(0), 'src')})"
                  if attr(m.group(0), "src") else "", text)
    if links:
        text = re.sub(r"(?is)<a\b[^>]*?\bhref=[\"']([^\"']+)[\"'][^>]*>(.*?)</a\s*>",
                      lambda m: link_html(m.group(2), m.group(1)), text)
    text = ALLOW_RE.sub(lambda m: keep(re.sub(r"\s+", "", m.group(0).lower())), text)
    text = STRIP_RE.sub("", text)
    text = re.sub(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+[\"']([^\"']*)[\"'])?\s*\)", image, text)
    if links:
        text = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*<?([^)\s>]*)>?(?:\s+[\"']([^\"']*)[\"'])?\s*\)",
                      lambda m: link_html(m.group(1), m.group(2), m.group(3) or "") if m.group(2) else m.group(0), text)

        def ref(m):
            key = ((m.group(2) if m.re.groups > 1 else "") or m.group(1)).lower()
            return link_html(m.group(1), ctx.refdefs[key]) if key in ctx.refdefs else m.group(0)

        text = re.sub(r"\[([^\]]+)\]\[([^\]]*)\]", ref, text)
        text = re.sub(r"\[([^\]]+)\](?![\[(])", lambda m: ref(m) if m.group(1).lower() in ctx.refdefs else m.group(0),
                      text)
        text = re.sub(r"<(https?://[^>\s]+)>", lambda m: link_html(m.group(1), m.group(1)), text)
        text = re.sub(r"(?<![\w/=\"'(\x00])(https?://[^\s<>\x00]+[^\s<>\x00.,;:!?)\]'\"])",
                      lambda m: link_html(m.group(1), m.group(1)), text)
    text = esc(text, False)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", text)
    text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", text)
    if not ctx.in_heading:
        text = ctx.site.link_ids(text, ctx.doc)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: ph[int(m.group(1))], text)
    return text


def indent_of(s):
    return len(s.expandtabs(4)) - len(s.expandtabs(4).lstrip(" "))


def is_block_start(lines, i):
    ln = lines[i]
    if FENCE_RE.match(ln) or HEAD_RE.match(ln) or HR_RE.match(ln) or re.match(r"^\s{0,3}>", ln):
        return True
    if LIST_RE.match(ln) and ln.strip() not in ("-", "*", "+"):
        return True
    if ln.lstrip().startswith("<!--"):
        return True
    return "|" in ln and i + 1 < len(lines) and "|" in lines[i + 1] + ln and bool(TABLE_SEP_RE.match(lines[i + 1]))


def render_heading(level, raw, ctx, line):
    m = CUSTOM_ID_RE.search(raw)
    text = CUSTOM_ID_RE.sub("", raw) if m else raw
    anchor = m.group(1) if m else ctx.slug(plain(text))
    ident = ctx.site.id_at_start(text)
    ctx.in_heading = True
    body = inline(text, ctx)
    ctx.in_heading = False
    ctx.headings.append((level, plain(text), anchor, line))
    extra = f'<span class="anchor-id" id="{esc(ident)}"></span>' if ident and ident != anchor else ""
    return f'<h{level} id="{esc(anchor)}">{extra}{body}<a class="hlink" href="#{esc(anchor)}" aria-label="Link to this section">#</a></h{level}>'


def render_table(lines, i, ctx):
    head = split_row(lines[i])
    aligns = []
    for c in split_row(lines[i + 1]):
        c = c.strip()
        aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "")
    i += 2
    rows = []
    while i < len(lines) and lines[i].strip() and "|" in lines[i]:
        rows.append(split_row(lines[i]))
        i += 1

    def cell(tag, c, k):
        a = aligns[k] if k < len(aligns) else ""
        style = f' style="text-align:{a}"' if a else ""
        return f"<{tag}{style}>{inline(c, ctx)}</{tag}>"

    out = ["<div class=\"table-wrap\"><table><thead><tr>" + "".join(cell("th", c, k) for k, c in enumerate(head))
           + "</tr></thead><tbody>"]
    for r in rows:
        r = (r + [""] * len(head))[:max(len(head), len(r))]
        first = re.sub(r"^\[([^\]]+)\]\(#[^)]*\)$", r"\1", re.sub(r"[*`]", "", r[0]).strip())
        rid = f' id="{esc(first)}"' if ctx.site.idre and ctx.site.idre.fullmatch(first) else ""
        out.append(f"<tr{rid}>" + "".join(cell("td", c, k) for k, c in enumerate(r)) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out), i


def render_list(lines, i, ctx):
    n = len(lines)
    m = LIST_RE.match(lines[i])
    base = indent_of(m.group(1))
    ordered = m.group(2)[0].isdigit()
    start = int(re.match(r"\d+", m.group(2)).group()) if ordered else 1
    items = []
    while i < n:
        m = LIST_RE.match(lines[i])
        if not m or indent_of(m.group(1)) != base or m.group(2)[0].isdigit() != ordered or HR_RE.match(lines[i]):
            break
        cind = len(m.group(0)) if m.group(3) else len(m.group(0)) + 1
        item, blank = [lines[i][len(m.group(0)):]], False
        i += 1
        while i < n:
            ln = lines[i]
            if not ln.strip():
                j = i
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and indent_of(lines[j]) > base and not (LIST_RE.match(lines[j]) and indent_of(lines[j]) == base):
                    item += [""] * (j - i)
                    i, blank = j, True
                    continue
                nm = LIST_RE.match(lines[j]) if j < n else None
                if nm and indent_of(nm.group(1)) == base and nm.group(2)[0].isdigit() == ordered:
                    blank = True
                break
            if indent_of(ln) > base:
                exp = ln.expandtabs(4)
                item.append(exp[min(cind, indent_of(exp)):])
                i += 1
                continue
            if not is_block_start(lines, i) and item[-1].strip():
                item.append(ln.strip())
                i += 1
                continue
            break
        items.append((item, blank))
    out = []
    for item, blank in items:
        cls = ""
        tm = re.match(r"^\[([ xX])\]\s+", item[0])
        if tm:
            item[0] = item[0][tm.end():]
            cls = ' class="task"'
        inner = render_blocks(item, ctx)
        if not blank:
            inner = re.sub(r"^<p>(.*?)</p>", r"\1", inner, count=1, flags=re.S)
        if tm:
            inner = ('<span class="check done">✓</span> ' if tm.group(1) != " " else '<span class="check">☐</span> ') + inner
        out.append(f"<li{cls}>{inner}</li>")
    tag = "ol" if ordered else "ul"
    st = f' start="{start}"' if ordered and start != 1 else ""
    return f"<{tag}{st}>" + "".join(out) + f"</{tag}>", i


def render_blocks(lines, ctx, top=False):
    out, i, n = [], 0, len(lines)
    while i < n:
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith("<!--"):
            while i < n and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        m = FENCE_RE.match(ln)
        if m:
            fence, lang = m.group(2), m.group(3).lower()
            code, i = [], i + 1
            close = re.compile(r"^\s*%s{%d,}\s*$" % (re.escape(fence[0]), len(fence)))
            while i < n and not close.match(lines[i]):
                code.append(lines[i])
                i += 1
            i += 1
            body = esc("\n".join(code), False)
            if lang == "mermaid":
                ctx.mermaid = True
                out.append(f'<pre class="mermaid">{body}</pre>')
            else:
                cls = f' class="language-{esc(lang)}"' if lang else ""
                out.append(f"<pre><code{cls}>{body}</code></pre>")
            continue
        m = HEAD_RE.match(ln)
        if m:
            out.append(render_heading(len(m.group(1)), m.group(2), ctx, i if top else None))
            i += 1
            continue
        if HR_RE.match(ln):
            out.append("<hr>")
            i += 1
            continue
        if "|" in ln and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]) and "|" in lines[i + 1] + ln:
            html_, i = render_table(lines, i, ctx)
            out.append(html_)
            continue
        if re.match(r"^\s{0,3}>", ln):
            q = []
            while i < n and lines[i].strip() and re.match(r"^\s{0,3}>", lines[i]):
                q.append(re.sub(r"^\s{0,3}> ?", "", lines[i]))
                i += 1
            am = re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$", q[0].strip(), re.I) if q else None
            if am:
                kind = am.group(1).lower()
                out.append(f'<div class="callout {kind}"><p class="callout-title">{kind.title()}</p>'
                           f"{render_blocks(q[1:], ctx)}</div>")
            else:
                out.append("<blockquote>" + render_blocks(q, ctx) + "</blockquote>")
            continue
        if LIST_RE.match(ln) and s not in ("-", "*", "+"):
            html_, i = render_list(lines, i, ctx)
            out.append(html_)
            continue
        if indent_of(ln) >= 4:
            code = []
            while i < n and (indent_of(lines[i]) >= 4 or not lines[i].strip()):
                code.append(lines[i].expandtabs(4)[4:])
                i += 1
            out.append("<pre><code>" + esc("\n".join(code).rstrip("\n"), False) + "</code></pre>")
            continue
        if i + 1 < n and lines[i + 1].startswith(": ") and not is_block_start(lines, i):
            items = []
            while i < n and lines[i].strip() and i + 1 < n and lines[i + 1].startswith(": "):
                term, i = lines[i].strip(), i + 1
                defs = []
                while i < n and lines[i].startswith(": "):
                    defs.append(lines[i][2:])
                    i += 1
                while i < n and not lines[i].strip():
                    i += 1
                items.append(f"<dt>{inline(term, ctx)}</dt>" + "".join(f"<dd>{inline(d, ctx)}</dd>" for d in defs))
            out.append("<dl>" + "".join(items) + "</dl>")
            continue
        para, start = [ln], i
        i += 1
        setext = None
        while i < n and lines[i].strip():
            sm = re.match(r"^\s{0,3}(=+|-+)\s*$", lines[i])
            if sm:
                setext = 1 if sm.group(1)[0] == "=" else 2
                i += 1
                break
            if is_block_start(lines, i) or (i + 1 < n and lines[i + 1].startswith(": ")):
                break
            para.append(lines[i])
            i += 1
        if setext:
            out.append(render_heading(setext, " ".join(p.strip() for p in para), ctx, start if top else None))
            continue
        joined = "\n".join(p.rstrip(" \\") + "<br>" if (p.endswith("  ") or p.endswith("\\")) else p
                           for p in (x.strip() for x in para[:-1])) + ("\n" if len(para) > 1 else "") + para[-1].strip()
        body = inline(joined, ctx)
        if re.match(r"(?i)^</?(details|summary)\b", joined.strip()):
            out.append(body)
        elif body.strip():
            out.append(f"<p>{body}</p>")
    return "\n".join(out)


def render_doc(site, doc):
    ctx = Ctx(site, doc)
    lines = list(doc.lines)
    for k, ln in enumerate(lines):  # reference-style link definitions
        m = REFDEF_RE.match(ln)
        if m and not doc.cf_lines[k] == "":
            ctx.refdefs[m.group(1).lower()] = m.group(2)
            lines[k] = ""
    first = next((k for k, ln in enumerate(doc.cf_lines) if ln.strip()), None)
    if first is not None and re.match(r"^\s{0,3}#\s", lines[first]):
        lines[first] = ""  # the title is shown in the page header
    return render_blocks(lines, ctx, top=True), ctx


# ---------------------------------------------------------------- the site

class Site:
    """Pages of one docs folder, their IDs, glossary terms and links."""

    def __init__(self, root, cfg):
        self.root, self.cfg = root, cfg
        self.docs, self.files = [], set()
        for f in sorted(root.rglob("*")):
            rel = f.relative_to(root).as_posix()
            if f.is_file():
                if f.suffix == ".md":
                    self.docs.append(Doc(rel, f.read_text(encoding="utf-8")))
                else:
                    self.files.add(rel)
        for d in self.docs:  # brief/index.md is the home page
            if d.rel == "brief/index.md":
                d.out = "index.html"
        self.by_rel = {d.rel: d for d in self.docs}
        self.idtypes = [dict(t, rx=re.compile(f"(?:{t['pattern']})")) for t in cfg.get("ids") or []]
        self.idre = (re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(f"(?:{t['pattern']})" for t in self.idtypes))
                     if self.idtypes else None)
        self.defs = {}
        for d in self.docs if self.idre else []:
            for v in as_list(d.fm.get("id")):
                if self.idre.fullmatch(str(v)):
                    self.defs[str(v)] = (d, "", d.title)
            for lv, text, _ in d.headings:
                ident = self.id_at_start(text)
                if ident and lv > 1:
                    self.defs.setdefault(ident, (d, ident, plain(text)))
            for cells, _, header in d.rows:
                first = re.sub(r"[*`]", "", cells[0]).strip()
                if not header and self.idre.fullmatch(first):
                    self.defs.setdefault(first, (d, first, plain(cells[1])[:160] if len(cells) > 1 else ""))
        g = self.by_rel.get("glossary.md")
        self.terms = sorted(([plain(c[0]), plain(c[1])[:300], g.out] for c, _, h in g.rows
                             if not h and len(c) >= 2 and plain(c[0])), key=lambda t: t[0].lower()) if g else []

    def id_at_start(self, text):
        m = self.idre.match(plain(text)) if self.idre else None
        return m.group(0) if m else None

    def link_ids(self, text, doc):
        if not self.idre:
            return text

        def one(m):
            ident = m.group(0)
            if ident in self.defs:
                d, anchor, title = self.defs[ident]
                href = ("" if d is doc else rel_href(doc.out, d.out)) + (f"#{anchor}" if anchor else "")
                return f'<a class="idref" href="{esc(href or "#")}" title="{esc(title)}">{ident}</a>'
            t = next((t for t in self.idtypes if t["rx"].fullmatch(ident)), {})
            if t.get("url"):
                return f'<a class="idref ext" href="{esc(t["url"].format(id=ident))}">{ident}</a>'
            return f'<span class="idref undefined" title="Not defined in these docs">{ident}</span>'

        parts, depth = re.split(r"(<[^>]+>|\x00\d+\x00)", text), 0
        for k, p in enumerate(parts):
            if p.startswith("<"):
                depth += -1 if p.startswith("</a") else 1 if p.startswith("<a ") else 0
            elif p and not p.startswith("\x00") and depth == 0:
                parts[k] = self.idre.sub(one, p)
        return "".join(parts)

    def resolve(self, doc, target):
        t = target.strip()
        if t.startswith("#"):
            return "anchor", t[1:], ""
        sch = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", t)
        if sch:
            return ("ext" if sch.group(1).lower() in SAFE_SCHEMES else "bad"), t, ""
        path, _, anchor = t.partition("#")
        if not path:
            return "page", doc, anchor
        cand = posixpath.normpath(posixpath.join(posixpath.dirname(doc.rel), path))
        for c in (cand, cand + ".md", cand + "/index.md", cand + "/README.md"):
            if c in self.by_rel:
                return "page", self.by_rel[c], anchor
            if c in self.files:
                return "file", c, anchor
        return "broken", cand, anchor

    def nav(self):
        out = []
        for f in self.cfg["folders"]:
            ds = sorted((d for d in self.docs if d.rel.startswith(f + "/")), key=lambda d: (not d.is_index, d.rel))
            if ds:
                idx = ds[0] if ds[0].is_index else None
                n = {"t": label(f), "c": [{"t": d.title, "u": d.out} for d in ds if d is not idx]}
                if idx:
                    n["u"] = idx.out
                if not n["c"]:
                    n.pop("c")
                out.append(n)
        if "glossary.md" in self.by_rel:
            out.append({"t": "Glossary", "u": self.by_rel["glossary.md"].out})
        return out


LABELS = {"adr": "ADRs", "api": "API"}


def label(folder):
    return LABELS.get(folder, humanize(folder))


def page_html(cfg, out, title, body, kicker="", toc="", built=""):
    root = "../" * out.count("/")
    toc_html = f'<aside class="toc" aria-label="On this page"><p>On this page</p>{toc}</aside>' if toc else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · {esc(cfg['title'])}</title>
<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body data-root="{root}" data-page="{esc(out)}" data-mermaid="1">
<a class="skip" href="#content">Skip to content</a>
<div class="layout">
<nav class="sidebar" id="sidebar" aria-label="Documentation">
<a class="brand" href="{root}index.html">{esc(cfg['title'])}</a>
<div class="search" role="search"><input id="q" type="search" placeholder="Search" aria-label="Search the documentation" autocomplete="off"><kbd>/</kbd></div>
<div id="nav"></div>
</nav>
<main id="content" tabindex="-1">
<header class="page-head">
<button class="menu" type="button" aria-controls="sidebar" aria-expanded="false" aria-label="Menu">☰</button>
{f'<p class="kicker">{esc(kicker)}</p>' if kicker else ''}<h1>{esc(title)}</h1>
</header>
<div class="page-body"><article class="doc">{body}</article>{toc_html}</div>
<footer class="site-footer"><span>{esc(built)}</span></footer>
</main>
</div>
<div id="results" class="results" hidden></div>
<script src="{root}assets/nav.js"></script>
<script src="{root}assets/terms.js"></script>
<script src="{root}assets/site.js"></script>
</body>
</html>
"""


def build_site(src, out, cfg, built, assets):
    import json, shutil
    site = Site(src, cfg)
    shutil.rmtree(out, ignore_errors=True)
    (out / "assets").mkdir(parents=True)
    for name in ("site.css", "site.js"):
        shutil.copy2(assets / name, out / "assets" / name)
    for f in site.files:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / f, out / f)
    search = []
    for d in site.docs:
        body, ctx = render_doc(site, d)
        heads = [(lv, t, a) for lv, t, a, _ in ctx.headings if lv in (2, 3)]
        toc = "<ul>" + "".join(f'<li class="l{lv}"><a href="#{esc(a)}">{esc(t)}</a></li>' for lv, t, a in heads) + "</ul>" \
            if len(heads) > 1 else ""
        kicker = label(d.rel.split("/")[0]) if "/" in d.rel and d.out != "index.html" else ""
        (out / d.out).parent.mkdir(parents=True, exist_ok=True)
        (out / d.out).write_text(page_html(cfg, d.out, d.title, body, kicker, toc, built), encoding="utf-8")
        tops = [(t, a, ln) for lv, t, a, ln in ctx.headings if ln is not None and lv == 2]
        bounds = [("", None, 0)] + tops + [(None, None, len(d.cf_lines))]
        for k in range(len(bounds) - 1):
            t, a, start = bounds[k]
            search.append([d.title, t, d.out + (f"#{a}" if a else ""), plain(" ".join(d.cf_lines[start:bounds[k + 1][2]]))[:3000]])
    w = lambda n, v, data: (out / "assets" / n).write_text(f"window.{v} = {json.dumps(data)};\n", encoding="utf-8")
    w("nav.js", "DOCSITE_NAV", site.nav())
    w("terms.js", "DOCSITE_TERMS", site.terms)
    w("search.js", "DOCSITE_SEARCH", search)
    return len(site.docs)
