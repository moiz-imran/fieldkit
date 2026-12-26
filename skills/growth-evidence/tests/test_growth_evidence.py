"""End-to-end check: python3 -I tests/test_growth_evidence.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/growth-evidence.py"
run = lambda *a: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True)


def pr(n, login, opened, merged=None, title="change"):
    return {"html_url": f"https://github.com/acme/app/pull/{n}", "title": title, "user": {"login": login},
            "created_at": opened + "T10:00:00Z", "closed_at": merged and merged + "T10:00:00Z",
            "comments": 1, "labels": [], "pull_request": {"merged_at": merged and merged + "T10:00:00Z"}}


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    authored = [{"items": [pr(1, "dana", "2026-01-05", "2026-01-07", "fix: a"), pr(2, "dana", "2026-02-01", "2026-02-11", "feat: b"),
                           pr(3, "someone-else", "2026-02-02", "2026-02-03")]},
                {"items": [pr(4, "Dana", "2026-03-20"), pr(5, "dana", "2025-12-01", "2025-12-02")]}]
    reviewed = {"items": [pr(10, "lee", "2026-01-10", "2026-01-12", "feat: lee's"), pr(11, "dana", "2026-03-01", "2026-03-02")]}
    (t / "a.json").write_text(json.dumps(authored))
    (t / "r.json").write_text(json.dumps(reviewed))
    (t / "t.csv").write_text("Key,Summary,Resolved\nAPP-1,Outage follow-up,2026-03-25\nAPP-2,Too early,2025-11-01\n")
    out = t / "g"
    r = run("collect", "--person", "dana", "--authored", str(t / "a.json"), "--reviewed", str(t / "r.json"),
            "--tickets", str(t / "t.csv"), "--from", "2026-01-01", "--to", "2026-03-31", "--out", str(out))
    assert r.returncode == 0 and "5 items" in r.stdout and "3 PRs, 1 reviews" in r.stdout and "1 tickets" in r.stdout, r.stdout
    ev = json.loads((out / "evidence.json").read_text())
    assert [i["url"].split("/")[-1] for i in ev["items"]] == ["1", "10", "2", "4", "APP-1"]
    assert ev["items"][2]["days_open"] == 10 and ev["items"][3]["merged"] is False
    md = (out / "evidence.md").read_text()
    assert "| 2026-02 | 1 | 10 | 0 | 0 |" in md and "| E-002 | 2026-01-12 | review |" in md, md

    good = """## Delivery

- Shipped b in ten days (E-003).
- Fixed a within two days of opening it (E-001).

Score: 3/5

## Review

- Reviewed Lee's first feature (E-002).

Score: 4/5
"""
    (t / "good.md").write_text(good)
    r = run("check", "--evidence", str(out / "evidence.json"), "--notes", str(t / "good.md"))
    assert r.returncode == 0 and "3 of 5 evidence items cited" in r.stdout and "warn" not in r.stdout, r.stdout

    bad = """## Delivery
Score: 6/5
- Very smart and always ships.
- Shipped b (E-003, E-099).

## Review
- Reviewed a lot while on maternity leave (E-002).
Score: 2/5
Score: 3/5

## Habits
- Late in March (E-004).
"""
    (t / "bad.md").write_text(bad)
    r = run("check", "--evidence", str(out / "evidence.json"), "--notes", str(t / "bad.md"))
    assert r.returncode == 1
    for want in ("Delivery: score must be 1 to 5", "Delivery: score comes before any behaviour",
                 "Delivery: behaviour after the score", "Delivery: no evidence cited: Very smart",
                 "Delivery: E-099 is not in the evidence", "Review: more than one score", "Habits: no score",
                 "'maternity' is a personal matter", "warn: line 3: 'smart' labels the person"):
        assert want in r.stdout, (want, r.stdout)
    assert r.stdout.count("behaviour after the score") == 1

    recent = "## Delivery\n\n- Opened a draft (E-004).\n- Closed the follow-up (E-005).\n\nScore: 3/5\n"
    (t / "recent.md").write_text(recent)
    r = run("check", "--evidence", str(out / "evidence.json"), "--notes", str(t / "recent.md"))
    assert r.returncode == 0 and "2 of 2 citations are from the last quarter" in r.stdout, r.stdout
print("ok")
