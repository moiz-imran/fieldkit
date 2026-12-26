"""End-to-end check: python3 -I tests/test_upgrade_path.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/upgrade-path.py"
run = lambda *a: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True)

FILES = {
    "src/store/app.ts": """import { produce } from 'immer';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

const initial = {
  theme: 'light',
};

const store = create(persist(() => ({ ...initial }), { name: 'app' }));

export function setTheme(theme: string) {
  store.setState({ theme }); // store.getState() in a comment does not count
}

export const useApp = store;
""",
    "src/components/Theme.tsx": """import { useApp, setTheme } from '@/store/app';

export function Theme() {
  const theme = useApp(s => s.theme);
  const label = "useApp(s) in a string does not count";
  return <button onClick={() => setTheme(theme)}>{label}</button>;
}
""",
    "src/components/Other.tsx": """// no import of useApp here, so this is someone else's useApp
const useApp = () => 1;
useApp();
""",
    "src/store/app.test.ts": """import { useApp } from './app';
test('reads', () => { expect(useApp.getState().theme).toBe('light'); });
""",
    "node_modules/zustand/index.js": "import { create } from 'zustand';\n",
    "py/cache.py": "from cachetools import TTLCache, cached\nimport cachetools as ct\n\nc = TTLCache(maxsize=10, ttl=60)\n"
                   "x = ct.LRUCache(5)\n\n@cached(c)\ndef f():\n    return c.get('k')\n",
    "package.json": json.dumps({"dependencies": {"zustand": "^5.0.0", "immer": "^10"}}),
}

PLAN = """# Plan

## Phase 1: Our own store
Patterns: none
Test: unit tests for get, set and the selector hook
Done when: tests pass

## Phase 2: Store modules
Files: `src/store/*.ts`
Patterns: `import zustand`, `import zustand/middleware`, `create(...)`, `persist(...)`, `<store>.setState(...)`, `<store> (passed as a value)`
Test: the app test suite
Done when: no store module imports zustand

## Phase 3: Callers and cleanup
Patterns: `<store>(...)`, `<store>.getState(...)`
Test: the app test suite and a click through the theme switch
Done when: zustand is gone from package.json
"""

with tempfile.TemporaryDirectory() as t:
    repo = Path(t) / "repo"
    for rel, body in FILES.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body)
    out = Path(t) / "up"
    r = run("scan", "--repo", str(repo), "--module", "zustand", "--out", str(out))
    assert r.returncode == 0, r.stderr
    data = json.loads((out / "sites.json").read_text())
    got = sorted((s["file"], s["line"], s["pattern"]) for s in data["sites"])
    assert got == sorted([
        ("src/store/app.ts", 2, "import zustand"), ("src/store/app.ts", 3, "import zustand/middleware"),
        ("src/store/app.ts", 9, "create(...)"), ("src/store/app.ts", 9, "persist(...)"),
        ("src/store/app.ts", 12, "<store>.setState(...)"), ("src/store/app.ts", 15, "<store> (passed as a value)"),
        ("src/components/Theme.tsx", 4, "<store>(...)"), ("src/store/app.test.ts", 2, "<store>.getState(...)"),
    ]), got
    assert data["exported"] == ["useApp"]
    inv = (out / "inventory.md").read_text()
    assert "8 sites in 3 files" in inv and "| `<store>.getState(...)` | 1 | 1 | 1 |" in inv, inv

    py = run("scan", "--repo", str(repo), "--module", "cachetools", "--out", str(Path(t) / "py"))
    pys = sorted(s["pattern"] for s in json.loads((Path(t) / "py/sites.json").read_text())["sites"])
    assert pys == sorted(["import cachetools", "import cachetools", "TTLCache(...)", "cachetools.LRUCache(...)",
                          "cached(...)", "<store>.get(...)", "<store> (passed as a value)"]), pys

    plan = Path(t) / "plan.md"
    plan.write_text(PLAN)
    r = run("check", "--plan", str(plan), "--sites", str(out / "sites.json"))
    assert r.returncode == 0 and "phase 2: 6, phase 3: 2" in r.stdout, r.stdout + r.stderr

    plan.write_text(PLAN.replace(", `<store>.getState(...)`", ", `<store>.subscribe(...)`").replace("Test: the app test suite\n", ""))
    r = run("check", "--plan", str(plan), "--sites", str(out / "sites.json"))
    for want in ("`<store>.getState(...)`: 1 sites are in no phase", "`<store>.subscribe(...)` is not in the inventory",
                 "phase 2: no Test: line"):
        assert want in r.stdout, (want, r.stdout)
    plan.write_text(PLAN)

    gate = lambda n: run("gate", "--repo", str(repo), "--module", "zustand", "--plan", str(plan), "--phase", str(n))
    assert gate(1).returncode == 0
    r = gate(2)
    assert r.returncode == 1 and "src/store/app.ts:12 still uses `<store>.setState(...)`" in r.stdout, r.stdout
    # do phase 2: the store module moves to our own createStore; its callers keep working, so they drop out
    (repo / "src/store/app.ts").write_text(FILES["src/store/app.ts"].replace(
        "import { create } from 'zustand';\nimport { persist } from 'zustand/middleware';", "import { createStore } from '@/lib/store';")
        .replace("create(persist(() => ({ ...initial }), { name: 'app' }))", "createStore(() => ({ ...initial }))"))
    r = gate(2)
    assert r.returncode == 0 and "0 sites left in phases 1 to 2, 0 in later phases" in r.stdout, r.stdout
    r = gate(3)
    assert r.returncode == 1 and "package.json still lists zustand" in r.stdout, r.stdout
    (repo / "package.json").write_text(json.dumps({"dependencies": {"immer": "^10"}}))
    assert gate(3).returncode == 0
    # a new use after the plan was written fails the gate
    (repo / "src/new.ts").write_text("import { useStore } from 'zustand';\nuseStore(x);\n")
    r = gate(3)
    assert r.returncode == 1 and "`import zustand`: 1 sites are in no phase" in r.stdout and "`useStore(...)`: 1 sites" in r.stdout, r.stdout
print("ok")
