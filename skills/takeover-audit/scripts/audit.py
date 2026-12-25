#!/usr/bin/env python3
"""takeover-audit: measure a codebase you are taking over, then check the report written from it.

Standard library only. Reads local files and the local git history; never uses the network.

  audit.py scan  --repo R [--out D] [--months N]   measure R and write D/facts.json and D/facts.md
  audit.py check --repo R [--out D]                check D/report.md: sections, risk rows, citations

D defaults to R/.takeover. Run with python3 -I.
"""
import argparse, collections, datetime as dt, json, os, re, subprocess, sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".next", ".nuxt", "out", "target", "coverage",
             "__pycache__", ".venv", "venv", "env", ".tox", ".mypy_cache", ".pytest_cache", ".turbo", ".cache",
             "bower_components", ".gradle", ".idea", ".vscode", ".takeover", "Pods", "DerivedData"}
LANG = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
        ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go", ".rb": "Ruby", ".java": "Java", ".kt": "Kotlin",
        ".swift": "Swift", ".rs": "Rust", ".php": "PHP", ".cs": "C#", ".c": "C", ".h": "C", ".cpp": "C++",
        ".hpp": "C++", ".scala": "Scala", ".ex": "Elixir", ".exs": "Elixir", ".dart": "Dart", ".vue": "Vue",
        ".svelte": "Svelte", ".sql": "SQL", ".sh": "Shell", ".css": "CSS", ".scss": "CSS", ".html": "HTML"}
GENERATED = re.compile(r"(\.min\.(js|css)$|\.map$|(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|"
                       r"Cargo\.lock|go\.sum|composer\.lock|Gemfile\.lock)$|\.generated\.|(^|/)(__)?generated(__)?/|_pb2\.py$|\.pb\.go$)")
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|playwright)/|(_test\.(go|py|rb|exs)$)|"
                       r"(\.(test|spec)\.[jt]sx?$)|(^|/)test_[^/]+\.py$|(Test|Tests|Spec)\.(java|kt|cs|swift|scala)$")
SECRET_RES = [
    ("AWS access key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Private key", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe live key", re.compile(r"\b(sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Hard-coded secret", re.compile(r"(?i)\b(api[_-]?key|secret|passw(or)?d|token)\b\s*[:=]\s*['\"]([^'\"\s$<{]{12,})['\"]")),
]
DOTTED = re.compile(r"^[\w-]+(\.[\w-]+)+$|^/|^https?:")  # i18n keys, paths and URLs, not secrets
PLACEHOLDER = re.compile(r"(?i)(example|changeme|your[_-]|xxx|dummy|test|sample|placeholder|<|\*\*\*)")
MARKERS = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
UNPINNED = re.compile(r"^(\*|latest|x|>=?.*|\^.*|~.*|.*\.x)$")
SEVERITIES = {"High", "Medium", "Low"}
SECTIONS = ["Summary", "Risk register", "First 30 days", "Questions for the previous team", "What was not checked"]
CITE = re.compile(r"`([\w./@+()\[\]-][\w./@+()\[\]\- ]*?)(?::(\d+)(?:-(\d+))?)?`")  # Next.js paths use () and []


def plausible(m, rel):
    """A hard-coded value that looks like a real credential, not a placeholder, an i18n key or a test fixture."""
    v = m.group(m.lastindex)
    return not (PLACEHOLDER.search(v) or TEST_FILE.search(rel) or DOTTED.search(v)
                or not (re.search(r"\d", v) and re.search(r"[A-Za-z]", v)))


def exposed_values(repo, hit):
    """Re-read a flagged line and return the matched value, for comparison only; it is never stored or printed."""
    lines = (read(repo / hit["path"]) or "").splitlines()
    if not 0 < hit["line"] <= len(lines):
        return []
    found = []
    for kind, rx in SECRET_RES:
        m = rx.search(lines[hit["line"] - 1])
        if m and kind == hit["kind"]:
            found.append(m.group(m.lastindex) if kind == "Hard-coded secret" else m.group(0))
    return found


def files(repo):
    for root, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for n in sorted(names):
            p = Path(root, n)
            if p.is_symlink() or not p.is_file():
                continue
            yield p, p.relative_to(repo).as_posix()


def read(p, limit=2_000_000):
    try:
        if p.stat().st_size > limit:
            return None
        data = p.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None
    return data.decode("utf-8", errors="replace")


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


# ---------------------------------------------------------------- scan

def scan_files(repo):
    langs, loc = collections.Counter(), {}
    tests, sources, markers, exposures, big, env_files = [], [], collections.Counter(), [], [], []
    texts = {}
    for p, rel in files(repo):
        size = p.stat().st_size
        if size > 1_000_000 and not GENERATED.search(rel):
            big.append({"path": rel, "mb": round(size / 1e6, 1)})
        if re.search(r"(^|/)\.env(\.[\w-]+)?$", rel) and not re.search(r"\.(example|sample|template|dist)$", rel):
            env_files.append(rel)
        ext = p.suffix.lower()
        text = read(p)
        if text is None:
            continue
        texts[rel] = text
        lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
        if ext in LANG and not GENERATED.search(rel):
            langs[LANG[ext]] += lines
            loc[rel] = lines
            (tests if TEST_FILE.search(rel) else sources).append(rel)
        for i, ln in enumerate(text.splitlines(), 1):
            if ext in LANG and MARKERS.search(ln):
                markers[rel] += 1
            if len(ln) > 2000:
                continue
            for kind, rx in SECRET_RES:
                m = rx.search(ln)
                if not m:
                    continue
                if kind == "Hard-coded secret" and not plausible(m, rel):
                    continue
                exposures.append({"kind": kind, "path": rel, "line": i})  # never any part of the value
                break
    return texts, {
        "languages": [{"language": k, "lines": v} for k, v in langs.most_common()],
        "source_files": len(sources), "test_files": len(tests),
        "source_lines": sum(loc[r] for r in sources), "test_lines": sum(loc[r] for r in tests),
        "markers": [{"path": k, "count": v} for k, v in markers.most_common(10)],
        "marker_total": sum(markers.values()),
        "exposures": exposures[:50], "exposure_count": len(exposures),
        "large_files": sorted(big, key=lambda b: -b["mb"])[:10],
        "env_files": env_files,
    }, loc


def deps_npm(rel, text):
    try:
        pkg = json.loads(text)
    except ValueError:
        return None
    out = {"manifest": rel, "ecosystem": "npm", "runtime": (pkg.get("engines") or {}).get("node"),
           "scripts": sorted((pkg.get("scripts") or {}).keys())}
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    out["count"] = len(deps)
    out["unpinned"] = sorted(n for n, v in deps.items() if isinstance(v, str) and UNPINNED.match(v.strip()))
    out["direct_from_git"] = sorted(n for n, v in deps.items() if isinstance(v, str) and re.match(r"(git|github:|https?:)", v))
    return out


def deps_py(rel, text):
    names, loose = [], []
    if rel.endswith(".txt"):
        for ln in text.splitlines():
            ln = ln.split("#")[0].strip()
            if not ln or ln.startswith(("-", "git+")):
                continue
            n = re.split(r"[<>=!~\[; ]", ln, maxsplit=1)[0]
            names.append(n)
            if "==" not in ln:
                loose.append(n)
        return {"manifest": rel, "ecosystem": "pip", "count": len(names), "unpinned": sorted(loose)}
    m = re.search(r"(?ms)^dependencies\s*=\s*\[(.*?)\]", text)
    if m:
        for d in re.findall(r"['\"]([^'\"]+)['\"]", m[1]):
            n = re.split(r"[<>=!~\[; ]", d, maxsplit=1)[0]
            names.append(n)
            if "==" not in d:
                loose.append(n)
    rp = re.search(r"requires-python\s*=\s*['\"]([^'\"]+)", text)
    return {"manifest": rel, "ecosystem": "python", "count": len(names), "unpinned": sorted(loose),
            "runtime": rp[1] if rp else None}


def deps_go(rel, text):
    req = re.findall(r"^\s*([\w./-]+\.[\w./-]+)\s+v[\w.+-]+", text, re.M)
    gv = re.search(r"^go\s+([\d.]+)", text, re.M)
    return {"manifest": rel, "ecosystem": "go", "count": len(set(req)), "unpinned": [], "runtime": gv[1] if gv else None}


def scan_manifests(repo, texts):
    out = []
    for rel, text in texts.items():
        name = rel.rsplit("/", 1)[-1]
        d = None
        if name == "package.json":
            d = deps_npm(rel, text)
        elif name in ("requirements.txt", "pyproject.toml") or re.fullmatch(r"requirements[-\w]*\.txt", name):
            d = deps_py(rel, text)
        elif name == "go.mod":
            d = deps_go(rel, text)
        elif name in ("Gemfile", "Cargo.toml", "composer.json", "pom.xml", "build.gradle", "build.gradle.kts"):
            d = {"manifest": rel, "ecosystem": name, "count": None, "unpinned": []}
        if d:
            folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
            lock_names = {"npm": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"),
                          "python": ("poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock"), "go": ("go.sum",)}
            locks = lock_names.get(d["ecosystem"])
            if locks:  # next to the manifest, or at the root of a workspace
                d["lockfile"] = any((repo / folder / l).exists() or (repo / l).exists() for l in locks)
            out.append(d)
    return sorted(out, key=lambda d: (d["manifest"].count("/"), d["manifest"]))[:40]


def scan_ci_docs(repo, texts):
    ci = []
    for rel, text in texts.items():
        if re.match(r"\.github/workflows/[^/]+\.ya?ml$", rel) or rel in (".gitlab-ci.yml", "Jenkinsfile",
                                                                          "azure-pipelines.yml", "bitbucket-pipelines.yml",
                                                                          ".circleci/config.yml"):
            low = text.lower()
            ci.append({"path": rel, "tests": bool(re.search(r"\b(test|pytest|jest|vitest|go test|rspec|mocha)\b", low)),
                       "lint": bool(re.search(r"\b(lint|eslint|ruff|flake8|golangci|rubocop|prettier|tsc)\b", low)),
                       "deploy": bool(re.search(r"\b(deploy|release|publish|helm|terraform apply|kubectl)\b", low))})
    names = {}
    for r in sorted(texts, key=lambda r: (r.count("/"), r), reverse=True):  # the shallowest path wins
        names[r.rsplit("/", 1)[-1].lower()] = r
    has = lambda *ns: next((names[n] for n in ns if n in names), None)
    docs = {"readme": has("readme.md", "readme.rst", "readme.txt", "readme"),
            "contributing": has("contributing.md"), "license": has("license", "license.md", "license.txt", "copying"),
            "env_example": next((r for r in texts if re.search(r"\.env\.(example|sample|template)$", r)), None),
            "architecture": next((r for r in texts if re.search(r"(?i)(^|/)(architecture|adr|decisions)(/|\.md$)", r)), None),
            "agents": has("agents.md", "claude.md"),
            "docker": has("dockerfile", "docker-compose.yml", "compose.yaml", "docker-compose.yaml")}
    lic = None
    if docs["license"]:
        t = texts[docs["license"]][:3000].lower()
        for key, nm in (("mit license", "MIT"), ("apache license", "Apache-2.0"), ("gnu affero", "AGPL"),
                        ("gnu lesser", "LGPL"), ("gnu general public", "GPL"), ("mozilla public", "MPL-2.0"),
                        ("bsd", "BSD")):
            if key in t:
                lic = nm
                break
    docs["license_kind"] = lic or ("unknown" if docs["license"] else None)
    readme_lines = texts[docs["readme"]].count("\n") if docs["readme"] else 0
    docs["readme_lines"] = readme_lines
    return ci, docs


def scan_git(repo, months, loc):
    if not git(repo, "rev-parse", "--git-dir"):
        return {"available": False}
    shallow = git(repo, "rev-parse", "--is-shallow-repository").strip() == "true"
    since = (dt.date.today() - dt.timedelta(days=int(months * 30.5))).isoformat()
    log = git(repo, "log", f"--since={since}", "--no-merges", "--format=@@%H%x09%ae%x09%ad", "--date=short",
              "--name-only")
    commits, file_commits, file_authors, area_authors = 0, collections.Counter(), collections.defaultdict(set), \
        collections.defaultdict(collections.Counter)
    author, touched = None, set()

    def area_of(f):
        parts = f.split("/")[:-1]
        return "/".join(parts[:2]) if parts else "(root)"

    def close():
        for ar in touched:
            area_authors[ar][author] += 1
        touched.clear()

    for ln in log.splitlines():
        if ln.startswith("@@"):
            close()
            commits += 1
            author = ln.split("\t")[1].lower()
            continue
        if ln.strip():
            f = ln.strip()
            file_commits[f] += 1
            file_authors[f].add(author)
            touched.add(area_of(f))
    close()
    first = git(repo, "log", "--reverse", "--format=%ad", "--date=short").split("\n", 1)[0].strip()
    last = git(repo, "log", "-1", "--format=%ad", "--date=short").strip()
    all_authors = set(git(repo, "log", f"--since={since}", "--no-merges", "--format=%ae").lower().split())
    hot = [{"path": f, "commits": n, "lines": loc.get(f, 0), "authors": len(file_authors[f])}
           for f, n in file_commits.items() if f in loc]
    hot.sort(key=lambda h: -(h["commits"] * max(h["lines"], 1) ** 0.5))
    areas = []
    for area, c in area_authors.items():
        total = sum(c.values())
        areas.append({"area": area, "commits": total, "authors": len(c),
                      "top_author_share": round(100 * c.most_common(1)[0][1] / total)})
    areas.sort(key=lambda a: -a["commits"])
    return {"available": True, "shallow": shallow, "window_months": months, "since": since,
            "first_commit": first or None, "last_commit": last or None, "commits_in_window": commits,
            "authors_in_window": len(all_authors), "hotspots": hot[:10],
            "areas": areas[:12], "single_owner_areas": [a["area"] for a in areas
                                                        if a["commits"] >= 10 and a["top_author_share"] >= 80]}


def facts_md(f):
    L = [f"# Facts: {f['repo']}", "", f"Measured {f['scanned']} by takeover-audit. Every number below comes from the "
         "files and the git history; nothing is estimated.", ""]
    langs = ", ".join(f"{x['language']} {x['lines']:,}" for x in f["files"]["languages"][:6]) or "none found"
    fl = f["files"]
    ratio = f"{fl['test_lines'] / fl['source_lines']:.2f}" if fl["source_lines"] else "n/a"
    L += ["## Size", "", f"- Lines by language: {langs}",
          f"- Source files {fl['source_files']}, test files {fl['test_files']}, test-to-source line ratio {ratio}",
          f"- TODO/FIXME/HACK markers: {fl['marker_total']}", ""]
    L += ["## Dependencies", ""]
    for d in f["dependencies"]:
        bits = [f"{d['count']} deps" if d.get("count") is not None else "not parsed"]
        if d.get("lockfile") is False:
            bits.append("NO lockfile" + (f", {len(d['unpinned'])} unpinned" if d.get("unpinned") else ""))
        elif d.get("lockfile"):
            bits.append("lockfile pins " + (f"{len(d['unpinned'])} version ranges" if d.get("unpinned") else "all versions"))
        elif d.get("unpinned"):
            bits.append(f"{len(d['unpinned'])} unpinned")
        if d.get("runtime"):
            bits.append(f"runtime {d['runtime']}")
        L.append(f"- `{d['manifest']}` ({d['ecosystem']}): " + ", ".join(bits))
    if not f["dependencies"]:
        L.append("- No manifests found")
    L += ["", "## CI and docs", ""]
    for c in f["ci"]:
        L.append(f"- `{c['path']}`: tests {'yes' if c['tests'] else 'no'}, lint {'yes' if c['lint'] else 'no'}, "
                 f"deploy {'yes' if c['deploy'] else 'no'}")
    if not f["ci"]:
        L.append("- No CI configuration found")
    d = f["docs"]
    L.append("- " + ", ".join(f"{k} {'`' + v + '`' if isinstance(v, str) else 'missing'}"
                              for k, v in d.items() if k not in ("license_kind", "readme_lines")))
    L.append(f"- License kind: {d['license_kind'] or 'none'}; README lines: {d['readme_lines']}")
    L += ["", "## Secrets", ""]
    L += [f"- {s['kind']} at `{s['path']}:{s['line']}`" for s in fl["exposures"]] or ["- None matched"]
    if fl["env_files"]:
        L.append("- Committed env files: " + ", ".join(f"`{e}`" for e in fl["env_files"]))
    g = f["git"]
    L += ["", "## History", ""]
    if not g["available"]:
        L.append("- Not a git repository")
    else:
        L += [f"- First commit {g['first_commit']}, last commit {g['last_commit']}" +
              (" (shallow clone: first commit is the clone's, not the project's)" if g["shallow"] else ""),
              f"- Last {g['window_months']} months: {g['commits_in_window']} commits by {g['authors_in_window']} authors",
              "", "Hotspots (changed often and large):", ""]
        L += [f"- `{h['path']}`: {h['commits']} commits, {h['lines']} lines, {h['authors']} authors" for h in g["hotspots"]]
        L += ["", "Areas (folder, share of commits by its most active author):", ""]
        L += [f"- `{a['area']}`: {a['commits']} commits, {a['authors']} authors, top author {a['top_author_share']}%"
              for a in g["areas"]]
    return "\n".join(L) + "\n"


def cmd_scan(a):
    repo = a.repo.resolve()
    texts, file_facts, loc = scan_files(repo)
    ci, docs = scan_ci_docs(repo, texts)
    facts = {"repo": repo.name, "head": git(repo, "rev-parse", "HEAD").strip() or None,
             "scanned": dt.date.today().isoformat(), "files": file_facts, "dependencies": scan_manifests(repo, texts),
             "ci": ci, "docs": docs, "git": scan_git(repo, a.months, loc)}
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(facts, indent=1) + "\n")
    (out / "facts.md").write_text(facts_md(facts))
    gi = out / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n")  # the audit stays out of the repo it audits
    print(f"Wrote {out / 'facts.md'} and facts.json")
    print(f"  {file_facts['source_files']} source files, {file_facts['test_files']} test files, "
          f"{len(facts['dependencies'])} manifests, {file_facts['exposure_count']} possible exposed credentials")


# ---------------------------------------------------------------- check

def sections(text):
    out, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"##\s+(.+?)\s*$", ln)
        if m:
            cur = m[1]
            out[cur] = []
        elif cur:
            out[cur].append(ln)
    return out


def split_row(ln):
    return [c.strip() for c in ln.strip().strip("|").split("|")]


def cmd_check(a):
    repo, out = a.repo.resolve(), a.out.resolve()
    rp = out / "report.md"
    if not rp.exists():
        sys.exit(f"No report at {rp}. Write it from facts.md with the template in references/report.md.")
    text = rp.read_text()
    errs, warns = [], []
    secs = sections(text)
    for s in SECTIONS:
        if s not in secs:
            errs.append(f"missing section: ## {s}")
    rows = [split_row(l) for l in secs.get("Risk register", []) if l.strip().startswith("|")]
    rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    if rows:
        head = [h.lower() for h in rows[0]]
        need = ["id", "risk", "severity", "evidence", "first step"]
        if head[:5] != need:
            errs.append(f"risk register columns must start {' | '.join(n.title() if n != 'id' else 'ID' for n in need)}")
        seen = set()
        for r in rows[1:]:
            rid = r[0] if r else ""
            if not re.fullmatch(r"R-\d{2}", rid):
                errs.append(f"risk row {rid!r}: ID must look like R-01")
            if rid in seen:
                errs.append(f"{rid}: ID used twice")
            seen.add(rid)
            if len(r) < 5:
                errs.append(f"{rid}: fewer than 5 cells")
                continue
            if r[2] not in SEVERITIES:
                errs.append(f"{rid}: severity {r[2]!r} is not High, Medium or Low")
            if not CITE.search(r[3]):
                errs.append(f"{rid}: evidence cites no path in backticks")
            if not r[4]:
                errs.append(f"{rid}: no first step")
        if len(rows) < 2:
            errs.append("risk register has no rows")
    elif "Risk register" in secs:
        errs.append("risk register has no table")
    plan = "\n".join(secs.get("First 30 days", []))
    if plan and not re.search(r"(?i)\b(days?|week)\s*\d", plan):
        errs.append("First 30 days: group the steps by days or weeks (for example 'Days 1-5')")
    body = re.sub(r"```.*?```", "", text, flags=re.S)
    for m in CITE.finditer(body):
        path, l1, l2 = m[1].strip(), m[2], m[3]
        if " " in path or ("/" not in path and "." not in path):
            continue  # a command or a word in code, not a path
        f = (repo / path).resolve()
        if not f.is_relative_to(repo) or not f.exists():
            if "/" in path or l1:  # `.env.example` may name a file to create; `src/x.ts` or `x.ts:3` is a citation
                errs.append(f"cited path not found: {path}")
            continue
        if l1:
            n = len((read(f) or "").splitlines())
            if int(l2 or l1) > n or int(l1) < 1:
                errs.append(f"{path}:{l1}{'-' + l2 if l2 else ''} is past the end of the file ({n} lines)")
    facts = out / "facts.json"
    if facts.exists():
        f = json.loads(facts.read_text())
        for hit in f["files"]["exposures"]:
            if any(v in text for v in exposed_values(repo, hit)):
                errs.append(f"report repeats a flagged value from {hit['path']}:{hit['line']}; name where it is, never the value")
        if f["files"]["exposure_count"] and not re.search(r"(?i)secret|credential|key", "\n".join(secs.get("Risk register", []))):
            warns.append(f"facts list {f['files']['exposure_count']} possible exposed credentials but the risk register names none")
    for w in warns:
        print("warn:", w)
    if errs:
        for e in errs:
            print("FAIL:", e)
        sys.exit(1)
    print(f"ok: {len(rows) - 1 if rows else 0} risks, every cited path exists")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["scan", "check"])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, help="default: REPO/.takeover")
    ap.add_argument("--months", type=int, default=12, help="scan: history window for hotspots and owners")
    a = ap.parse_args()
    a.out = a.out or a.repo / ".takeover"
    {"scan": cmd_scan, "check": cmd_check}[a.command](a)


if __name__ == "__main__":
    main()
