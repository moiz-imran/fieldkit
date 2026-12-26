#!/usr/bin/env python3
"""doc-site: gather documentation from repos, folders and Confluence exports into one
static site, and report the gaps in that documentation.

Standard library only. Python 3.9+ (3.11+ also reads names from pyproject.toml/Cargo.toml).

  doc-site.py init   --config .doc-site/doc-site.json --source ../repo-a --source exports/ENG.zip
  doc-site.py ingest --config .doc-site/doc-site.json   # sources -> corpus/ + state/
  doc-site.py gaps   --config .doc-site/doc-site.json   # corpus -> gaps.json
  doc-site.py build  --config .doc-site/doc-site.json   # corpus + gaps + review.md -> site/
  doc-site.py all    --config .doc-site/doc-site.json   # ingest, gaps, build
"""
import argparse
import collections
import csv
import datetime as dt
import functools
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import urllib.parse
import zipfile
from html.parser import HTMLParser
from pathlib import Path

try:
    import tomllib
except ImportError:  # ponytail: names from TOML manifests need 3.11+, the directory name is used otherwise
    tomllib = None

SKILL_DIR = Path(__file__).resolve().parent.parent
TODAY = dt.date.today()

PRUNE_DIRS = {".git", "node_modules", "vendor", ".venv", "venv", "__pycache__", ".doc-site", ".docsite", "dist", "build",
              "target", ".next", ".nuxt", "coverage", ".idea", ".vscode", ".terraform", ".tox", ".mypy_cache",
              ".pytest_cache", "bower_components", ".gradle", "out", ".cache", ".turbo", "site-packages"}
DOC_EXT = {".md", ".markdown", ".mdx", ".txt", ".html", ".htm"}
ASSET_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
CONVERT_EXT = {".docx", ".doc", ".pdf", ".pptx", ".ppt", ".odt", ".rtf", ".xlsx", ".pages", ".key", ".epub"}
TYPE_INCLUDE = {"repo": ["**/*.md", "**/*.mdx", "**/*.markdown"], "docs": ["**/*"], "confluence": ["**/*"]}
SAFE_SCHEMES = {"http", "https", "mailto", "ftp", "tel"}
SEVERITIES = ["high", "medium", "low"]

DEFAULTS = {
    "title": "Documentation",
    "home": None,
    "sources": [],
    "ids": [{"name": "ADR", "pattern": r"ADR-\d{1,4}"}],
    "sections": [],
    "kinds": {
        "adr": {"match": ["**/adr/**", "**/adrs/**", "**/decisions/**", "**/architecture-decisions/**"],
                "require": ["status", "context", "decision", "consequence"]},
        "runbook": {"match": ["**/runbook*/**", "**/*runbook*.md", "**/playbook*/**"],
                    "require": ["alert|symptom|trigger", "step|procedure|resolution|mitigation",
                                "escalat|contact|owner"]},
        "rfc": {"match": ["**/rfc/**", "**/rfcs/**"], "require": ["status", "motivation|problem|context",
                                                            "proposal|design|solution"]},
    },
    "expect": [
        {"name": "Overview", "keywords": ["overview", "introduction", "readme"]},
        {"name": "Architecture", "keywords": ["architecture", "system design", "system context"]},
        {"name": "Getting started", "keywords": ["getting started", "onboarding", "setup", "quickstart",
                                                 "installation", "local development"]},
        {"name": "Architecture decisions", "keywords": ["adr", "adrs", "decision record", "decisions"]},
        {"name": "Deployment and environments", "keywords": ["deploy", "deployment", "infrastructure",
                                                             "environments", "release"]},
        {"name": "Operations and runbooks", "keywords": ["runbook", "runbooks", "playbook", "operations",
                                                         "on-call", "oncall", "incident", "monitoring"]},
        {"name": "Security", "keywords": ["security", "threat model", "authentication", "authorization",
                                          "permissions"]},
        {"name": "API reference", "keywords": ["api reference", "api docs", "openapi", "swagger", "endpoints",
                                               "api contract", "api contracts"]},
        {"name": "Data model", "keywords": ["data model", "schema", "erd", "database", "entities"]},
        {"name": "Testing", "keywords": ["testing", "test strategy", "test plan", "qa"]},
        {"name": "Glossary", "keywords": ["glossary", "terminology"]},
        {"name": "Contributing", "keywords": ["contributing", "conventions", "code review", "style guide"]},
    ],
    "stale_days": 365,
    "min_words": 60,
    "orphans": True,
    "mermaid": True,
    "meta_fields": ["status", "date", "owner", "owners", "author", "authors", "reviewer", "tags", "updated",
                    "last_updated", "version"],
    "ignore_gaps": [],
    "health": True,
    "nav": "sources",
    "footer": "",
}


# ---------------------------------------------------------------- helpers

@functools.lru_cache(maxsize=None)
def glob_re(pat):
    out, i = "", 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pat.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pat[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pat[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pat[i]), i + 1
    return re.compile(out + "$", re.I)


def gmatch(path, pats):
    return any(glob_re(p.lstrip("/")).match(path) for p in pats or [])


def slugify(text):
    s = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"[\s_-]+", "-", s)[:80].strip("-")


def humanize(name):
    name = re.sub(r"\.[a-z]+$", "", name)
    return re.sub(r"[-_]+", " ", name).strip().capitalize() or name


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def esc(s, quote=True):
    return html.escape(str(s), quote=quote)


def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def read_text(path):
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def parse_date(v):
    if isinstance(v, dt.date):
        return v
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(v or ""))
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def unique(name, used):
    base, n = name or "source", 1
    while name in used or not name:
        n += 1
        name = f"{base}-{n}"
    used.add(name)
    return name


# ---------------------------------------------------------------- front matter (a YAML subset)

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


# ---------------------------------------------------------------- HTML (Confluence export and others) to Markdown

def extract_region(raw):
    """The main content of a page, without its site chrome, or the whole page."""
    for pat in (r'<div[^>]*\bid=["\']main-content["\']', r"<main\b", r"<article\b",
                r'<div[^>]*\bid=["\']content["\']', r"<body\b"):
        m = re.search(pat, raw, re.I)
        if not m:
            continue
        tag = re.match(r"<(\w+)", m.group(0)).group(1).lower()
        depth, pos = 0, m.start()
        for t in re.finditer(r"<(/?)%s\b[^>]*>" % tag, raw[pos:], re.I):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                return raw[pos:pos + t.end()]
        return raw[pos:]
    return raw


class HtmlToMd(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg", "head", "nav", "button", "form", "iframe", "select",
            "textarea"}
    BLOCK = {"p", "div", "section", "article", "main", "header", "footer", "aside", "figure", "figcaption", "dl",
             "address", "details", "summary"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.buf = [[]]
        self.kinds = []
        self.skip = 0
        self.lists = []
        self.pre = 0
        self.tables = []
        self.dd = 0
        self.code = 0

    def emit(self, s):
        self.buf[-1].append(s)

    def push(self, kind):
        self.buf.append([])
        self.kinds.append(kind)

    def pop(self):
        self.kinds.pop()
        return "".join(self.buf.pop())

    def in_cell(self):
        return bool(self.tables) and self.tables[-1]["cell"] is not None

    def block(self):
        if self.lists or self.in_cell() or self.dd:
            self.emit(" ")
        else:
            self.emit("\n\n")

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if re.fullmatch(r"h[1-6]", tag):
            self.block()
            if not self.in_cell():
                self.emit("#" * int(tag[1]) + " ")
        elif tag in self.BLOCK:
            self.block()
        elif tag == "dt":
            self.emit("\n\n")
        elif tag == "dd":
            self.emit("\n: ")
            self.dd += 1
        elif tag == "br":
            self.emit(" " if self.in_cell() else "  \n")
        elif tag == "hr":
            self.emit("\n\n---\n\n")
        elif tag in ("ul", "ol"):
            if not self.lists:
                self.emit("\n\n")
            self.lists.append(tag)
        elif tag == "li":
            depth = max(len(self.lists), 1)
            marker = "1. " if self.lists and self.lists[-1] == "ol" else "- "
            self.emit("\n" + "  " * (depth - 1) + marker)
        elif tag == "pre":
            self.push("pre")
            self.pre += 1
        elif tag == "code" and not self.pre:
            self.emit("`")
            self.code += 1
        elif tag in ("strong", "b"):
            self.emit("**")
        elif tag in ("em", "i"):
            self.emit("*")
        elif tag == "a":
            self.push(("a", a.get("href") or ""))
        elif tag == "img":
            src = a.get("src") or ""
            if src:
                self.emit(f"![{(a.get('alt') or '').replace(']', '')}]({src.replace(' ', '%20')})")
        elif tag == "table":
            self.tables.append({"rows": [], "row": None, "cell": None})
        elif tag == "tr" and self.tables:
            self.tables[-1]["row"] = []
        elif tag in ("td", "th") and self.tables:
            self.tables[-1]["cell"] = True
            self.push("cell")
        elif tag == "blockquote":
            self.push("quote")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if re.fullmatch(r"h[1-6]", tag) or tag in self.BLOCK:
            self.block()
        elif tag == "dd" and self.dd:
            self.dd -= 1
        elif tag in ("ul", "ol") and self.lists:
            self.lists.pop()
            if not self.lists:
                self.emit("\n\n")
        elif tag == "pre" and self.pre and self.kinds and self.kinds[-1] == "pre":
            self.pre -= 1
            content = self.pop().strip("\n")
            fence = "`" * max(3, max((len(r) for r in re.findall(r"`+", content)), default=0) + 1)
            self.emit(f"\n\n{fence}\n{content}\n{fence}\n\n")
        elif tag == "code" and not self.pre:
            self.emit("`")
            self.code = max(0, self.code - 1)
        elif tag in ("strong", "b"):
            self.emit("**")
        elif tag in ("em", "i"):
            self.emit("*")
        elif tag == "a" and self.kinds and isinstance(self.kinds[-1], tuple):
            href = self.kinds[-1][1]
            text = self.pop().strip()
            if href and text and not href.startswith("javascript:"):
                self.emit(f"[{text}]({href.replace(' ', '%20')})")
            else:
                self.emit(text)
        elif tag in ("td", "th") and self.tables and self.kinds and self.kinds[-1] == "cell":
            text = re.sub(r"\s+", " ", self.pop()).strip().replace("|", "\\|")
            t = self.tables[-1]
            if t["row"] is None:
                t["row"] = []
            t["row"].append(text)
            t["cell"] = None
        elif tag == "tr" and self.tables:
            t = self.tables[-1]
            if t["row"]:
                t["rows"].append(t["row"])
            t["row"] = None
        elif tag == "table" and self.tables:
            t = self.tables.pop()
            if t["row"]:
                t["rows"].append(t["row"])
            self.emit(self.table_md(t["rows"]))
        elif tag == "blockquote" and self.kinds and self.kinds[-1] == "quote":
            text = self.pop().strip()
            self.emit("\n\n" + "\n".join("> " + ln for ln in text.splitlines()) + "\n\n")

    def table_md(self, rows):
        if not rows:
            return ""
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
        lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
        if self.in_cell() or self.lists:  # ponytail: nested tables are flattened to text
            return " ".join(" ".join(r) for r in rows)
        return "\n\n" + "\n".join(lines) + "\n\n"

    def handle_data(self, data):
        if self.skip:
            return
        if self.pre:
            self.emit(data)
        elif self.code:
            self.emit(re.sub(r"\s+", " ", data))
        else:  # literal text stays literal: "<script>" in prose must not become markup
            self.emit(re.sub(r"([\\`*_\[\]<>])", r"\\\1", re.sub(r"\s+", " ", data)))

    def markdown(self):
        while len(self.buf) > 1:
            kind = self.kinds[-1]
            self.buf[-2].append(self.pop())
            del kind
        text = "".join(self.buf[0])
        text = "\n".join("" if not ln.strip() else ln if ln.endswith("  ") else ln.rstrip() for ln in text.splitlines())
        text = re.sub(r"\n[ \t]+(?=: )", "\n", text)
        lines, fence = [], None
        for ln in text.split("\n"):
            fm = re.match(r"^(`{3,})\s*$", ln)
            if fm and (fence is None or fm.group(1) == fence):
                fence = None if fence else fm.group(1)
            elif not fence:
                ln = re.sub(r"^: +", ": ", re.sub(r"(?<=\S) {2,}(?=\S)", " ", ln))
            lines.append(ln)
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


def html_title(raw):
    m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
    if not m:
        return ""
    t = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    if " : " in t:
        t = t.split(" : ")[-1]  # Confluence: "Space : Page"
    return re.split(r" \| | — | - ", t)[0].strip()


def html_to_md(raw, fallback_title):
    meta = {}
    m = re.search(r"last (?:modified|updated)(?: by .*?)? on ([A-Z][a-z]{2,8} \d{1,2}, \d{4})", raw, re.S)
    if m:
        for fmt in ("%b %d, %Y", "%B %d, %Y"):
            try:
                meta["updated"] = dt.datetime.strptime(m.group(1), fmt).date().isoformat()
                break
            except ValueError:
                pass
    title = html_title(raw) or fallback_title
    p = HtmlToMd()
    p.feed(extract_region(raw))
    p.close()
    md = p.markdown()
    if not re.search(r"^# ", md, re.M):
        md = f"# {title}\n\n{md}"
    return md, meta


def to_markdown(text, ext, stem):
    if ext in (".html", ".htm"):
        return html_to_md(text, humanize(stem))
    if ext == ".mdx":
        text = "\n".join(ln for ln in text.splitlines() if not re.match(r"^(import|export)\s", ln))
    if ext == ".txt":
        return f"# {humanize(stem)}\n\n{text}", {}
    return text, {}


# ---------------------------------------------------------------- git and source discovery

def git(args, cwd, timeout=120):
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(cwd), *args], capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def remote_web(url):
    if not url:
        return ""
    url = re.sub(r"^git@([^:]+):", r"https://\1/", url)
    url = re.sub(r"^ssh://(?:git@)?([^/:]+)(?::\d+)?/", r"https://\1/", url)
    url = re.sub(r"^https?://[^@/]+@", "https://", url)  # drop credentials
    return re.sub(r"\.git$", "", url) if url.startswith("http") else ""


def git_info(path):
    d = path if path.is_dir() else path.parent
    top = git(["rev-parse", "--show-toplevel"], d)
    if not top:
        return None
    web = remote_web(git(["remote", "get-url", "origin"], d))
    return {"top": top, "commit": git(["rev-parse", "HEAD"], d), "branch": git(["rev-parse", "--abbrev-ref", "HEAD"], d),
            "web": web, "dirty": bool(git(["status", "--porcelain", "--", "."], d))}


def git_dates(info, root):
    """Last commit date of every file under root, from one git log pass."""
    if not info:
        return {}
    out = git(["log", "--format=%x01%cs", "--name-only", "--no-renames", "--", str(root)], info["top"], timeout=300)
    dates, cur = {}, None
    for line in out.splitlines():
        if line.startswith("\x01"):
            cur = line[1:]
        elif line and line not in dates:
            dates[line] = cur
    return dates


def safe_url(url):
    """http(s) URLs only: provenance comes from documents and must never become a script link."""
    url = str(url or "").strip()
    return url if re.match(r"(?i)^https?://", url) else None


def blob_url(info, real_path, line=None):
    if not info or not info.get("web") or not info.get("commit"):
        return None
    try:
        rel = Path(real_path).resolve().relative_to(Path(info["top"]).resolve()).as_posix()
    except ValueError:
        return None
    web = info["web"]
    sep = "/-/blob/" if "gitlab" in web else "/src/" if "bitbucket" in web else "/blob/"
    url = f"{web}{sep}{info['commit']}/{urllib.parse.quote(rel)}"
    return url + (f"#L{line}" if line else "")


def walk(root):
    """Files under root. A symlink that points outside root is skipped, so a source cannot pull in other files."""
    real_root = Path(root).resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE_DIRS and (not d.startswith(".") or d == ".github"))
        for fn in sorted(filenames):
            f = Path(dirpath) / fn
            try:
                f.resolve().relative_to(real_root)
            except (ValueError, OSError):
                continue
            yield f


MANIFESTS = {"package.json": "node", "pyproject.toml": "python", "setup.py": "python", "setup.cfg": "python",
             "go.mod": "go", "Cargo.toml": "rust", "pom.xml": "java", "build.gradle": "java",
             "build.gradle.kts": "java", "Gemfile": "ruby", "composer.json": "php", "mix.exs": "elixir",
             "Dockerfile": "container", "serverless.yml": "serverless", "Chart.yaml": "helm"}


def detect_type(path):
    path = Path(path)
    if path.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
                idx = [n for n in names if n.endswith("index.html")]
                if idx and ("confluence" in z.read(idx[0])[:20000].decode("utf-8", "ignore").lower()
                            or any("/attachments/" in n for n in names)):
                    return "confluence"
        except (zipfile.BadZipFile, OSError):
            pass
        return "docs"
    if path.is_dir():
        idx = path / "index.html"
        if idx.exists() and "confluence" in read_text(idx)[:20000].lower():
            return "confluence"
        if (path / ".git").exists() or any((path / m).exists() for m in MANIFESTS):
            return "repo"
    return "docs"


def manifest_name(path, kind):
    try:
        if path.name == "package.json":
            return json.loads(read_text(path)).get("name")
        if path.name in ("pyproject.toml", "Cargo.toml") and tomllib:
            data = tomllib.loads(read_text(path))
            return (data.get("project") or data.get("package") or data.get("tool", {}).get("poetry") or {}).get("name")
        if path.name == "go.mod":
            m = re.search(r"^module\s+(\S+)", read_text(path), re.M)
            return m.group(1).rsplit("/", 1)[-1] if m else None
        if path.name == "pom.xml":
            m = re.search(r"<artifactId>([^<]+)</artifactId>", read_text(path))
            return m.group(1) if m else None
    except (ValueError, OSError):
        return None
    return None


def scan_code(root, label):
    """Components, configuration keys and API specs in a code repository."""
    comps, env, apis, ci = {}, [], [], []
    for f in walk(root):
        rel = f.relative_to(root).as_posix()
        d = posixpath.dirname(rel)
        kind = MANIFESTS.get(f.name) or ("dotnet" if f.suffix == ".csproj" else None)
        if kind:
            c = comps.setdefault(d, {"path": d or ".", "types": [], "name": None})
            if kind not in c["types"]:
                c["types"].append(kind)
            c["name"] = c["name"] or manifest_name(f, kind)
        if re.fullmatch(r"(\.env\.(example|sample|template|dist)|example\.env|env\.example|\.env\.local\.example)",
                        f.name, re.I):
            keys = re.findall(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]{2,})\s*=", read_text(f), re.M)
            env.append({"file": rel, "keys": sorted(set(keys))})
        if re.search(r"(openapi|swagger|asyncapi)[^/]*\.(ya?ml|json)$", f.name, re.I):
            apis.append(rel)
        if rel.startswith(".github/workflows/") or f.name in (".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml",
                                                                "bitbucket-pipelines.yml"):
            ci.append(rel)
    for c in comps.values():
        cdir = root / (c["path"] if c["path"] != "." else "")
        c["readme"] = next((p.name for p in sorted(cdir.glob("*")) if re.fullmatch(r"readme(\.\w+)?", p.name, re.I)),
                           None)
        c["name"] = c["name"] or (label if c["path"] == "." else posixpath.basename(c["path"]))
    return {"components": sorted(comps.values(), key=lambda c: natural_key(c["path"])), "env": env, "apis": apis,
            "ci": ci}


# ---------------------------------------------------------------- config

def load_config(path):
    path = Path(path).resolve()
    if not path.exists():
        sys.exit(f"Config not found: {path}. Run: doc-site.py init --config {path} --source PATH ...")
    cfg = {**DEFAULTS, **json.loads(path.read_text(encoding="utf-8"))}
    w = path.parent
    cfg.update(_dir=w, _corpus=w / "corpus", _state=w / "state", _site=w / "site", _gaps=w / "gaps.json",
               _review=w / "review.md")
    return cfg


def cmd_init(args):
    path = Path(args.config).resolve()
    if path.exists() and not args.force:
        sys.exit(f"{path} exists. Edit it, or pass --force to overwrite.")
    sources = []
    for s in args.source or []:
        p = Path(s).resolve()
        if not p.exists():
            print(f"! not found, added anyway: {p}")
        sources.append({"path": os.path.relpath(p, path.parent) if p.exists() else s,
                        "label": p.stem if p.is_file() else p.name,
                        "type": detect_type(p) if p.exists() else "docs"})
    cfg = {k: DEFAULTS[k] for k in ("title", "home", "ids", "sections", "kinds", "expect", "stale_days",
                                     "min_words", "ignore_gaps")}
    cfg["title"] = args.title or DEFAULTS["title"]
    cfg["sources"] = sources
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    gi = path.parent / ".gitignore"
    if not gi.exists():
        gi.write_text("corpus/\nstate/\nsite/\nunzipped/\ngaps.json\n", encoding="utf-8")
    print(f"Wrote {path} with {len(sources)} source(s).")
    for s in sources:
        print(f"  {s['label']:<30} {s['type']:<11} {s['path']}")


# ---------------------------------------------------------------- ingest

IMG_REF_RE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)")


def cmd_ingest(cfg):
    corpus, state = cfg["_corpus"], cfg["_state"]
    shutil.rmtree(corpus, ignore_errors=True)
    corpus.mkdir(parents=True)
    state.mkdir(exist_ok=True)
    prov, sources, inventory, used = {}, {}, {}, set()
    for s in cfg["sources"]:
        raw_path = (cfg["_dir"] / s["path"]).resolve()
        label = s.get("label") or raw_path.stem
        slug = unique(slugify(s.get("slug") or label), used)
        rec = {"slug": slug, "label": label, "type": s.get("type") or detect_type(raw_path), "path": s["path"],
               "docs": 0, "assets": 0, "unsupported": [], "skipped": []}
        sources[slug] = rec
        if not raw_path.exists():
            rec["error"] = "not found"
            print(f"! {label}: not found at {raw_path}")
            continue
        root = raw_path
        if raw_path.suffix.lower() == ".zip":
            root = cfg["_dir"] / "unzipped" / slug
            shutil.rmtree(root, ignore_errors=True)
            with zipfile.ZipFile(raw_path) as z:
                z.extractall(root)  # zipfile drops absolute paths and '..' parts
            kids = [p for p in root.iterdir() if not p.name.startswith(("__MACOSX", "."))]
            if len(kids) == 1 and kids[0].is_dir():
                root = kids[0]
        base = root if root.is_dir() else root.parent
        info = git_info(base)
        dates = git_dates(info, root) if info and s.get("git_dates", True) else {}
        top = Path(info["top"]).resolve() if info else None
        rec.update(root=str(base), git=info)
        inc = s.get("include") or TYPE_INCLUDE.get(rec["type"], TYPE_INCLUDE["docs"])
        exc = s.get("exclude") or []
        files = [root] if root.is_file() else walk(root)
        written = []
        for f in files:
            rel = f.relative_to(base).as_posix()
            ext = f.suffix.lower()
            if gmatch(rel, exc):
                continue
            if ext in CONVERT_EXT:
                rec["unsupported"].append(rel)
                continue
            if not gmatch(rel, inc):
                continue
            if ext in DOC_EXT:
                try:
                    md, meta = to_markdown(read_text(f), ext, f.stem)
                except Exception as e:  # one unreadable file must not stop the ingest
                    rec["skipped"].append(f"{rel}: {e}")
                    continue
                out_rel = f"{slug}/{posixpath.splitext(rel)[0]}.md"
                if out_rel in prov:
                    out_rel = f"{slug}/{rel}.md"
                fm = split_front_matter(md)[0]
                git_rel = f.resolve().relative_to(top).as_posix() if top else None
                updated = fm.get("updated") or fm.get("last_updated") or meta.get("updated") or dates.get(git_rel)
                if not updated and not info:
                    updated = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
                prov[out_rel] = {"source": slug, "path": rel, "updated": str(updated) if updated else None,
                                 "url": safe_url(fm.get("source_url")) or blob_url(info, f),
                                 "dirty": bool(info and info.get("dirty"))}
                write(corpus / out_rel, md)
                written.append((md, f))
                rec["docs"] += 1
            elif ext in ASSET_EXT and rec["type"] != "repo":
                (corpus / slug / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, corpus / slug / rel)
                rec["assets"] += 1
        for md, f in written:  # images the docs use, wherever they sit in the source
            for target in IMG_REF_RE.findall(md):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                    continue
                img = (f.parent / urllib.parse.unquote(target.split("#")[0].split("?")[0])).resolve()
                try:
                    irel = img.relative_to(base.resolve()).as_posix()
                except ValueError:
                    continue
                dest = corpus / slug / irel
                if img.is_file() and img.suffix.lower() in ASSET_EXT and not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(img, dest)
                    rec["assets"] += 1
        if rec["type"] == "repo" or s.get("scan_code"):
            inventory[slug] = scan_code(base, label)
    write(state / "provenance.json", json.dumps(prov, indent=1))
    write(state / "sources.json", json.dumps(sources, indent=1))
    write(state / "inventory.json", json.dumps(inventory, indent=1))
    print(f"Ingested {len(prov)} docs from {len(sources)} source(s) into {corpus}")
    for r in sources.values():
        extra = f", {len(r['unsupported'])} need conversion" if r["unsupported"] else ""
        inv = inventory.get(r["slug"])
        extra += f", {len(inv['components'])} code component(s)" if inv else ""
        print(f"  {r['label']:<32} {r['type']:<11} {r['docs']} docs, {r['assets']} images{extra}"
              + (f"  [{r['error']}]" if r.get("error") else ""))
        for u in r["unsupported"][:8]:
            print(f"      convert: {u}")
    suggest_ids(cfg, corpus)


def suggest_ids(cfg, corpus):
    known = re.compile("|".join(f"(?:{t['pattern']})" for t in cfg["ids"])) if cfg["ids"] else None
    counts, examples, pages = collections.Counter(), {}, collections.defaultdict(set)
    for f in corpus.rglob("*.md"):
        for m in re.finditer(r"(?<![\w-])([A-Z][A-Z0-9]{0,9})-(\d{1,6})(?![\w-])", read_text(f)):
            if known and known.fullmatch(m.group(0)):
                continue
            counts[m.group(1)] += 1
            examples.setdefault(m.group(1), m.group(0))
            pages[m.group(1)].add(f)
    found = [(p, n) for p, n in counts.most_common(25) if n >= 3 and len(pages[p]) >= 2]
    if found:
        print("Identifier schemes seen in the docs and not yet in config 'ids':")
        for p, n in found:
            print(f"  {p}-<n>  {n} uses in {len(pages[p])} docs, e.g. {examples[p]}")


# ---------------------------------------------------------------- the corpus as a model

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


class Site:
    """Everything the gap checks and the build share: docs, IDs, links, glossary."""

    def __init__(self, cfg, extra_docs=()):
        self.cfg = cfg
        corpus = cfg["_corpus"]
        if not corpus.exists():
            sys.exit("No corpus yet. Run: doc-site.py ingest --config ...")
        st = cfg["_state"]
        load = lambda n: json.loads((st / n).read_text(encoding="utf-8")) if (st / n).exists() else {}
        self.prov, self.sources, self.inventory = load("provenance.json"), load("sources.json"), load("inventory.json")
        self.docs, self.files = [], set()
        for f in sorted(corpus.rglob("*"), key=lambda p: natural_key(p.as_posix())):
            if not f.is_file():
                continue
            rel = f.relative_to(corpus).as_posix()
            if f.suffix == ".md":
                self.docs.append(Doc(rel, read_text(f), self.prov.get(rel)))
            else:
                self.files.add(rel)
        self.docs.extend(extra_docs)
        self.by_rel = {d.rel: d for d in self.docs}
        self.by_lower = {d.rel.lower(): d for d in self.docs}
        self.idtypes = [dict(t, rx=re.compile(f"(?:{t['pattern']})")) for t in cfg.get("ids") or []]
        self.idre = (re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(f"(?:{t['pattern']})" for t in self.idtypes))
                     if self.idtypes else None)
        self.index_ids()
        self.terms = self.read_glossary()
        self.index_links()

    # IDs
    def idtype(self, ident):
        return next((t for t in self.idtypes if t["rx"].fullmatch(ident)), {})

    def id_at_start(self, text):
        if not self.idre:
            return None
        m = self.idre.match(plain(text))
        return m.group(0) if m else None

    def index_ids(self):
        self.defs, self.dupes = {}, collections.defaultdict(list)
        self.refs = collections.defaultdict(collections.Counter)

        def add(ident, doc, anchor, title, prio, line):
            cur = self.defs.get(ident)
            entry = {"id": ident, "doc": doc, "anchor": anchor, "title": title, "prio": prio, "line": line}
            if cur is None or prio > cur["prio"]:
                self.defs[ident] = entry
            if cur is not None and cur["doc"] is not doc and (min(prio, cur["prio"]) >= 2 or prio == cur["prio"]):
                self.dupes[ident].append(entry)

        if not self.idre:
            return
        for d in self.docs:
            for v in as_list(d.fm.get("id")):
                if self.idre.fullmatch(str(v)):
                    add(str(v), d, "", d.title, 3, 0)
            for lv, text, i in d.headings:
                ident = self.id_at_start(text)
                if ident:
                    rest = re.sub(r"^[\s:.\-–—]+", "", plain(text)[len(ident):])
                    add(ident, d, "" if lv == 1 else ident, rest or plain(text), 2, i)  # an H1 is the page title
            for cells, i, header in d.rows:
                first = re.sub(r"^\[([^\]]+)\]\(#[^)]*\)$", r"\1", re.sub(r"[*`]", "", cells[0]).strip())
                if not header and self.idre.fullmatch(first):
                    add(first, d, first, plain(cells[1])[:160] if len(cells) > 1 else "", 1, i)
            for m in self.idre.finditer(d.code_free):
                self.refs[m.group(0)][d.rel] += 1

    def link_ids(self, text, doc):
        if not self.idre:
            return text

        def one(m):
            ident = m.group(0)
            d = self.defs.get(ident)
            if d:
                href = "" if d["doc"] is doc else rel_href(doc.out, d["doc"].out)
                href += f"#{d['anchor']}" if d["anchor"] else ""
                return f'<a class="idref" href="{esc(href or "#")}" title="{esc(d["title"])}">{ident}</a>'
            t = self.idtype(ident)
            if t.get("url"):
                return f'<a class="idref ext" href="{esc(t["url"].format(id=ident))}">{ident}</a>'
            return f'<span class="idref undefined" title="Not defined anywhere in these docs">{ident}</span>'

        parts = re.split(r"(<[^>]+>|\x00\d+\x00)", text)
        depth = 0
        for k, p in enumerate(parts):
            if p.startswith("<"):
                depth += -1 if p.startswith("</a") else 1 if p.startswith("<a ") else 0
            elif p and not p.startswith("\x00") and depth == 0:
                parts[k] = self.idre.sub(one, p)
        return "".join(parts)

    # links
    def resolve(self, doc, target):
        """('ext'|'bad'|'anchor'|'page'|'file'|'src'|'broken', value, anchor)."""
        t = target.strip()
        if t.startswith("#"):
            return "anchor", t[1:], ""
        sch = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", t)
        if sch:
            name = sch.group(1).lower()
            if name in SAFE_SCHEMES or (name == "data" and t.lower().startswith("data:image/")):
                return "ext", t, ""
            return "bad", t, ""
        if t.startswith("//"):
            return "ext", "https:" + t, ""
        path, _, anchor = t.partition("#")
        path = urllib.parse.unquote(path.split("?")[0])
        src = doc.rel.split("/", 1)[0]
        if not path:
            return "page", doc, anchor
        cand = posixpath.normpath(src + "/" + path.lstrip("/")) if path.startswith("/") else \
            posixpath.normpath(posixpath.join("" if doc.rel.startswith("_") else posixpath.dirname(doc.rel), path))
        stem, ext = posixpath.splitext(cand)
        cands = [cand]
        if ext.lower() in (".html", ".htm", ".markdown", ".mdx", ".txt"):
            cands.append(stem + ".md")
        if not ext:
            cands += [cand + ".md", cand + "/README.md", cand + "/index.md"]
        for c in cands:
            hit = self.by_rel.get(c) or self.by_lower.get(c.lower())
            if hit:
                return "page", hit, anchor
            if c in self.files:
                return "file", c, anchor
        s = self.sources.get(src)
        if s and s.get("root") and doc.prov.get("path"):
            base = Path(s["root"]) / posixpath.dirname(doc.prov["path"])
            real = (Path(s["root"]) / path.lstrip("/")) if path.startswith("/") else (base / path)
            if real.exists():
                return "src", blob_url(s.get("git"), real), str(real)
        return "broken", cand, anchor

    def index_links(self):
        self.inbound = collections.defaultdict(set)
        for d in self.docs:
            for target, _, _ in d.links:
                kind, val, _ = self.resolve(d, target)
                if kind == "page" and val is not d:
                    self.inbound[val.rel].add(d.rel)
        for ident, pages in self.refs.items():
            dd = self.defs.get(ident)
            if dd:
                for p in pages:
                    if p != dd["doc"].rel:
                        self.inbound[dd["doc"].rel].add(p)

    # glossary
    def glossary_docs(self):
        return [d for d in self.docs if str(d.fm.get("kind", "")).lower() == "glossary"
                or re.search(r"(^|/)(glossary|terminology)[^/]*\.md$", d.rel, re.I)
                or re.search(r"(^|/)(\d+[-_])?(glossary|terminology)/(index|readme)\.md$", d.rel, re.I)]

    def read_glossary(self):
        terms = {}

        def add(term, definition, doc):
            term, definition = plain(term), plain(definition)
            if 1 < len(term) <= 60 and definition and term.lower() not in terms:
                terms[term.lower()] = [term, definition[:300], doc.out]

        for d in self.glossary_docs():
            for cells, i, header in d.rows:
                if not header and len(cells) >= 2:
                    add(cells[0], cells[1], d)
            for k, ln in enumerate(d.cf_lines):
                m = re.match(r"^\s*(?:[-*]\s+)?\*\*([^*]+)\*\*\s*(?::|—|–|-)\s*(.+)$", ln)
                if m:
                    add(m.group(1), m.group(2), d)
                if ln.startswith(": ") and k and d.cf_lines[k - 1].strip() and not d.cf_lines[k - 1].startswith(": "):
                    add(d.cf_lines[k - 1], ln[2:], d)
            for lv, text, i in d.headings:
                if lv >= 2:
                    nxt = next((x for x in d.cf_lines[i + 1:i + 6] if x.strip()), "")
                    if nxt and not HEAD_RE.match(nxt):
                        add(text, nxt, d)
        return sorted(terms.values(), key=lambda t: t[0].lower())


# ---------------------------------------------------------------- Markdown rendering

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


# ---------------------------------------------------------------- gaps

TODO_RE = re.compile(r"\b(TODO|TBD|TBC|FIXME|XXX)\b|\b(to be (?:decided|defined|confirmed|determined|written|added)|"
                     r"coming soon|work in progress|open question|placeholder|not yet (?:documented|written|decided))\b",
                     re.I)
COMMON_ACRONYMS = set(
    "API APIS URL URLS URI HTTP HTTPS JSON YAML XML HTML CSS JS TS SQL UI UX ID IDS OK PR PRS CI CD CLI SDK AWS GCP "
    "DB IO OS PDF CSV UTC TODO TBD TBC FIXME README MIT USD EUR EU US USA UK FAQ AM PM IP DNS TLS SSL SSH REST RPC "
    "GB MB KB TB CPU GPU RAM NOTE WARNING IMPORTANT TIP CAUTION MUST SHOULD MAY NOT AND OR IT QA ETA ASAP JWT S3 EC2 "
    "IAM VPC ENV NPM PIP GIT MD PNG SVG JPG GIF XXX V1 V2 V3 NB AI ML LLM UUID GUID TCP UDP SMTP CRUD MVP KPI SLA "
    "SLO SLI RFC ADR ADRS PII GDPR SOC SSO MFA OTP OTEL RDS ECS EKS SQS SNS KMS CDN WAF".split())


def gap_checks(site):
    cfg, gaps = site.cfg, []

    def add(sev, cat, title, doc=None, line=None, detail=""):
        gaps.append({"severity": sev, "category": cat, "title": title, "page": doc.rel if doc else None,
                     "line": line, "detail": detail})

    docs = [d for d in site.docs if not d.rel.startswith("_")]
    # 1. coverage of the kinds of documentation a project needs
    for e in cfg.get("expect") or []:
        kws = [re.compile(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(k.lower())) for k in e.get("keywords", [])]
        hay = lambda d: (d.title + " " + re.sub(r"[/_.-]+", " ", d.rel)).lower()
        if not any(gmatch(d.rel, e.get("match")) or any(k.search(hay(d)) for k in kws) for d in docs):
            add("high", "missing-doc-type", f"No {e['name'].lower()} documentation",
                detail=e.get("why") or f"No page's title or path matches: {', '.join(e.get('keywords', []))}")
    # 2. broken and unsafe links
    for d in docs:
        for target, i, img in d.links:
            kind = site.resolve(d, target)[0]
            if kind == "broken":
                add("medium" if img else "high", "broken-link", f"Broken {'image' if img else 'link'}: {target}",
                    d, d.line_no(i))
            elif kind == "bad":
                add("medium", "unsafe-link", f"Link with an unsafe scheme: {target[:60]}", d, d.line_no(i))
    # 3. required sections per kind of page
    for d in docs:
        for kname, spec in (cfg.get("kinds") or {}).items():
            names_index = any(re.search(r"(?i)readme|index", m) for m in spec.get("match") or [])
            if not gmatch(d.rel, spec.get("match")) or (d.is_index and not names_index) \
                    or re.search(r"template", d.rel, re.I):
                continue
            heads = [plain(t).lower() for _, t, _ in d.headings]
            for req in spec.get("require", []):
                alts = [a.strip().lower() for a in req.split("|")]
                ok = any(any(k.startswith(a) for k in d.fm) or any(a in h for h in heads)
                         or re.search(r"(?im)^\s*[*_]*%s\w*[*_]*\s*:" % re.escape(a), d.code_free) for a in alts)
                if not ok:
                    add("medium", "missing-section", f"{kname.upper()} has no “{alts[0]}” section", d,
                        detail=f"Expected a heading, field or front matter key matching: {req}")
    # 4. thin pages, open items, stale pages
    for d in docs:
        if d.words < cfg["min_words"] and not (d.is_index and d.links):
            add("medium" if d.words < 15 else "low", "stub", f"Thin page ({d.words} words)", d)
        hits = [(i, m) for i, ln in enumerate(d.cf_lines) for m in [TODO_RE.search(ln)] if m]
        for i, m in hits[:10]:
            add("medium", "open-item", f"Open item: {m.group(0)}", d, d.line_no(i), d.cf_lines[i].strip()[:200])
        if len(hits) > 10:
            add("medium", "open-item", f"{len(hits) - 10} more open items on this page", d)
        updated = parse_date(d.prov.get("updated"))
        if updated and (TODAY - updated).days > cfg["stale_days"]:
            add("low", "stale", f"Not changed for {(TODAY - updated).days} days", d,
                detail=f"Last changed {updated.isoformat()}")
    # 5. identifiers
    for ident, pages in sorted(site.refs.items(), key=lambda kv: natural_key(kv[0])):
        if ident not in site.defs and not site.idtype(ident).get("url"):
            first = site.by_rel[next(iter(pages))]
            add("medium", "undefined-id", f"{ident} is referenced but never defined", first,
                detail=f"Referenced {sum(pages.values())} times in {len(pages)} page(s): "
                       + ", ".join(sorted(pages)[:6]))
    for ident, d in site.defs.items():
        t = site.idtype(ident)
        if t.get("expect_refs") and not (set(site.refs.get(ident, {})) - {d["doc"].rel}):
            add("low", "unreferenced-id", f"{ident} is defined but nothing refers to it", d["doc"], d["doc"].line_no(d["line"]))
    for ident, extra in site.dupes.items():
        where = [site.defs[ident]["doc"].rel] + [e["doc"].rel for e in extra]
        add("low", "duplicate-definition", f"{ident} is defined in {len(where)} places", site.defs[ident]["doc"],
            detail="Defined in: " + ", ".join(where))
    # 6. structure
    if cfg.get("orphans", True):
        for d in docs:
            top = d.rel.count("/") <= 1
            if not site.inbound.get(d.rel) and not (d.is_index and top) and not re.search(r"template", d.rel, re.I):
                add("low", "orphan-page", "No other page links here", d)
    titles = collections.defaultdict(list)
    for d in docs:
        if not d.is_index:
            titles[d.title.lower()].append(d)
    for t, ds in titles.items():
        if len(ds) > 1:
            add("low", "duplicate-title", f"{len(ds)} pages are titled “{ds[0].title}”", ds[0],
                detail="Possibly duplicated or conflicting: " + ", ".join(x.rel for x in ds))
    # 7. glossary
    term_set = {t[0].lower() for t in site.terms}
    id_prefixes = {m.group(1) for ident in site.refs for m in [re.match(r"^([A-Z]+)", ident)] if m}
    acr, acr_pages = collections.Counter(), collections.defaultdict(set)
    for d in docs:
        text = site.idre.sub(" ", d.code_free) if site.idre else d.code_free
        for a in re.findall(r"(?<![\w-])([A-Z][A-Z0-9]{1,5})s?(?![\w-])", plain(text)):
            if a.isalpha() or re.search(r"[A-Z].*[A-Z]", a):
                acr[a] += 1
                acr_pages[a].add(d.rel)
    cands = [a for a, n in acr.most_common() if n >= 3 and len(acr_pages[a]) >= 2 and a not in COMMON_ACRONYMS
             and a.lower() not in term_set and a not in id_prefixes]
    if not site.glossary_docs():
        if cands:
            add("medium", "no-glossary", "No glossary",
                detail="Abbreviations used without a definition: " + ", ".join(cands[:30]))
    else:
        for a in cands[:30]:
            add("low", "undefined-term", f"“{a}” is used on {len(acr_pages[a])} pages but not in the glossary",
                site.by_rel[sorted(acr_pages[a])[0]], detail=f"{acr[a]} uses")
    # 8. documentation against the code
    all_text = {d.rel: d.body.lower() for d in docs}
    generic = {"src", "app", "api", "web", "server", "client", "lib", "core", "common", "shared", "utils", "frontend",
               "backend", "service", "services", "packages", "apps", "main", "infra", "docs"}
    for slug, inv in site.inventory.items():
        label = site.sources.get(slug, {}).get("label", slug)
        for c in inv["components"]:
            if c["types"] == ["container"] and len(inv["components"]) > 1:
                continue
            here = f"{slug}/{c['path']}/" if c["path"] != "." else f"{slug}/"
            names = {c["name"].split("/")[-1].lower()} if c["name"] else set()
            base = posixpath.basename(c["path"]).lower()
            if base and base not in generic:
                names.add(base)
            names.add(c["path"].lower())
            names.discard(".")
            pats = [re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(nm)) for nm in names if len(nm) >= 3]
            elsewhere = [r for r, t in all_text.items() if not (c["path"] != "." and r.startswith(here))
                         and any(p.search(t) for p in pats)]
            where = f"{label}/{c['path']}" if c["path"] != "." else label
            if not c["readme"] and c["path"] == ".":
                add("high", "repo-no-readme", f"Repository {label} has no README", detail=f"Types: {', '.join(c['types'])}")
            elif not c["readme"] and not elsewhere:
                add("high", "undocumented-component", f"{c['name']} ({where}) is not documented anywhere",
                    detail=f"A {', '.join(c['types'])} component with no README, and no page mentions it")
            elif not c["readme"]:
                add("medium", "component-no-readme", f"{c['name']} ({where}) has no README",
                    detail=f"Mentioned on {len(elsewhere)} page(s), e.g. {elsewhere[0]}")
            elif not elsewhere and c["path"] != ".":
                add("low", "component-unreferenced", f"{c['name']} ({where}) is only described in its own README",
                    detail="No overview or architecture page mentions it")
        for e in inv["env"]:
            missing = [k for k in e["keys"] if not any(k.lower() in t for t in all_text.values())]
            if missing:
                add("medium", "undocumented-config", f"{len(missing)} configuration key(s) in {label}/{e['file']} "
                    "are not documented", detail=", ".join(missing[:40]))
        for a in inv["apis"]:
            nm = posixpath.basename(a).lower()
            if not any(nm in t or a.lower() in t for t in all_text.values()):
                add("low", "api-spec-unreferenced", f"API spec {label}/{a} is not linked from any page")
    for slug, s in site.sources.items():
        if s.get("error"):
            add("high", "source-missing", f"Source {s['label']} was not found", detail=s["path"])
        elif not s.get("docs"):
            add("high", "empty-source", f"Source {s['label']} has no documentation")
        if s.get("unsupported"):
            add("medium", "unconverted-source", f"{len(s['unsupported'])} file(s) in {s['label']} need conversion "
                "to Markdown", detail=", ".join(s["unsupported"][:12]))
    # suppressions the team has accepted
    keep = []
    for g in gaps:
        if any((not r.get("category") or r["category"] == g["category"]) and
               (not r.get("page") or (g["page"] and gmatch(g["page"], [r["page"]]))) and
               (not r.get("title") or r["title"].lower() in g["title"].lower()) for r in cfg.get("ignore_gaps") or []):
            continue
        keep.append(g)
    keep.sort(key=lambda g: (SEVERITIES.index(g["severity"]), g["category"], natural_key(g["page"] or ""), g["line"] or 0))
    for k, g in enumerate(keep, 1):
        g["id"] = f"G-{k:03d}"
    return keep


def cmd_gaps(cfg):
    site = Site(cfg)
    gaps = gap_checks(site)
    by_sev = collections.Counter(g["severity"] for g in gaps)
    by_cat = collections.Counter(g["category"] for g in gaps)
    data = {"generated": dt.datetime.now().isoformat(timespec="seconds"),
            "summary": {"pages": len(site.docs), "by_severity": dict(by_sev), "by_category": dict(by_cat)},
            "gaps": gaps}
    write(cfg["_gaps"], json.dumps(data, indent=1))
    print(f"{len(gaps)} gaps in {len(site.docs)} pages: " + ", ".join(f"{by_sev.get(s, 0)} {s}" for s in SEVERITIES))
    for c, n in by_cat.most_common():
        print(f"  {c:<26} {n}")
    high = [g for g in gaps if g["severity"] == "high"][:15]
    if high:
        print("High:")
        for g in high:
            print(f"  {g['id']} {g['title']}" + (f"  ({g['page']}:{g['line']})" if g["line"] else
                                                  f"  ({g['page']})" if g["page"] else ""))
    print(f"Wrote {cfg['_gaps']}")


# ---------------------------------------------------------------- build

def page_html(site, out, title, body, kicker="", meta="", toc="", footer="", page_class=""):
    root = "../" * out.count("/")
    cfg = site.cfg
    toc_html = f'<aside class="toc" aria-label="On this page"><p>On this page</p>{toc}</aside>' if toc else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · {esc(cfg['title'])}</title>
<link rel="stylesheet" href="{root}assets/site.css">
</head>
<body class="{page_class}" data-root="{root}" data-page="{esc(out)}" data-mermaid="{'1' if cfg.get('mermaid') else ''}">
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
{f'<p class="kicker">{kicker}</p>' if kicker else ''}<h1>{esc(title)}</h1>{meta}
</header>
<div class="page-body"><article class="doc">{body}</article>{toc_html}</div>
<footer class="site-footer">{footer}<span>Built {TODAY.isoformat()} {('· ' + esc(cfg['footer'])) if cfg.get('footer') else 'with doc-site'}</span></footer>
</main>
</div>
<div id="results" class="results" hidden></div>
<script src="{root}assets/nav.js"></script>
<script src="{root}assets/terms.js"></script>
<script src="{root}assets/site.js"></script>
</body>
</html>
"""


def toc_html(headings):
    items = [(lv, t, a) for lv, t, a, _ in headings if lv in (2, 3)]
    if len(items) < 2:
        return ""
    return "<ul>" + "".join(f'<li class="l{lv}"><a href="#{esc(a)}">{esc(t)}</a></li>' for lv, t, a in items) + "</ul>"


def meta_html(site, doc):
    chips = []
    for k in site.cfg.get("meta_fields") or []:
        v = doc.fm.get(k)
        if v in (None, "", []):
            continue
        val = ", ".join(str(x) for x in as_list(v))
        cls = " status-" + slugify(val) if k == "status" else ""
        chips.append(f'<span class="chip{cls}"><b>{esc(k.replace("_", " "))}</b> {esc(val)}</span>')
    return f'<div class="meta">{"".join(chips)}</div>' if chips else ""


def source_footer(site, doc):
    p = doc.prov
    if not p:
        return ""
    s = site.sources.get(p.get("source"), {})
    where = f"{esc(s.get('label', p.get('source')))} / {esc(p.get('path'))}"
    if p.get("url"):
        where = f'<a href="{esc(safe_url(p["url"]) or "#")}">{where}</a>'
    upd = f" · last changed {esc(p['updated'])}" if p.get("updated") else ""
    dirty = " · uncommitted changes in source" if p.get("dirty") else ""
    return f"<span>Source: {where}{upd}{dirty}</span>"


def gap_link(site, from_out, g):
    d = site.by_rel.get(g["page"] or "")
    if not d:
        return ""
    link = f'<a href="{esc(rel_href(from_out, d.out))}">{esc(d.title)}</a>'
    if g["line"]:
        url = d.prov.get("url")
        line = f"line {g['line']}"
        if url and "#" not in url and "/blob/" in url:
            line = f'<a href="{esc(url)}#L{g["line"]}">{line}</a>'
        link += f' <span class="muted">{line}</span>'
    return link


def build_gaps_page(site, gaps_data, has_review):
    out = "_health/gaps.html"
    gaps = gaps_data.get("gaps", [])
    by = collections.Counter(g["severity"] for g in gaps)
    cards = "".join(f'<div class="stat sev-{s}"><b>{by.get(s, 0)}</b><span>{s}</span></div>' for s in SEVERITIES)
    review = (f'<p>The agent’s review of the content, beyond these automatic checks, is in the '
              f'<a href="review.html">gap review</a>.</p>') if has_review else \
        "<p class=\"muted\">No agent review yet. The skill writes one to review.md.</p>"
    rows = []
    for g in gaps:
        rows.append(f'<tr data-row data-severity="{g["severity"]}" data-category="{esc(g["category"])}">'
                    f'<td><span class="sev sev-{g["severity"]}">{g["severity"]}</span></td>'
                    f'<td><code>{esc(g["category"])}</code></td>'
                    f'<td><b>{esc(g["title"])}</b>{"<br><span class=muted>" + esc(g["detail"]) + "</span>" if g["detail"] else ""}</td>'
                    f'<td>{gap_link(site, out, g)}</td><td class="muted">{g["id"]}</td></tr>')
    body = (f'<div class="stats">{cards}</div>{review}'
            f'<div class="filterable" data-filters="severity,category"><div class="filters"></div>'
            f'<div class="table-wrap"><table><thead><tr><th>Severity</th><th>Check</th><th>Gap</th><th>Where</th>'
            f'<th>ID</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></div>'
            f'<p class="muted">Generated {esc(gaps_data.get("generated", ""))}. Accepted gaps are suppressed with '
            f'<code>ignore_gaps</code> in doc-site.json.</p>')
    return out, page_html(site, out, "Documentation gaps", body, kicker="Documentation health")


def build_ids_page(site):
    out = "_health/ids.html"
    rows = []
    for ident in sorted(set(site.defs) | set(site.refs), key=natural_key):
        d = site.defs.get(ident)
        t = site.idtype(ident).get("name", "")
        pages = site.refs.get(ident, {})
        others = len(set(pages) - ({d["doc"].rel} if d else set()))
        if d:
            href = rel_href(out, d["doc"].out) + (f"#{d['anchor']}" if d["anchor"] else "")
            where, status = f'<a href="{esc(href)}">{esc(d["doc"].title)}</a>', "defined"
        elif site.idtype(ident).get("url"):
            where, status = "external", "external"
        else:
            where, status = "<span class=muted>nowhere</span>", "undefined"
        rows.append(f'<tr data-row data-type="{esc(t)}" data-status="{status}"><td><b>{esc(ident)}</b></td>'
                    f'<td>{esc(d["title"] if d else "")}</td><td>{where}</td><td>{others}</td>'
                    f'<td><span class="sev sev-{"low" if status != "undefined" else "medium"}">{status}</span></td></tr>')
    body = ('<p>Every identifier the docs define or refer to. A reference anywhere in the docs links to the place it '
            'is defined.</p><div class="filterable" data-filters="type,status"><div class="filters"></div>'
            '<div class="table-wrap"><table><thead><tr><th>ID</th><th>Title</th><th>Defined in</th>'
            f'<th>Pages referring</th><th>Status</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></div>')
    return out, page_html(site, out, "Identifiers", body, kicker="Documentation health")


def build_sources_page(site):
    out = "_health/sources.html"
    parts = []
    for slug, s in site.sources.items():
        g = s.get("git") or {}
        repo = (f'<a href="{esc(g["web"])}">{esc(g["web"])}</a>' if safe_url(g.get("web"))
                else esc(s.get("path", "")))
        commit = f'{esc(g.get("branch", ""))} @ <code>{esc((g.get("commit") or "")[:12])}</code>' if g else "not a git repository"
        unsup = ("<p><b>Needs conversion to Markdown:</b> " + ", ".join(f"<code>{esc(u)}</code>" for u in s["unsupported"][:30])
                 + "</p>") if s.get("unsupported") else ""
        inv = site.inventory.get(slug)
        comp = ""
        if inv and inv["components"]:
            crow = "".join(f'<tr><td>{esc(c["name"])}</td><td><code>{esc(c["path"])}</code></td><td>{esc(", ".join(c["types"]))}</td>'
                           f'<td>{"✓" if c["readme"] else "<span class=bad>none</span>"}</td></tr>' for c in inv["components"])
            comp = ('<h3>Code components</h3><div class="table-wrap"><table><thead><tr><th>Name</th><th>Path</th>'
                    f'<th>Kind</th><th>README</th></tr></thead><tbody>{crow}</tbody></table></div>')
            if inv["apis"]:
                comp += "<p><b>API specs:</b> " + ", ".join(f"<code>{esc(a)}</code>" for a in inv["apis"]) + "</p>"
            if inv["ci"]:
                comp += f"<p><b>CI:</b> {len(inv['ci'])} pipeline file(s)</p>"
        err = f'<p class="bad">{esc(s["error"])}</p>' if s.get("error") else ""
        parts.append(f'<section class="card"><h2 id="{esc(slug)}">{esc(s["label"])}</h2><p class="muted">{esc(s["type"])} · '
                     f'{s.get("docs", 0)} docs · {s.get("assets", 0)} images · {commit}</p><p>{repo}</p>{err}{unsup}{comp}</section>')
    return out, page_html(site, out, "Sources", "".join(parts), kicker="Documentation health")


def find_home_doc(site):
    """The corpus page that "home" names, when it sits inside one of the sources."""
    cfg = site.cfg
    if not cfg.get("home"):
        return None
    home = (cfg["_dir"] / cfg["home"]).resolve()
    for slug, rec in site.sources.items():
        root = (cfg["_dir"] / rec["path"]).resolve()
        if home.is_relative_to(root):
            return site.by_rel.get(f"{slug}/{home.relative_to(root).as_posix()}")
    return None


def build_home(site, gaps_data):
    cfg = site.cfg
    out = "index.html"
    intro = ""
    if cfg.get("home"):
        p = (cfg["_dir"] / cfg["home"]).resolve()
        if p.exists():
            d = Doc("_home.md", read_text(p))
            intro = render_doc(site, d)[0]
    if not cfg.get("health", True):
        home_doc = find_home_doc(site)
        if home_doc:  # render the page where it lives, so its relative links work, and serve it at the root
            body = render_doc(site, home_doc)[0]
            page = page_html(site, home_doc.out, home_doc.title, body, page_class="home")
            base = posixpath.dirname(home_doc.out)
            page = page.replace("<head>\n", f'<head>\n<base href="{esc(base)}/">\n', 1) if base else page
            return out, page
        return out, page_html(site, out, cfg["title"], intro, page_class="home")
    by = collections.Counter(g["severity"] for g in gaps_data.get("gaps", []))
    stats = [("sources", len(site.sources)), ("pages", len([d for d in site.docs if not d.rel.startswith("_")])),
             ("identifiers", len(site.defs)), ("terms", len(site.terms))]
    cards = "".join(f'<div class="stat"><b>{n}</b><span>{lbl}</span></div>' for lbl, n in stats)
    cards += "".join(f'<a class="stat sev-{s}" href="_health/gaps.html"><b>{by.get(s, 0)}</b><span>{s} gaps</span></a>'
                     for s in SEVERITIES)
    src = "".join(f'<li><a href="_health/sources.html#{esc(k)}">{esc(v["label"])}</a> <span class="muted">{esc(v["type"])}, '
                  f'{v.get("docs", 0)} docs</span></li>' for k, v in site.sources.items())
    top = [g for g in gaps_data.get("gaps", []) if g["severity"] == "high"][:8]
    tops = "".join(f"<li><b>{esc(g['title'])}</b> {gap_link(site, out, g)}</li>" for g in top)
    body = (intro + f'<div class="stats">{cards}</div><h2 id="sources">Sources</h2><ul>{src}</ul>'
            + (f'<h2 id="top-gaps">Most important gaps</h2><ul>{tops}</ul><p><a href="_health/gaps.html">All gaps</a></p>'
               if tops else ""))
    return out, page_html(site, out, cfg["title"], body, kicker="Documentation", page_class="home")


def folder_label(name):
    """With "nav": "folders": 09-architecture-decisions reads as "9. Architecture decisions"."""
    m = re.match(r"(\d+)[-_ ](.+)", name)
    words = (m[2] if m else name).replace("-", " ").replace("_", " ").strip()
    words = words[:1].upper() + words[1:]
    return f"{int(m[1])}. {words}" if m else words


def section_title(doc):
    """With "nav": "folders", a page's kicker is its top folder under the source."""
    parts = doc.rel.split("/")
    return folder_label(parts[1]) if len(parts) > 2 else ""


def nav_tree(site, health):
    cfg = site.cfg
    folders = cfg.get("nav") == "folders"
    placed, nav = set(), [] if folders and cfg.get("home") else [{"t": "Home", "u": "index.html"}]
    docs = [d for d in site.docs if not d.rel.startswith("_")]
    for sec in cfg.get("sections") or []:
        items = [d for d in docs if d.rel not in placed and gmatch(d.rel, sec.get("match"))]
        placed.update(d.rel for d in items)
        if items:
            nav.append({"t": sec["title"], "c": [{"t": d.title, "u": d.out} for d in items]})
    for slug, s in site.sources.items():
        tree = {"_docs": [], "_dirs": {}}
        for d in docs:
            if d.rel in placed or not d.rel.startswith(slug + "/"):
                continue
            node = tree
            for part in d.rel.split("/")[1:-1]:
                node = node["_dirs"].setdefault(part, {"_docs": [], "_dirs": {}})
            node["_docs"].append(d)

        def conv(name, node):
            idx = next((d for d in node["_docs"] if d.is_index), None)
            kids = [{"t": d.title, "u": d.out} for d in node["_docs"] if d is not idx]
            kids += [conv(k, v) for k, v in sorted(node["_dirs"].items(), key=lambda kv: natural_key(kv[0]))]
            n = {"t": folder_label(name) if folders else name, "c": kids}
            if idx:
                n["u"] = idx.out
            return n

        if folders:  # the source's folders go straight into the menu, named by their index pages
            top = conv(s["label"], tree)
            nav += ([{"t": top.get("t"), "u": top["u"]}] if top.get("u") else []) + top["c"]
        elif tree["_docs"] or tree["_dirs"]:
            nav.append(conv(s["label"], tree))
    if health:
        nav.append({"t": "Documentation health", "c": health})
    return nav


def search_entries(doc, ctx, url=None):
    url = url or doc.out
    tops = [(lv, t, a, ln) for lv, t, a, ln in ctx.headings if ln is not None and lv == 2]
    bounds = [(None, "", 0)] + [(a, t, ln) for _, t, a, ln in tops] + [(None, None, len(doc.cf_lines))]
    out = []
    for k in range(len(bounds) - 1):
        a, t, start = bounds[k]
        text = plain(" ".join(doc.cf_lines[start:bounds[k + 1][2]]))[:3000]
        if text or k == 0:
            out.append([doc.title, t, url + (f"#{a}" if a else ""), text])
    return out


def cmd_build(cfg):
    extra = []
    if cfg["_review"].exists() and cfg.get("health", True):
        extra.append(Doc("_health/review.md", read_text(cfg["_review"])))
    site = Site(cfg, extra)
    gaps_data = json.loads(cfg["_gaps"].read_text(encoding="utf-8")) if cfg["_gaps"].exists() else {}
    out = cfg["_site"]
    shutil.rmtree(out, ignore_errors=True)
    (out / "assets").mkdir(parents=True)
    for name in ("site.css", "site.js"):
        shutil.copy2(SKILL_DIR / "assets" / name, out / "assets" / name)
    for f in site.files:
        dest = out / f
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cfg["_corpus"] / f, dest)
    search = []
    for d in site.docs:
        body, ctx = render_doc(site, d)
        back = sorted((site.by_rel[r] for r in site.inbound.get(d.rel, ()) if r in site.by_rel), key=lambda x: x.title)
        if back:
            body += ('<section class="backlinks"><h2 id="referenced-by">Referenced by</h2><ul>'
                     + "".join(f'<li><a href="{esc(rel_href(d.out, b.out))}">{esc(b.title)}</a></li>' for b in back[:60])
                     + "</ul></section>")
        kicker = esc(site.sources.get(d.prov.get("source"), {}).get("label", "")) if d.prov else "Documentation health"
        if cfg.get("nav") == "folders" and d.prov:
            kicker = esc(section_title(d))
        write(out / d.out, page_html(site, d.out, d.title, body, kicker=kicker, meta=meta_html(site, d),
                                     toc=toc_html(ctx.headings),
                                     footer="" if cfg.get("nav") == "folders" else source_footer(site, d)))
        search += search_entries(d, ctx)
    pages, health = [build_home(site, gaps_data)], []
    if cfg.get("health", True):
        health = [{"t": "Gaps", "u": "_health/gaps.html"}]
        if extra:
            health.append({"t": "Gap review", "u": "_health/review.html"})
        health += [{"t": "Identifiers", "u": "_health/ids.html"}, {"t": "Sources", "u": "_health/sources.html"}]
        pages += [build_gaps_page(site, gaps_data, bool(extra)), build_ids_page(site), build_sources_page(site)]
    for o, h in pages:
        write(out / o, h)
    write(out / "assets" / "nav.js", "window.DOCSITE_NAV = " + json.dumps(nav_tree(site, health)) + ";\n")
    write(out / "assets" / "terms.js", "window.DOCSITE_TERMS = " + json.dumps(site.terms) + ";\n")
    write(out / "assets" / "search.js", "window.DOCSITE_SEARCH = " + json.dumps(search) + ";\n")
    print(f"Built {len(site.docs) + len(pages)} pages into {out}")
    print(f"Open {out / 'index.html'}")


# ---------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "ingest", "gaps", "build", "all"])
    ap.add_argument("--config", default=None, help="default .doc-site/doc-site.json (.docsite/docsite.json, the name before 1.1.0, still read)")
    ap.add_argument("--source", action="append", help="init: a repo, folder, file or .zip export (repeatable)")
    ap.add_argument("--title", help="init: the site title")
    ap.add_argument("--force", action="store_true", help="init: overwrite an existing config")
    args = ap.parse_args(argv)
    if args.config is None:
        old = Path(".docsite/docsite.json")
        args.config = str(old) if old.exists() and not Path(".doc-site/doc-site.json").exists() else ".doc-site/doc-site.json"
    if args.command == "init":
        return cmd_init(args)
    cfg = load_config(args.config)
    if args.command in ("ingest", "all"):
        cmd_ingest(cfg)
    if args.command in ("gaps", "all"):
        cmd_gaps(cfg)
    if args.command in ("build", "all"):
        cmd_build(cfg)


if __name__ == "__main__":
    main()
