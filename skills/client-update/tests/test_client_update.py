"""End-to-end check: python3 -I tests/test_client_update.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/client-update.py"
run = lambda *a: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True)
U = "https://github.com/acme/app"


def pr(n, title, merged, labels=()):
    return {"html_url": f"{U}/pull/{n}", "title": title, "closed_at": merged + "T12:00:00Z",
            "labels": [{"name": l} for l in labels], "pull_request": {"merged_at": merged + "T12:00:00Z"}}


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    prs = [{"items": [pr(1, "feat: export to CSV", "2026-03-02"), pr(2, "ci: cache node modules", "2026-03-03"),
                      pr(3, "fix(api): handle empty carts", "2026-03-04"), pr(4, "Bump lodash", "2026-03-04", ["dependencies"])]},
           {"items": [pr(5, "feat: too early", "2026-02-20"), pr(6, "docs: setup guide", "2026-03-06")]}]
    (t / "prs.json").write_text(json.dumps(prs))
    (t / "rel.json").write_text(json.dumps([
        {"html_url": f"{U}/releases/tag/v1.2.0", "name": "v1.2.0", "published_at": "2026-03-05T09:00:00Z", "draft": False, "prerelease": False},
        {"html_url": f"{U}/releases/tag/v1.3.0-rc1", "name": "v1.3.0-rc1", "published_at": "2026-03-06T09:00:00Z", "draft": False, "prerelease": True}]))
    (t / "t.csv").write_text("Key,Summary,Resolved,URL,Internal\nAPP-9,Customer can't log in,2026-03-05,https://track.example.com/browse/APP-9,\n"
                             "OPS-2,Rotate staging keys,2026-03-05,https://track.example.com/browse/OPS-2,yes\n")
    out = t / "cu"
    r = run("collect", "--merged", str(t / "prs.json"), "--releases", str(t / "rel.json"), "--tickets", str(t / "t.csv"),
            "--from", "2026-03-01", "--to", "2026-03-07", "--out", str(out))
    assert r.returncode == 0 and "9 items" in r.stdout and "5 client-facing, 4 internal" in r.stdout, r.stdout
    items = {i["id"]: i for i in json.loads((out / "items.json").read_text())["items"]}
    facing = sorted(i["title"] for i in items.values() if not i["internal"])
    assert facing == ["APP-9 Customer can't log in", "docs: setup guide", "feat: export to CSV",
                      "fix(api): handle empty carts", "v1.2.0"], facing

    good = f"""# Week of March 2

- CSV export is live ([#1]({U}/pull/1)), in [v1.2.0]({U}/releases/tag/v1.2.0).
- Empty carts no longer error ([#3]({U}/pull/3)), which closes [APP-9](https://track.example.com/browse/APP-9).
"""
    (t / "good.md").write_text(good)
    r = run("check", "--items", str(out / "items.json"), "--update", str(t / "good.md"))
    assert r.returncode == 1 and "is client-facing and not in the update: docs: setup guide" in r.stdout, r.stdout
    docs_id = next(k for k, v in items.items() if v["title"] == "docs: setup guide")
    r = run("check", "--items", str(out / "items.json"), "--update", str(t / "good.md"), "--omit", docs_id)
    assert r.returncode == 0 and "5 of 5" not in r.stdout and "4 of 5 client-facing items linked, 1 omitted" in r.stdout, r.stdout

    (t / "deny.txt").write_text("# other clients\nGlobex\n")
    bad = good + f"""- Also tidied CI ([#2]({U}/pull/2)) and an older fix ([#5]({U}/pull/5)).
- WIP: staging is at http://api.staging.internal and 10.0.4.12, key sk-live-abcdefghijklmnop1234.
- Same approach we used for Globex.
"""
    (t / "bad.md").write_text(bad)
    r = run("check", "--items", str(out / "items.json"), "--update", str(t / "bad.md"), "--deny", str(t / "deny.txt"),
            "--omit", docs_id, "--omit", "U-99")
    assert r.returncode == 1
    for want in ("is internal (ci: cache node modules)", f"{U}/pull/5 is not an item from 2026-03-01", "'WIP' looks like an internal note",
                 "looks like a private host", "'10.0.4.12' looks like a private address", "looks like a token",
                 "'Globex' is on the deny list", "--omit U-99: no such item", "bullet with no link: Same approach"):
        assert want in r.stdout, (want, r.stdout)
print("ok")
