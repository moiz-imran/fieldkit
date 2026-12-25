#!/usr/bin/env python3
"""agent-ready: score how ready a repository is for coding agents, and list what to fix first.

Standard library only. Reads local files; never uses the network. Runs the repo's own test, lint and type-check commands only with --run.

  agent-ready.py score --repo R [--out D] [--run] [--timeout S]   write D/readiness.md and D/readiness.json

D defaults to R/.agent-ready. Run with python3 -I.
"""
import argparse, json, os, re, shlex, subprocess, sys, time
from pathlib import Path

SKIP = {".git", "node_modules", "vendor", "dist", "build", ".next", "out", "target", "coverage", "__pycache__",
        ".venv", "venv", ".tox", ".agent-ready", ".takeover"}
INSTRUCTION_FILES = ["AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md", ".cursorrules", "GEMINI.md",
                     ".windsurfrules"]
HEDGES = re.compile(r"(?i)\b(should|might|maybe|perhaps|ideally|try to|if possible|as needed|where appropriate|"
                    r"generally|usually|probably)\b")
VAGUE = re.compile(r"(?i)\b(be careful|use common sense|best practices?|clean code|as usual|etc\.?)")
KINDS = ("test", "lint", "typecheck", "format", "build")


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() and p.stat().st_size < 1_000_000 else ""
    except OSError:
        return ""


def walk(repo, depth=3):
    for root, dirs, names in os.walk(repo):
        rel = Path(root).relative_to(repo)
        dirs[:] = [d for d in dirs if d not in SKIP] if len(rel.parts) < depth else []
        for n in names:
            yield (rel / n).as_posix()


# ---------------------------------------------------------------- instructions

def lint_instructions(text):
    """The checks from spec-writing that a script can decide: long sentences, hedges, vague advice, commands."""
    body = re.sub(r"```.*?```", "", text, flags=re.S)
    body = re.sub(r"`[^`]*`", "x", body)
    sentences, long_ones = [], []
    for para in re.split(r"\n\s*\n", body):
        flat = " ".join(l.strip().lstrip("-*0123456789.|# ").strip() for l in para.splitlines() if not l.strip().startswith("|"))
        for s in re.split(r"(?<=[.!?])\s+", flat):
            words = len(re.findall(r"[\w'’-]+", s))
            if words:
                sentences.append(s)
            if words > 25:
                long_ones.append(s[:90] + ("…" if len(s) > 90 else ""))
    hedges = [(i, m[0]) for i, ln in enumerate(text.splitlines(), 1) for m in HEDGES.finditer(ln)]
    vague = [(i, m[0]) for i, ln in enumerate(text.splitlines(), 1) for m in VAGUE.finditer(ln)]
    inline = re.findall(r"`((?:python3?|npm|pnpm|yarn|npx|node|bun|uv|make|go|cargo|pytest|ruff|mypy|\./)[^`]*)`", text)
    has_commands = bool(re.search(r"```(bash|sh|shell|console|zsh)?\n", text)) or len(inline) >= 2
    return {"words": len(re.findall(r"\w+", text)), "sentences": len(sentences), "long_sentences": long_ones[:8],
            "long_count": len(long_ones), "hedges": hedges[:10], "hedge_count": len(hedges),
            "vague": vague[:10], "has_commands": has_commands}


# ---------------------------------------------------------------- commands

def find_commands(repo, paths):
    """Each kind of command the repo itself defines, from the first place that defines it."""
    found = {}
    pkg = repo / "package.json"
    if pkg.exists():
        try:
            scripts = json.loads(read(pkg)).get("scripts") or {}
        except ValueError:
            scripts = {}
        runner = "pnpm" if (repo / "pnpm-lock.yaml").exists() else "yarn" if (repo / "yarn.lock").exists() else \
            "bun" if (repo / "bun.lockb").exists() or (repo / "bun.lock").exists() else "npm run"
        names = {"test": ["test", "test:unit"], "lint": ["lint"], "typecheck": ["typecheck", "type-check", "tsc", "check:types"],
                 "format": ["format:check", "format", "prettier"], "build": ["build"]}
        for kind, keys in names.items():
            k = next((k for k in keys if k in scripts and "watch" not in scripts[k]), None)
            if k:
                found[kind] = {"cmd": f"{runner} {k}", "source": "package.json"}
    mk = read(repo / "Makefile")
    for kind in KINDS:
        if kind not in found and re.search(rf"(?m)^{kind}:", mk):
            found[kind] = {"cmd": f"make {kind}", "source": "Makefile"}
    pp = read(repo / "pyproject.toml") + read(repo / "setup.cfg")
    py_tests = any(re.search(r"(^|/)test_[^/]+\.py$|_test\.py$", p) for p in paths)
    if "test" not in found and (py_tests or "[tool.pytest" in pp):
        found["test"] = {"cmd": "python3 -m pytest -q" if "pytest" in pp else "python3 -m unittest discover -q",
                         "source": "pyproject.toml" if "pytest" in pp else "test files"}
    if "lint" not in found and "[tool.ruff" in pp:
        found["lint"] = {"cmd": "ruff check .", "source": "pyproject.toml"}
    if "typecheck" not in found and "[tool.mypy" in pp:
        found["typecheck"] = {"cmd": "mypy .", "source": "pyproject.toml"}
    if (repo / "go.mod").exists():
        found.setdefault("test", {"cmd": "go test ./...", "source": "go.mod"})
        found.setdefault("lint", {"cmd": "go vet ./...", "source": "go.mod"})
        found.setdefault("build", {"cmd": "go build ./...", "source": "go.mod"})
    if (repo / "Cargo.toml").exists():
        found.setdefault("test", {"cmd": "cargo test", "source": "Cargo.toml"})
        found.setdefault("lint", {"cmd": "cargo clippy", "source": "Cargo.toml"})
    return found


RUNNABLE = ("test", "lint", "typecheck")  # format and build can write files, so they are found but never run


def run_commands(repo, found, timeout):
    for kind, c in found.items():
        if kind not in RUNNABLE:
            continue
        start = time.time()
        try:
            r = subprocess.run(shlex.split(c["cmd"]), cwd=repo, capture_output=True, text=True, timeout=timeout,
                               stdin=subprocess.DEVNULL)
            out = r.stdout + r.stderr
            c["exit"], c["tail"] = r.returncode, out.strip().splitlines()[-3:]
            missing = sorted(set(re.findall(r"No such file or directory: '([\w.+-]+)'|([\w.+-]+): command not found|"
                                            r"Cannot find module '([^']+)'|No module named '([\w.]+)'|\d: ([\w.+-]+): not found", out)))
            c["missing"] = sorted({next(g for g in m if g) for m in missing})[:5]
        except subprocess.TimeoutExpired:
            c["exit"], c["tail"] = "timeout", []
        except OSError as e:
            c["exit"], c["tail"] = "not found", [str(e)[:120]]
        c["seconds"] = round(time.time() - start, 1)


# ---------------------------------------------------------------- score

def score(repo, run, timeout):
    paths = list(walk(repo))
    pset = set(paths)
    has = lambda *ps: next((p for p in ps if p in pset), None)
    glob = lambda rx: [p for p in paths if re.search(rx, p)]
    checks = []

    def add(pillar, name, ok, weight, fix, detail=""):
        checks.append({"pillar": pillar, "check": name, "ok": bool(ok), "weight": weight, "fix": fix, "detail": detail})

    # 1. Instructions: does the agent know what to do?
    inst = [p for p in INSTRUCTION_FILES if p in pset] + glob(r"^\.cursor/rules/")
    main = next((p for p in ("AGENTS.md", "CLAUDE.md") if p in pset), inst[0] if inst else None)
    lint = lint_instructions(read(repo / main)) if main else None
    add("Instructions", "An agent instructions file exists", inst, 15,
        "Add AGENTS.md with the commands, the layout and the rules an agent must follow.", ", ".join(inst))
    if main and main == "CLAUDE.md" and "AGENTS.md" not in pset:
        add("Instructions", "AGENTS.md exists for agents other than Claude", False, 3,
            "Rename CLAUDE.md to AGENTS.md and make CLAUDE.md a one-line `@AGENTS.md` import.")
    if lint:
        add("Instructions", "The instructions give the exact commands", lint["has_commands"], 8,
            "Add the exact test, lint and build commands, in a code block or a table.")
        add("Instructions", "Sentences stay under 26 words", lint["long_count"] <= 2, 4,
            "Split the long sentences: one instruction per sentence.", f"{lint['long_count']} long")
        add("Instructions", "Rules say must or must not, not should or ideally", lint["hedge_count"] <= 3, 4,
            "Replace hedges with must, must not or can. An agent reads should as optional.",
            f"{lint['hedge_count']} hedges")
        add("Instructions", "No vague advice like best practices", not lint["vague"], 2,
            "Replace vague advice with the specific rule.", f"{len(lint['vague'])} found")

    # 2. Feedback: can the agent tell whether its work is correct?
    cmds = find_commands(repo, paths)
    if run:
        run_commands(repo, cmds, timeout)
    tests = glob(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.[jt]sx?$|(^|/)test_[^/]+\.py$|_test\.(go|py)$")
    add("Feedback", "A test command is defined", "test" in cmds, 12,
        "Define one test command (a package.json script or a Makefile target) and name it in AGENTS.md.")
    add("Feedback", "Test files exist", tests, 6, "Add tests for the code agents will change most.", f"{len(tests)} files")
    add("Feedback", "A lint or type check is defined", "lint" in cmds or "typecheck" in cmds, 6,
        "Add a lint or type-check command so an agent catches its own mistakes before review.")
    if run and "test" in cmds:
        t = cmds["test"]
        if t.get("missing"):  # fails for want of a tool, not a bug: an agent in a fresh machine hits the same wall
            add("Feedback", "The test command passes on a clean checkout", False, 8,
                f"List the tools the tests need ({', '.join(t['missing'])}) in AGENTS.md, or check for them and skip "
                "with a clear message.", f"fails here because {', '.join(t['missing'])} is missing")
        else:
            add("Feedback", "The test command passes on a clean checkout", t.get("exit") == 0, 8,
                "Fix or quarantine the failing tests first, so an agent's red is its own.", f"exit {t.get('exit')}")
        add("Feedback", "The test command finishes in under 5 minutes", t.get("exit") != "timeout" and t.get("seconds", 0) < 300, 4,
            "Give agents a fast subset (for example tests that touch the change) and name it in AGENTS.md.",
            f"{t.get('seconds')}s")

    # 3. Workflow: does the process carry agent work safely?
    ci = glob(r"^\.github/workflows/.+\.ya?ml$") + [p for p in (".gitlab-ci.yml", ".circleci/config.yml", "Jenkinsfile",
                                                               "azure-pipelines.yml", "bitbucket-pipelines.yml") if p in pset]
    ci_text = " ".join(read(repo / p).lower() for p in ci)
    add("Workflow", "CI runs on every change", ci, 8, "Add CI that runs the tests and lint on every pull request.",
        ", ".join(ci[:3]))
    add("Workflow", "CI runs the tests", re.search(r"\b(test|pytest|jest|vitest|go test|cargo test)\b", ci_text), 6,
        "Make CI run the same test command the instructions name.")
    hooks = has(".husky/pre-commit", ".pre-commit-config.yaml", "lefthook.yml", ".lefthook.yml")
    add("Workflow", "A pre-commit hook or formatter config exists",
        hooks or has(".prettierrc", ".prettierrc.json", ".editorconfig", "biome.json", "ruff.toml", ".rustfmt.toml"), 3,
        "Add a formatter config and a pre-commit hook, so formatting never reaches review.")
    add("Workflow", "A PR template or CODEOWNERS routes the review",
        has(".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md", ".github/CODEOWNERS", "CODEOWNERS"), 2,
        "Add a PR template that asks how the change was tested.")

    # 4. Guardrails: does the agent know the rules, and are the dangerous steps gated?
    gi = read(repo / ".gitignore")
    agent_cfg = has(".claude/settings.json", ".codex/config.toml", ".cursor/rules", "gates.toml") or glob(r"^\.claude/")
    gated = "gates.toml" in pset or re.search(r"(?i)pretooluse.*(push|review)|review-gate", read(repo / ".claude/settings.json"), re.S)
    add("Guardrails", ".gitignore keeps env files out", re.search(r"(?m)^\.env", gi), 5,
        "Add .env and .env.* to .gitignore, so an agent never commits a secret.")
    env_committed = [p for p in paths if re.search(r"(^|/)\.env(\.[\w-]+)?$", p) and not re.search(r"\.(example|sample|template)$", p)]
    add("Guardrails", "No env file is committed", not env_committed, 5,
        "Remove committed env files and rotate what they held.", ", ".join(env_committed[:3]))
    add("Guardrails", "Agent permissions or hooks are configured", agent_cfg, 3,
        "Add agent settings that deny destructive commands and ask before pushes.")
    add("Guardrails", "Pushes are gated on review", gated, 4,
        "Gate git push on a clean review, for example with `npx ratified init`.")

    # 5. Environment: can the agent build and run the project?
    lock = has("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock", "poetry.lock", "uv.lock",
               "Pipfile.lock", "go.sum", "Cargo.lock", "Gemfile.lock", "composer.lock")
    try:
        pj = json.loads(read(repo / "package.json") or "{}")
    except ValueError:
        pj = {}
    has_deps = bool(pj.get("dependencies") or pj.get("devDependencies")) or \
        re.search(r"(?ms)^dependencies\s*=\s*\[\s*['\"]", read(repo / "pyproject.toml")) or "Gemfile" in pset
    add("Environment", "A lockfile pins dependencies", lock or not has_deps, 5,
        "Commit a lockfile so an agent installs what CI installs.")
    add("Environment", "The runtime version is pinned",
        has(".nvmrc", ".node-version", ".python-version", ".tool-versions", "rust-toolchain.toml", ".ruby-version") or
        re.search(r'"engines"|requires-python|^go \d', read(repo / "package.json") + read(repo / "pyproject.toml") + read(repo / "go.mod"), re.M), 3,
        "Pin the runtime (.nvmrc, .python-version or engines) so local and CI match.")
    env_needed = re.search(r"(process\.env\.|os\.environ(\.get)?\(?\[?['\"]?|os\.getenv\(['\"]|ENV\[['\"])"
                           r"\w*(URL|KEY|SECRET|TOKEN|PASSWORD|DSN)\b", " ".join(read(repo / p)[:20000] for p in paths[:400]
                                                                              if p.endswith((".js", ".ts", ".py", ".rb", ".go"))))
    add("Environment", "Required settings have an example file",
        not env_needed or glob(r"\.env\.(example|sample|template)$"), 4,
        "Add .env.example with every variable the code reads, with safe dummy values.")
    readme = read(repo / (has("README.md", "readme.md", "README") or "README.md")).lower()
    add("Environment", "The README says how to set up and run it", re.search(r"install|setup|getting started|quick ?start", readme), 3,
        "Add setup steps to the README: install, configure, run, test.")

    total = sum(c["weight"] for c in checks)
    got = sum(c["weight"] for c in checks if c["ok"])
    return {"repo": repo.name, "score": round(100 * got / total), "checks": checks, "commands": cmds,
            "instructions": {"file": main, **(lint or {})}, "ran_commands": run}


def to_md(r):
    L = [f"# Agent readiness: {r['repo']}", "", f"**{r['score']}/100.** Measured by agent-ready"
         + (", with the repo's own commands run." if r["ran_commands"] else "; commands were found, not run."), ""]
    pillars = []
    for c in r["checks"]:
        if c["pillar"] not in pillars:
            pillars.append(c["pillar"])
    L += ["| Area | Score |", "|---|---|"]
    for p in pillars:
        cs = [c for c in r["checks"] if c["pillar"] == p]
        L.append(f"| {p} | {sum(c['weight'] for c in cs if c['ok'])}/{sum(c['weight'] for c in cs)} |")
    fixes = sorted((c for c in r["checks"] if not c["ok"]), key=lambda c: -c["weight"])
    L += ["", "## Fix first", ""]
    L += [f"{i}. **{c['check']}** ({c['weight']} points): {c['fix']}" + (f" Now: {c['detail']}." if c["detail"] else "")
          for i, c in enumerate(fixes, 1)] or ["Nothing to fix."]
    L += ["", "## Commands", ""]
    for k in KINDS:
        c = r["commands"].get(k)
        if c:
            ran = f", exit {c['exit']} in {c['seconds']}s" if "exit" in c else ""
            L.append(f"- {k}: `{c['cmd']}` (from {c['source']}{ran})")
        else:
            L.append(f"- {k}: none found")
    i = r["instructions"]
    L += ["", "## Instructions", ""]
    if not i.get("file"):
        L.append("No agent instructions file.")
    else:
        L.append(f"`{i['file']}`: {i['words']} words, {i['sentences']} sentences, {i['long_count']} over 25 words, "
                 f"{i['hedge_count']} hedges.")
        L += [f"- Long: “{s}”" for s in i["long_sentences"][:5]]
        L += [f"- Line {n}: “{w}”" for n, w in i["hedges"][:5]]
    L += ["", "## All checks", ""]
    L += [f"- {'✓' if c['ok'] else '✗'} {c['pillar']}: {c['check']}" for c in r["checks"]]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["score"])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--run", action="store_true", help="run the repo's own test, lint and type-check commands (ask first)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per command with --run")
    a = ap.parse_args()
    repo = a.repo.resolve()
    out = (a.out or repo / ".agent-ready").resolve()
    r = score(repo, a.run, a.timeout)
    out.mkdir(parents=True, exist_ok=True)
    (out / "readiness.json").write_text(json.dumps(r, indent=1) + "\n")
    (out / "readiness.md").write_text(to_md(r))
    if not (out / ".gitignore").exists():
        (out / ".gitignore").write_text("*\n")
    print(f"{r['repo']}: {r['score']}/100. Wrote {out / 'readiness.md'}")


if __name__ == "__main__":
    main()
