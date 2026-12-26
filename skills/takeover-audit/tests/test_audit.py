"""End-to-end check: python3 -I tests/test_audit.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/audit.py"
run = lambda *a: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True)


def commit(repo, who, msg):
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", f"user.email={who}@example.com", "-c", f"user.name={who}",
                    "commit", "-qm", msg], check=True)


with tempfile.TemporaryDirectory() as t:
    repo = Path(t) / "shop"
    (repo / "src" / "orders").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / "node_modules" / "left-pad").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "package.json").write_text(json.dumps({
        "name": "shop", "engines": {"node": ">=14"}, "scripts": {"test": "jest", "build": "tsc"},
        "dependencies": {"express": "^4.18.0", "lodash": "4.17.21", "internal-ui": "github:acme/ui"},
        "devDependencies": {"jest": "*"}}))
    (repo / "src" / "orders" / "cancel.ts").write_text(
        "export function cancel(id: string) {\n  // TODO: refund partial orders\n  return id\n}\n")
    (repo / "src" / "config.ts").write_text('export const apiKey = "Zx91mQ7rT4vB8nL2"\n// FIXME move to env\n')
    (repo / "src" / "aws.ts").write_text("const k = 'AKIAABCDEFGHIJKLMNOP'\n")
    (repo / "tests" / "cancel.test.ts").write_text("test('x', () => {})\n")
    (repo / "node_modules" / "left-pad" / "index.js").write_text("// TODO vendor\nmodule.exports = 1\n")
    (repo / ".env").write_text("DB_URL=postgres://x\n")
    (repo / ".github" / "workflows" / "ci.yml").write_text("on: push\njobs:\n  t:\n    steps:\n      - run: npm test\n")
    (repo / "README.md").write_text("# Shop\n\nRun npm start.\n")
    commit(repo, "ana", "first")
    for i in range(12):  # one person owns src/
        (repo / "src" / "orders" / "cancel.ts").write_text(
            f"export function cancel(id: string) {{\n  // TODO: refund partial orders\n  return id + '{i}'\n}}\n")
        commit(repo, "ana", f"change {i}")
    (repo / "tests" / "cancel.test.ts").write_text("test('y', () => {})\n")
    commit(repo, "bo", "test")

    out = Path(t) / "audit"
    r = run("scan", "--repo", str(repo), "--out", str(out))
    assert r.returncode == 0, r.stderr
    f = json.loads((out / "facts.json").read_text())
    fl = f["files"]
    assert fl["source_files"] == 3 and fl["test_files"] == 1, fl
    assert fl["marker_total"] == 2 and not any("node_modules" in m["path"] for m in fl["markers"])
    kinds = {(s["kind"], s["path"]) for s in fl["exposures"]}
    assert ("AWS access key", "src/aws.ts") in kinds and ("Hard-coded secret", "src/config.ts") in kinds, kinds
    stored = (out / "facts.json").read_text() + (out / "facts.md").read_text()
    assert "AKIA" not in stored and "Zx91" not in stored  # no part of a value is ever stored
    assert fl["env_files"] == [".env"]
    npm = next(d for d in f["dependencies"] if d["manifest"] == "package.json")
    assert npm["count"] == 4 and npm["unpinned"] == ["express", "jest"] and npm["direct_from_git"] == ["internal-ui"]
    assert npm["lockfile"] is False and npm["runtime"] == ">=14"
    assert f["ci"] == [{"path": ".github/workflows/ci.yml", "tests": True, "lint": False, "deploy": False}]
    assert f["docs"]["readme"] == "README.md" and f["docs"]["license"] is None
    g = f["git"]
    assert g["commits_in_window"] == 14 and g["authors_in_window"] == 2
    assert g["hotspots"][0]["path"] == "src/orders/cancel.ts" and g["hotspots"][0]["commits"] == 13
    assert "src/orders" in g["single_owner_areas"]
    assert "ana@" not in (out / "facts.md").read_text() and "ana@" not in (out / "facts.json").read_text()
    assert (out / ".gitignore").read_text() == "*\n"

    # check: a good report passes
    good = """# Takeover audit: shop

## Summary

A small Express shop with one test file.

## Risk register

| ID | Risk | Severity | Evidence | First step |
|---|---|---|---|---|
| R-01 | A cloud key is committed | High | `src/aws.ts:1` | Rotate the key, then remove it from history |
| R-02 | One person wrote nearly all of `src` | Medium | `src/orders/cancel.ts` | Pair on the next change |

## First 30 days

- Days 1-5: rotate the key and add a lockfile.
- Week 2: add tests around `src/orders/cancel.ts:1-4`.

## Questions for the previous team

- Where is the key used in production?

## What was not checked

Dependency licenses and known vulnerabilities, since the scan runs offline.
"""
    (out / "report.md").write_text(good)
    r = run("check", "--repo", str(repo), "--out", str(out))
    assert r.returncode == 0 and "ok: 2 risks" in r.stdout, r.stdout

    # check: each mistake is caught
    bad = (good.replace("| High |", "| Critical |").replace("`src/aws.ts:1`", "the aws file")
           .replace("`src/orders/cancel.ts:1-4`", "`src/orders/cancel.ts:1-40`")
           .replace("| R-02 |", "| R-01 |").replace("## What was not checked", "## Notes")
           + "\nThe key is AKIAABCDEFGHIJKLMNOP and `src/missing.ts` is gone.\n")
    (out / "report.md").write_text(bad)
    r = run("check", "--repo", str(repo), "--out", str(out))
    assert r.returncode == 1, r.stdout
    for want in ("Critical", "evidence cites no path", "past the end", "ID used twice", "What was not checked",
                 "repeats a flagged value", "src/missing.ts"):
        assert want in r.stdout, (want, r.stdout)
print("ok")
