"""End-to-end check: python3 -I tests/test_ready.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/agent-ready.py"


def score(repo, *extra):
    out = repo.parent / (repo.name + "-out")
    r = subprocess.run([sys.executable, "-I", str(S), "score", "--repo", str(repo), "--out", str(out), *extra],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads((out / "readiness.json").read_text()), (out / "readiness.md").read_text()


def check(result, name):
    return next(c for c in result["checks"] if c["check"].startswith(name))["ok"]


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    # a repo set up for agents
    good = t / "good"
    (good / ".github" / "workflows").mkdir(parents=True)
    (good / "tests").mkdir()
    (good / "AGENTS.md").write_text("# Agents\n\nRun the tests before you push.\n\n```bash\nmake test\nmake lint\n```\n\n"
                                    "You must not edit `generated/`. Ask before you add a dependency.\n")
    (good / "Makefile").write_text("test:\n\tpython3 -c \"print('ok')\"\nlint:\n\tpython3 -c \"print('ok')\"\n")
    (good / "tests" / "test_app.py").write_text("def test_x():\n    assert True\n")
    (good / ".github" / "workflows" / "ci.yml").write_text("on: pull_request\njobs:\n  t:\n    steps:\n      - run: make test\n")
    (good / ".github" / "pull_request_template.md").write_text("How was it tested?\n")
    (good / ".gitignore").write_text(".env\n.env.*\n")
    (good / ".editorconfig").write_text("root = true\n")
    (good / ".python-version").write_text("3.12\n")
    (good / "gates.toml").write_text("[gate]\n")
    (good / ".claude").mkdir()
    (good / ".claude" / "settings.json").write_text('{"hooks": {"PreToolUse": [{"matcher": "Bash"}]}}\n')
    (good / "README.md").write_text("# App\n\n## Setup\n\nInstall Python 3.12, then run make test.\n")
    r, md = score(good, "--run")
    assert r["score"] == 100, [c for c in r["checks"] if not c["ok"]]
    assert r["commands"]["test"]["exit"] == 0 and "exit 0" in md

    # a repo that is not
    bad = t / "bad"
    bad.mkdir()
    (bad / "CLAUDE.md").write_text("You should probably try to follow best practices and ideally keep the code clean "
                                   "and readable for whoever might read it later, which is generally a good idea for everyone.\n")
    (bad / "Makefile").write_text("test:\n\tpython3 -c \"import nonexistent_helper_mod\"\n")
    (bad / ".env").write_text("TOKEN=x\n")
    (bad / "package.json").write_text('{"dependencies": {"express": "^4"}}')
    (bad / "app.js").write_text("const url = process.env.DATABASE_URL\n")
    r, md = score(bad, "--run")
    assert r["score"] < 35, r["score"]
    for name, ok in [("An agent instructions file", True), ("AGENTS.md exists", False), ("The instructions give", False),
                     ("Sentences stay", True), ("Rules say must", False), ("No vague advice", False),
                     ("No env file", False), ("A lockfile", False), ("Required settings", False), ("CI runs on", False)]:
        assert check(r, name) is ok, (name, ok)
    t_check = next(c for c in r["checks"] if c["check"].startswith("The test command passes"))
    assert not t_check["ok"] and "nonexistent_helper_mod" in t_check["detail"], t_check
    assert md.index("An agent instructions file") > md.index("## All checks")  # passing checks are not in "Fix first"

    # without --run nothing is executed
    r, md = score(bad)
    assert "exit" not in r["commands"]["test"] and "not run" in md
    assert not any(c["check"].startswith("The test command passes") for c in r["checks"])
print("ok")
