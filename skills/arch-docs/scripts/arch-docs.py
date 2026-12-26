"""Scaffold, check, repin and build an architecture docs repo laid out as the 12 arc42 sections.

Everything is driven by arch-docs.json at the docs repo root. Standard library only. Run with python3 -I.

  arch-docs.py init  [--dir D] --title T [--service ALIAS=PATH[=URL]]...
  arch-docs.py check [--dir D] [--docs-only]  structure, citations, links, IDs, secrets; exit 1 on a failure
  arch-docs.py pin   [--dir D]           set each service's pin to its ref (first time, or a deliberate jump)
  arch-docs.py repin [--dir D] [--write] move line citations from the pins to each ref, then update the pins
  arch-docs.py build [--dir D] [--doc-site PATH]  link the code citations, then build site/ with the doc-site skill
"""
import argparse, collections, json, os, re, shutil, subprocess, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
FOLDERS = {  # folder -> what it holds; the 12 arc42 sections in order (https://arc42.org)
    "01-introduction-and-goals": "Requirements overview, the top quality goals and the stakeholders",
    "02-architecture-constraints": "Technical, organizational and legal constraints, and conventions",
    "03-context-and-scope": "Business and technical context: users, external systems, data in and out",
    "04-solution-strategy": "The key technology and decomposition decisions, and how they meet the quality goals",
    "05-building-block-view": "Systems, services and modules, their interfaces, and what calls what",
    "06-runtime-view": "Key scenarios as sequence diagrams",
    "07-deployment-view": "Environments, infrastructure, and which building block runs where",
    "08-crosscutting-concepts": "Domain model, security, persistence, error handling, logging, operations",
    "09-architecture-decisions": "One numbered ADR per important decision",
    "10-quality-requirements": "Quality tree and measurable quality scenarios",
    "11-risks-and-technical-debt": "Known risks and technical debt with stable RISK IDs, severity, status and fix",
    "12-glossary": "Domain and technical terms",
}
ADRS, RISKS, GLOSSARY = "09-architecture-decisions", "11-risks-and-technical-debt", "12-glossary"
SECRETS = [r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"\bgh[pousr]_[A-Za-z0-9]{36}\b",
           r"\bxox[baprs]-[A-Za-z0-9-]{10,}", r"(?i)\b(?:password|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{8,}",
           r"\b\d{12}\b(?=.*\b(?:aws|account)\b)"]
WORKFLOW = """name: docs-check
on: pull_request
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # Docs only: structure, links, IDs, secrets. Code citations are checked locally,
      # with the service repos cloned: python3 -I arch-docs/scripts/arch-docs.py check
      - run: python3 -I arch-docs/scripts/arch-docs.py check --docs-only --dir .
"""
SKIP = {"site", ".arch-docs", "arch-docs", ".archdocs", "archdocs", ".git", "node_modules"}  # arch-docs: the skill vendored for CI
CONFIGS = ("arch-docs.json", "archdocs.json")  # archdocs.json: the name before 1.1.0, still read


def load(d):
    p = next((d / n for n in CONFIGS if (d / n).exists()), d / CONFIGS[0])
    if not p.exists():
        sys.exit(f"No {p}. Run: arch-docs.py init --dir {d} --title ...")
    c = json.loads(p.read_text())
    c.setdefault("folders", list(FOLDERS))
    c.setdefault("ids", [{"name": "ADR", "pattern": r"ADR-\d{4}"}, {"name": "Risk", "pattern": r"RISK-\d{2,3}"}])
    c["_svc"] = {s["alias"]: s for s in c.get("services", [])}
    c["_dir"] = d
    c["_cfg"] = p
    return c


def save(c):
    out = {k: v for k, v in c.items() if not k.startswith("_")}
    c["_cfg"].write_text(json.dumps(out, indent=2) + "\n")


def repo(c, a):
    return (c["_dir"] / c["_svc"][a]["path"]).resolve()


def git(c, a, *args):
    r = subprocess.run(["git", "-C", str(repo(c, a)), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def cite_re(c):
    """ALIAS:path:12-14,20 anywhere, or `ALIAS:path symbol` inside a code span."""
    al = "|".join(sorted(map(re.escape, c["_svc"]), key=len, reverse=True)) or r"(?!x)x"
    path = r"([\w./\[\]()@+-]+\.\w+)"
    return (re.compile(rf"(?<![\w-])({al}):{path}:(\d+(?:-\d+)?(?:, ?\d+(?:-\d+)?)*)\b"),
            re.compile(rf"`({al}):{path}(?: ([\w.$]+))?`"))


def pages(c):
    for f in sorted(c["_dir"].rglob("*.md")):
        if not SKIP & set(f.relative_to(c["_dir"]).parts):
            yield f


_cache = {}


def show(c, a, path, sha=None):
    k = (a, sha or c["_svc"][a].get("pin"), path)
    if k not in _cache:
        t = git(c, a, "show", f"{k[1]}:{path}") if k[1] else None
        _cache[k] = t.split("\n") if t is not None else None
    return _cache[k]


# ---------------------------------------------------------------- init

def cmd_init(a):
    d = a.dir
    for n in CONFIGS:
        if (d / n).exists():
            sys.exit(f"{d / n} exists; edit it instead.")
    svcs = []
    for s in a.service or []:
        alias, path, *url = s.split("=", 2)
        svcs.append({"alias": alias, "path": os.path.relpath(Path(path).resolve(), d.resolve()),
                     "url": url[0] if url else "", "ref": "origin/main", "pin": ""})
    cfg = json.loads((SKILL / "assets/arch-docs.example.json").read_text())
    cfg.update(title=a.title, services=svcs, sources=[])
    d.mkdir(parents=True, exist_ok=True)
    (d / "arch-docs.json").write_text(json.dumps(cfg, indent=2) + "\n")
    for f, holds in FOLDERS.items():
        (d / f).mkdir(exist_ok=True)
        idx = d / f / "index.md"
        if not idx.exists():
            head = f.split("-", 1)[1].replace("-", " ").capitalize()
            body = {RISKS: "| ID | Risk or debt | Severity | Status | Fix | Evidence |\n|---|---|---|---|---|---|\n",
                    GLOSSARY: "| Term | Meaning |\n|---|---|\n"}.get(f, "Empty because: not written yet.\n")
            idx.write_text(f"# {head}\n\n{holds}.\n\n{body}")
    if not (d / "README.md").exists():
        (d / "README.md").write_text(f"# {a.title}\n\nArchitecture docs (arc42). Config: `arch-docs.json`. "
                                     "Check: `python3 -I arch-docs/scripts/arch-docs.py check`.\n")
    if not (d / "arch-docs").exists() and not (d / "archdocs").exists():  # the skill travels with the repo, so CI and teammates need nothing installed
        shutil.copytree(SKILL, d / "arch-docs", ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
    wf = d / ".github/workflows/docs-check.yml"
    if not wf.exists():
        wf.parent.mkdir(parents=True, exist_ok=True)
        wf.write_text(WORKFLOW)
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text("site/\n.arch-docs/\n*.zip\n")
    print(f"Scaffolded {d} with {len(FOLDERS)} folders and {len(svcs)} service(s). Next: arch-docs.py pin")


# ---------------------------------------------------------------- pin / repin

def cmd_pin(a):
    c = load(a.dir)
    for al, s in c["_svc"].items():
        sha = (git(c, al, "rev-parse", s.get("ref", "origin/main")) or "").strip()
        print(f"{al:<20} {sha or 'NOT FOUND: clone it or fix path/ref'}")
        if sha:
            s["pin"] = sha
    save(c)


def line_map(c, al, old, new, path):
    """(new path or None if deleted, f(old line) -> new line or None if the line changed)."""
    if (al, old, new) not in _cache:  # renames need the whole diff, not one path
        _cache[al, old, new] = git(c, al, "diff", "-M", "--name-status", old, new) or ""
    newp = path
    for l in _cache[al, old, new].splitlines():
        p = l.split("\t")
        if p[1] == path:
            newp = p[2] if p[0].startswith("R") else None if p[0] == "D" else path
    hunks = [(int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1)) for m in re.finditer(
        r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", git(c, al, "diff", "-U0", old, new, "--", path, newp or path) or "",
        re.M)] if newp else []

    def f(n):
        shift = 0
        for os_, oc, ns, nc in hunks:
            if oc == 0:  # pure insertion after line os_
                if n > os_:
                    shift = ns + nc - os_ - 1
            elif os_ <= n < os_ + oc:
                return None
            elif n >= os_ + oc:
                shift = ns + nc - os_ - oc
        return n + shift
    return newp, f


def cmd_repin(a):
    c = load(a.dir)
    lines_re, span_re = cite_re(c)
    new = {al: (git(c, al, "rev-parse", s.get("ref", "origin/main")) or "").strip() for al, s in c["_svc"].items()}
    maps, stats, issues = {}, collections.Counter(), []

    def mapper(al, path):
        if (al, path) not in maps:
            maps[al, path] = line_map(c, al, c["_svc"][al]["pin"], new[al], path)
        return maps[al, path]

    def fix_lines(m, fn):
        al, path, spec = m.groups()
        old = show(c, al, path)
        newp, f = mapper(al, path)
        if old is None or newp is None:
            issues.append((fn, m[0], "missing at old pin" if old is None else "file deleted")); return m[0]
        nl = show(c, al, newp, new[al]) or []
        out = []
        for part in re.split(r", ?", spec):
            s, _, e = part.partition("-")
            s, e = int(s), int(e) if e else None
            ns = f(s)
            if ns is None:  # line itself changed: nearest line with the same text
                t = old[s - 1].strip() if s <= len(old) else ""
                hits = [i + 1 for i, l in enumerate(nl) if t and l.strip() == t]
                if not hits:
                    issues.append((fn, m[0], "cited line changed; re-read and fix by hand")); return m[0]
                ns = min(hits, key=lambda h: abs(h - s))
            ne = (f(e) or ns + e - s) if e else None
            out.append(f"{ns}-{max(ne, ns)}" if e and ne != ns else str(ns))
            stats["moved" if ns != s else "same"] += 1
        return f"{al}:{newp}:{','.join(out)}"

    def fix_span(m, fn):
        al, path, sym = m.groups()
        newp, _ = mapper(al, path)
        if newp is None:
            issues.append((fn, m[0], "file deleted")); return m[0]
        if sym and sym.split(".")[-1] not in "\n".join(show(c, al, newp, new[al]) or []):
            issues.append((fn, m[0], "symbol gone"))
        return f"`{al}:{newp}{' ' + sym if sym else ''}`"

    for fp in pages(c):
        t = fp.read_text()
        n = span_re.sub(lambda m: fix_span(m, fp), lines_re.sub(lambda m: fix_lines(m, fp), t))
        if n != t and a.write:
            fp.write_text(n)
    print(dict(stats), f"{len(issues)} issue(s)")
    for i in issues:
        print(*i, sep="  ")
    if a.write:
        for al, sha in new.items():
            if sha:
                c["_svc"][al]["pin"] = sha
        save(c)
        print("Pins updated." if not issues else "Pins updated. Fix the issues above before merging.")


# ---------------------------------------------------------------- check

def cmd_check(a):
    c = load(a.dir)
    d = c["_dir"]
    lines_re, span_re = cite_re(c)
    bad = []
    for f in c["folders"]:
        p = d / f
        if not (p.is_dir() and any(p.glob("*.md"))) and not p.with_suffix(".md").exists():
            bad.append(("structure", f, "required folder missing or has no page"))
    code = not a.docs_only  # docs-only: CI without the service repos
    for al, s in c["_svc"].items():
        if code and not s.get("pin"):
            bad.append(("pins", al, "no pin; run arch-docs.py pin"))
    ids = [re.compile(rf"^\|\s*({i['pattern']})\s*\|") for i in c["ids"] if not i.get("url")]
    defined = collections.defaultdict(list)
    secrets = [re.compile(p) for p in SECRETS + c.get("secret_patterns", [])]
    for fp in pages(c):
        rel = fp.relative_to(d).as_posix()
        text = fp.read_text()
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        for m in lines_re.finditer(text) if code else ():
            src = show(c, m[1], m[2])
            if src is None:
                bad.append(("citation", rel, f"{m[0]}: file not at pin")); continue
            for part in re.split(r", ?", m[3]):
                s, _, e = part.partition("-")
                s, e = int(s), int(e or s)
                if e < s or e > len(src) or not src[s - 1].strip() or not src[e - 1].strip():
                    bad.append(("citation", rel, f"{m[0]}: range reversed, past end or on a blank line"))
        for m in span_re.finditer(text) if code else ():
            src = show(c, m[1], m[2])
            if src is None:
                bad.append(("citation", rel, f"{m[0]}: file not at pin"))
            elif m[3] and m[3].split(".")[-1] not in "\n".join(src):
                bad.append(("citation", rel, f"{m[0]}: symbol not in file"))
        for m in re.finditer(r"\]\(([^)\s#]+)(?:#[^)]*)?\)", prose):
            t = m[1]
            if not re.match(r"^[a-z]+:", t) and not (fp.parent / t).resolve().exists():
                bad.append(("link", rel, f"{t}: not found"))
        if rel.startswith(ADRS + "/"):
            mm = re.match(r"(\d{4})-", fp.name)
            if mm:
                defined[f"ADR-{mm[1]}"].append(rel)
        for line in text.splitlines():
            for r in ids:
                mm = r.match(line)
                if mm and not mm[1].startswith("ADR-"):
                    defined[mm[1]].append(rel)
        for r in secrets:
            for mm in r.finditer(text):
                bad.append(("secret", rel, f"line {text[:mm.start()].count(chr(10)) + 1} matches {r.pattern[:30]}"))
    bad += [("id", ", ".join(w), f"{k} defined {len(w)} times") for k, w in defined.items() if len(w) > 1]
    retired = set(c.get("retired_ids", []))
    bad += [("id", ", ".join(defined[k]), f"{k} is retired and must not be reused") for k in retired & set(defined)]
    for b in bad:
        print(*b, sep="  ")
    print(f"{len(bad)} failure(s)")
    sys.exit(1 if bad else 0)


# ---------------------------------------------------------------- build

def cmd_build(a):
    c = load(a.dir)
    d = c["_dir"]
    lines_re, span_re = cite_re(c)
    ws = d / ".arch-docs"
    stage = ws / "staged"
    shutil.rmtree(stage, ignore_errors=True)

    def url(al, path, frag=""):
        s = c["_svc"][al]
        if not s.get("url") or not s.get("pin"):
            return None
        web = s["url"].rstrip("/")
        sep = "/-/blob/" if "gitlab" in web else "/src/" if "bitbucket" in web else "/blob/"
        return f"{web}{sep}{s['pin']}/{path}{frag}".replace("(", "%28").replace(")", "%29")

    def lines_frag(al, a, b):  # each host spells a line range differently
        web = c["_svc"][al].get("url") or ""
        if "bitbucket" in web:
            return f"#lines-{a}" + (f":{b}" if b else "")
        return f"#L{a}" + ((f"-{b}" if "gitlab" in web else f"-L{b}") if b else "")

    def link_lines(m):
        first = re.match(r"(\d+)(?:-(\d+))?", m[3])
        u = url(m[1], m[2], lines_frag(m[1], first[1], first[2]))
        return f"[`{m[0]}`]({u})" if u else f"`{m[0]}`"

    def link_span(m):
        u = url(m[1], m[2])
        return f"[{m[0]}]({u})" if u else m[0]

    for fp in pages(c):
        rel = fp.relative_to(d)
        if rel.as_posix() == "README.md":  # the repo's own readme, not a page
            continue
        parts = re.split(r"(```.*?```)", fp.read_text(), flags=re.S)
        unquote = lambda p: re.sub(rf"`({lines_re.pattern})`", r"\1", p)  # link_lines adds its own backticks
        out = "".join(p if p.startswith("```") else lines_re.sub(link_lines, span_re.sub(link_span, unquote(p)))
                      for p in parts)
        dst = stage / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(out)
    for fp in d.rglob("*"):  # images, OpenAPI files and the like
        rel = fp.relative_to(d)
        if fp.is_file() and fp.suffix not in (".md", ".zip") and not SKIP & set(rel.parts) and rel.name not in CONFIGS:
            (stage / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fp, stage / rel)
    skills = Path(__file__).parents[2]
    script = a.doc_site or next((p for p in (skills / "doc-site/scripts/doc-site.py", skills / "docsite/scripts/docsite.py")
                                 if p.exists()), skills / "doc-site/scripts/doc-site.py")
    if not Path(script).exists():
        sys.exit(f"Staged the linked pages in {stage}, but the doc-site skill was not found at {script}.\n"
                 "doc-site builds the site. Install it next to arch-docs, or pass --doc-site PATH/TO/doc-site.py.")
    pins = " · ".join(f"{al} {sv['pin'][:9]}" for al, sv in c["_svc"].items() if sv.get("pin"))
    home = stage / "01-introduction-and-goals" / "index.md"
    site_cfg = {
        "title": c.get("title", "Architecture"),
        "home": home.relative_to(ws).as_posix() if home.exists() else None,
        "sources": [{"path": "staged", "label": "docs", "type": "docs", "git_dates": False}],
        "ids": c["ids"],
        "nav": "folders", "health": False, "mermaid": True, "footer": pins,
        "kinds": {}, "expect": [], "orphans": False,
    }
    (ws / "doc-site.json").write_text(json.dumps(site_cfg, indent=2) + "\n")
    for step in ("ingest", "build"):
        r = subprocess.run([sys.executable, "-I", str(script), step, "--config", str(ws / "doc-site.json")],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"doc-site {step} failed:\n{r.stdout}{r.stderr}")
    shutil.rmtree(d / "site", ignore_errors=True)
    shutil.move(str(ws / "site"), str(d / "site"))
    n = sum(1 for _ in (d / "site").rglob("*.html"))
    print(f"Built {n} pages with doc-site.")
    print(f"Site: {d / 'site/index.html'}. Publish target: {c.get('publish', {}).get('target', 'not set')} (ask first).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "check", "pin", "repin", "build"])
    ap.add_argument("--dir", type=Path, default=Path("."))
    ap.add_argument("--title")
    ap.add_argument("--service", action="append", help="init: ALIAS=PATH[=URL], repeatable")
    ap.add_argument("--write", action="store_true", help="repin: apply the changes")
    ap.add_argument("--doc-site", "--docsite", dest="doc_site", type=Path, help="build: path to doc-site.py (default: the doc-site skill next to this one)")
    ap.add_argument("--docs-only", action="store_true",
                    help="check: skip pins and code citations, so it runs without the service repos (CI)")
    a = ap.parse_args()
    a.dir = a.dir.resolve()
    if a.command == "init" and not a.title:
        ap.error("init needs --title")
    {"init": cmd_init, "check": cmd_check, "pin": cmd_pin, "repin": cmd_repin, "build": cmd_build}[a.command](a)


if __name__ == "__main__":
    main()
