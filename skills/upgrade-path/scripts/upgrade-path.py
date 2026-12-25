#!/usr/bin/env python3
"""upgrade-path: plan a library swap or major upgrade, and gate each phase on what's left.

Standard library only. Reads the repo on disk; never uses the network or changes a file in it.

  upgrade-path.py scan  --repo R --module zustand [--out .upgrade]
      Find every import of the module (and its subpaths), every call of what it imports, and one hop
      further: names bound to those calls (const store = create(...)) and their exported aliases, with
      each use grouped by pattern (<store>.setState, <store>(selector)...). Writes sites.json and inventory.md.
  upgrade-path.py check --plan plan.md --sites .upgrade/sites.json
      Every site belongs to a phase, and every phase has a Test and a Done when. A phase names its patterns, and
      may list Files globs to take only the sites in those files; a site belongs to the first phase that takes it.
  upgrade-path.py gate  --repo R --module M --plan plan.md --phase N
      Scan again. Fails while any site whose pattern belongs to phases 1..N remains. After the last phase it
      also fails while a manifest still lists the module.

JavaScript and TypeScript (import and require) and Python are supported. Matching is by regex, so a scan
is a strong first count, not a type checker: the gate is what keeps the count honest phase by phase.
"""
import argparse, json, re, sys
from fnmatch import fnmatch
from collections import Counter, defaultdict
from pathlib import Path

JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}
PY = {".py"}
SKIP = {"node_modules", ".git", "dist", "build", ".next", "out", "coverage", "vendor", ".venv", "venv",
        "__pycache__", ".upgrade", ".turbo", ".cache"}
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.\w+$|(^|/)test_\w+\.py$")
IDENT = r"[A-Za-z_$][\w$]*"


def files(repo):
    for p in sorted(Path(repo).rglob("*")):
        rel = p.relative_to(repo)
        if p.is_file() and p.suffix in JS | PY and not SKIP & set(rel.parts[:-1]):
            yield rel


def module_re(module):
    return re.escape(module) + r"(?:/[\w./-]+)?"


def js_imports(text, module):
    """(line, spec, names) for each import of the module; names maps local name -> imported name."""
    mod = module_re(module)
    pat = re.compile(r"""^\s*import\s+(?:type\s+)?((?:(?!\bfrom\b)[^;'"])*?)\s+from\s+['"](%s)['"]|"""
                     r"""(?:const|let|var)\s+(.+?)\s*=\s*require\(\s*['"](%s)['"]\s*\)|"""
                     r"""^\s*import\s+['"](%s)['"]""" % (mod, mod, mod), re.M | re.S)
    out = []
    for m in pat.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        clause, spec = (m[1], m[2]) if m[2] else (m[3], m[4]) if m[4] else ("", m[5])
        names = {}
        clause = clause or ""
        brace = re.search(r"\{(.*?)\}", clause, re.S)
        if brace:
            for part in brace[1].split(","):
                part = re.sub(r"^\s*type\s+", "", part).strip()
                if part:
                    a, _, b = part.partition(" as ")
                    a = a.split(":")[0].strip()
                    names[(b or a).strip()] = a.strip()
            clause = clause.replace(brace[0], "")
        ns = re.search(r"\*\s+as\s+(%s)" % IDENT, clause)
        if ns:
            names[ns[1]] = "*"
            clause = clause.replace(ns[0], "")
        default = re.match(r"\s*(%s)\s*,?\s*$" % IDENT, clause)
        if default:
            names[default[1]] = "default"
        out.append((line, spec, names))
    return out


def py_imports(text, module):
    out = []
    mod = re.escape(module)
    for m in re.finditer(r"^[ \t]*from\s+(%s(?:\.[\w.]+)?)\s+import\s+\(?([\w ,\n]+?)\)?\s*$" % mod, text, re.M):
        names = {}
        for part in m[2].replace("\n", " ").split(","):
            a, _, b = part.strip().partition(" as ")
            if a:
                names[(b or a).strip()] = a.strip()
        out.append((text.count("\n", 0, m.start()) + 1, m[1], names))
    for m in re.finditer(r"^[ \t]*import\s+(%s(?:\.[\w.]+)?)(?:\s+as\s+(\w+))?\s*$" % mod, text, re.M):
        out.append((text.count("\n", 0, m.start()) + 1, m[1], {m[2] or m[1].split(".")[0]: "*"}))
    return out


def code_lines(text, py):
    """Line number and text, with comments and string contents blanked so they don't count as uses."""
    out = []
    for n, ln in enumerate(text.splitlines(), 1):
        s = ln.strip()
        if s.startswith("#" if py else ("//", "*", "/*")):
            continue
        ln = re.sub(r"(['\"`])(?:\\.|(?!\1)[^\\])*\1", '""', ln)
        ln = ln.split(" #")[0] if py else re.sub(r"\s//.*$", "", ln)
        out.append((n, ln))
    return out


def classify(rest):
    """The pattern for what follows a name at a use site."""
    rest = rest.lstrip()
    if rest.startswith("."):
        m = re.match(r"\.\s*(%s)\s*(\()?" % IDENT, rest)
        return f".{m[1]}" + ("(...)" if m and m[2] else "") if m else ".?"
    if rest.startswith("<"):
        rest = re.sub(r"^<[^()]*?>", "", rest).lstrip()
    if rest.startswith("("):
        inner = re.match(r"\(\s*(\))?", rest)
        if inner[1]:
            after = rest[inner.end():].lstrip()
            return "()(...)" if after.startswith("(") else "()"
        return "(...)"
    return " (passed as a value)"


def scan(repo, module):
    repo = Path(repo)
    texts = {}
    for rel in files(repo):
        try:
            texts[rel] = (repo / rel).read_text(errors="replace")
        except OSError:
            continue
    sites, exported = [], {}   # exported: alias name -> defining file
    bindings = defaultdict(dict)  # file -> local binding name -> how it was made
    imports = {}
    for rel, text in texts.items():
        py = rel.suffix in PY
        found = (py_imports if py else js_imports)(text, module)
        if not found:
            continue
        imports[rel] = {}
        for line, spec, names in found:
            sites.append({"file": str(rel), "line": line, "pattern": f"import {spec}", "name": spec})
            for local, orig in names.items():
                imports[rel][local] = orig if orig not in ("*", "default") else (spec if orig == "*" else "default")
        names = imports[rel]
        if not names:
            continue
        # one hop: x = name(...) binds a store-like value; const alias = x; export const alias = x
        call = re.compile(r"^[ \t]*(?:export[ \t]+)?(?:(?:const|let|var)[ \t]+)?(%s)[ \t]*(?::[^=\n]+)?=[ \t]*(%s)\b" %
                          (IDENT, "|".join(map(re.escape, names))), re.M)
        for m in call.finditer(text):
            if m[1] not in names:
                bindings[rel][m[1]] = m[2]
        for _ in range(2):
            for m in re.finditer(r"^[ \t]*(export[ \t]+)?(?:(?:const|let|var)[ \t]+)?(%s)[ \t]*=[ \t]*(%s)[ \t]*;?[ \t]*$" %
                                 (IDENT, IDENT), text, re.M):
                if m[3] in bindings[rel] and m[2] not in bindings[rel]:
                    bindings[rel][m[2]] = bindings[rel][m[3]]
        for m in re.finditer(r"export\s*\{([^}]*)\}", text):
            for part in m[1].split(","):
                a, _, b = part.strip().partition(" as ")
                if a.strip() in bindings[rel]:
                    exported[(b or a).strip()] = rel
        for m in re.finditer(r"^[ \t]*export[ \t]+(?:const|let|var)[ \t]+(%s)" % IDENT, text, re.M):
            if m[1] in bindings[rel]:
                exported[m[1]] = rel

    def uses(rel, text, wanted, label):
        py = rel.suffix in PY
        if not wanted:
            return
        pat = re.compile(r"(?<![\w$.])(%s)\b(?!\s*(?::[^=]*)?=[^=>])" % "|".join(map(re.escape, wanted)))
        for n, ln in code_lines(text, py):
            if re.match(r"\s*(import|from)\b", ln) or re.search(r"\brequire\(", ln):
                continue
            for m in pat.finditer(ln):
                before = ln[:m.start()]
                if re.search(r"(function|class|def|interface|type)\s*$", before):
                    continue
                if re.search(r"\b(?:const|let|var)\s+$", before) or re.search(r"export\s*\{[^}]*$", before):
                    continue
                key = label(m[1]) + classify(ln[m.end():])
                sites.append({"file": str(rel), "line": n, "pattern": key, "name": m[1]})

    for rel, names in imports.items():
        text = texts[rel]
        uses(rel, text, set(names), lambda n, names=names: names[n] if names[n] != "default" else n)
        uses(rel, text, set(bindings[rel]), lambda n: "<store>")
    alias_users = defaultdict(set)
    for rel, text in texts.items():
        for alias, home in exported.items():
            if rel == home:
                continue
            if re.search(r"^[ \t]*import\b[^;'\"]*?\b%s\b[^;'\"]*?\bfrom\b" % re.escape(alias), text, re.M) or \
                    re.search(r"^[ \t]*from\s+\S+\s+import\b[^\n]*\b%s\b" % re.escape(alias), text, re.M):
                alias_users[rel].add(alias)
    for rel, wanted in alias_users.items():
        uses(rel, texts[rel], wanted, lambda n: "<store>")
    for s in sites:
        s["test"] = bool(TEST.search(s["file"]))
    sites.sort(key=lambda s: (s["pattern"], s["file"], s["line"]))
    return sites, exported


def inventory(sites, module, exported):
    by = defaultdict(list)
    for s in sites:
        by[s["pattern"]].append(s)
    lines = [f"# Inventory: {module}", "",
             f"{len(sites)} sites in {len({s['file'] for s in sites})} files, in {len(by)} patterns. "
             f"`<store>` is any name bound to a call of {module}, or an exported alias of one "
             f"({', '.join(sorted(exported)) or 'none exported'}).", "",
             "| Pattern | Sites | Files | In tests | First site |", "|---|---|---|---|---|"]
    for pat, ss in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        first = f"{ss[0]['file']}:{ss[0]['line']}"
        lines.append(f"| `{pat}` | {len(ss)} | {len({s['file'] for s in ss})} | {sum(s['test'] for s in ss)} | `{first}` |")
    return "\n".join(lines) + "\n"


def cmd_scan(a):
    sites, exported = scan(a.repo, a.module)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("*\n")
    (out / "sites.json").write_text(json.dumps({"module": a.module, "exported": sorted(exported),
                                                "sites": sites}, indent=1) + "\n")
    (out / "inventory.md").write_text(inventory(sites, a.module, exported))
    pats = Counter(s["pattern"] for s in sites)
    print(f"{len(sites)} sites in {len({s['file'] for s in sites})} files, {len(pats)} patterns. Wrote {out}/inventory.md")
    return sites


def phases(plan_text):
    out = []
    for m in re.finditer(r"^##\s+Phase\s+(\d+)\s*:?\s*(.*?)\n(.*?)(?=^##\s|\Z)", plan_text, re.M | re.S):
        body = m[3]
        pl = re.search(r"^Patterns:(.*)$", body, re.M)
        fl = re.search(r"^Files:(.*)$", body, re.M)
        out.append({"n": int(m[1]), "title": m[2].strip(), "has_patterns": bool(pl),
                    "patterns": re.findall(r"`([^`]+)`", pl[1]) if pl else [],
                    "files": re.findall(r"`([^`]+)`", fl[1]) if fl else [],
                    "test": bool(re.search(r"^Test:\s*\S", body, re.M)),
                    "done": bool(re.search(r"^Done when:\s*\S", body, re.M))})
    return out


def owner(site, ph):
    """The first phase that names the site's pattern and, if it lists Files, matches the site's file."""
    for p in ph:
        if site["pattern"] in p["patterns"] and (not p["files"] or any(fnmatch(site["file"], g) for g in p["files"])):
            return p["n"]
    return None


def plan_errors(plan_text, sites):
    errs, warns = [], []
    ph = phases(plan_text)
    if not ph:
        return ["no phases; write sections like ## Phase 1: <title>"], warns
    if [p["n"] for p in ph] != list(range(1, len(ph) + 1)):
        errs.append("phases must be numbered 1, 2, 3... in order")
    known = Counter(s["pattern"] for s in sites)
    owned = Counter(owner(s, ph) for s in sites)
    for p in ph:
        if not p["has_patterns"]:
            errs.append(f"phase {p['n']}: no Patterns: line (write Patterns: none for a phase with no sites)")
        if not p["test"]:
            errs.append(f"phase {p['n']}: no Test: line")
        if not p["done"]:
            errs.append(f"phase {p['n']}: no Done when: line")
        for pat in p["patterns"]:
            if pat not in known:
                errs.append(f"phase {p['n']}: `{pat}` is not in the inventory")
        if p["patterns"] and not owned[p["n"]]:
            warns.append(f"phase {p['n']}: owns no sites; an earlier phase takes them all")
    orphans = Counter(s["pattern"] for s in sites if owner(s, ph) is None)
    for pat, n in sorted(orphans.items()):
        errs.append(f"`{pat}`: {n} sites are in no phase")
    return errs, warns


def cmd_check(a):
    data = json.loads(Path(a.sites).read_text())
    text = Path(a.plan).read_text()
    errs, warns = plan_errors(text, data["sites"])
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("FAIL:", e)
    if errs:
        sys.exit(1)
    ph = phases(text)
    per = Counter(owner(s, ph) for s in data["sites"])
    print(f"ok: {len(ph)} phases own {len(data['sites'])} sites ("
          + ", ".join(f"phase {p['n']}: {per[p['n']]}" for p in ph) + ")")


def manifests_listing(repo, module):
    repo, hits = Path(repo), []
    for p in [*repo.glob("**/package.json"), *repo.glob("**/requirements*.txt"), *repo.glob("**/pyproject.toml")]:
        if SKIP & set(p.relative_to(repo).parts):
            continue
        t = p.read_text(errors="replace")
        if p.name == "package.json":
            try:
                d = json.loads(t)
            except ValueError:
                continue
            if any(module in (d.get(k) or {}) for k in ("dependencies", "devDependencies", "peerDependencies")):
                hits.append(str(p.relative_to(repo)))
        elif re.search(r"(?im)^\s*['\"]?%s\b" % re.escape(module), t):
            hits.append(str(p.relative_to(repo)))
    return hits


def cmd_gate(a):
    ph = phases(Path(a.plan).read_text())
    if not 1 <= a.phase <= len(ph):
        sys.exit(f"--phase must be 1 to {len(ph)}")
    sites, _ = scan(a.repo, a.module)
    owners = [(s, owner(s, ph)) for s in sites]
    left = [s for s, o in owners if o is not None and o <= a.phase]
    later = [s for s, o in owners if o is not None and o > a.phase]
    new = Counter(s["pattern"] for s, o in owners if o is None)
    errs = [f"{s['file']}:{s['line']} still uses `{s['pattern']}`" for s in left]
    errs += [f"`{p}`: {n} sites are in no phase; add them to the plan" for p, n in sorted(new.items())]
    if a.phase == len(ph):
        errs += [f"{m} still lists {a.module}" for m in manifests_listing(a.repo, a.module)]
    for e in errs[:50]:
        print("FAIL:", e)
    if len(errs) > 50:
        print(f"FAIL: ... and {len(errs) - 50} more")
    print(f"phase {a.phase}: {len(left)} sites left in phases 1 to {a.phase}, {len(later)} in later phases.")
    if errs:
        sys.exit(1)
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--repo", default=".")
    s.add_argument("--module", required=True)
    s.add_argument("--out", default=".upgrade")
    c = sub.add_parser("check")
    c.add_argument("--plan", required=True)
    c.add_argument("--sites", default=".upgrade/sites.json")
    g = sub.add_parser("gate")
    g.add_argument("--repo", default=".")
    g.add_argument("--module", required=True)
    g.add_argument("--plan", required=True)
    g.add_argument("--phase", type=int, required=True)
    a = ap.parse_args()
    {"scan": cmd_scan, "check": cmd_check, "gate": cmd_gate}[a.command](a)


if __name__ == "__main__":
    main()
