"""End-to-end check: python3 -I tests/test_arch_docs.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts/arch-docs.py"
run = lambda *a, **k: subprocess.run([sys.executable, "-I", str(S), *a], capture_output=True, text=True, **k)
sh = lambda *a, cwd: subprocess.run(a, cwd=cwd, check=True, capture_output=True)

with tempfile.TemporaryDirectory() as t:
    t = Path(t); svc = t / "orders-api"; svc.mkdir()
    sh("git", "init", "-q", "-b", "main", cwd=svc)
    (svc / "svc.py").write_text("import os\n\ndef cancel_order(o):\n    return o\n")
    sh("git", "add", ".", cwd=svc); sh("git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "1", cwd=svc)
    d = t / "orders-docs"
    r = run("init", "--dir", str(d), "--title", "Orders", "--service", f"orders-api={svc}=https://example.com/acme/orders-api")
    assert r.returncode == 0, r.stderr
    cfg = json.loads((d / "arch-docs.json").read_text()); cfg["services"][0]["ref"] = "main"
    (d / "arch-docs.json").write_text(json.dumps(cfg))
    assert run("check", "--dir", str(d)).returncode == 1  # no pin yet
    assert run("check", "--docs-only", "--dir", str(d)).returncode == 0  # CI: no pins or repos needed
    assert (d / "arch-docs/scripts/arch-docs.py").exists() and (d / ".github/workflows/docs-check.yml").exists()
    assert run("pin", "--dir", str(d)).returncode == 0
    (d / "05-building-block-view/index.md").write_text("# Blocks\n\nCancel is orders-api:svc.py:3-4 and `orders-api:svc.py cancel_order`.\n")
    (d / "11-risks-and-technical-debt/index.md").write_text("# Risks\n\n| ID | Risk |\n|---|---|\n| RISK-01 | x |\n")
    r = run("check", "--dir", str(d)); assert r.returncode == 0, r.stdout
    # failures: bad line, duplicate gap, secret, broken link
    (d / "10-quality-requirements/index.md").write_text("# Q\n\norders-api:svc.py:2 [x](nope.md)\n\n| RISK-01 | dup |\n\nkey AKIAABCDEFGHIJKLMNOP\n")
    out = run("check", "--dir", str(d)).stdout
    for want in ("blank line", "nope.md", "RISK-01 defined 2", "secret"):
        assert want in out, (want, out)
    out = run("check", "--docs-only", "--dir", str(d)).stdout
    assert "blank line" not in out and "nope.md" in out, out
    (d / "10-quality-requirements/index.md").write_text("# Q\n\nEmpty because: no targets agreed.\n")
    # code moves down two lines; repin follows it
    (svc / "svc.py").write_text("import os\nimport re\nimport sys\n\ndef cancel_order(o):\n    return o\n")
    sh("git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qam", "2", cwd=svc)
    r = run("repin", "--dir", str(d), "--write"); assert r.returncode == 0, r.stderr
    assert "orders-api:svc.py:5-6" in (d / "05-building-block-view/index.md").read_text(), r.stdout
    assert run("check", "--dir", str(d)).returncode == 0
    r = run("build", "--dir", str(d)); assert r.returncode == 0, r.stdout + r.stderr
    html = "".join(p.read_text() for p in (d / "site").rglob("*.html"))
    assert "https://example.com/acme/orders-api/blob/" in html and "#L5-L6" in html
    assert "<code>orders-api:svc.py:5-6</code></a>" in html  # code span inside the link renders
    site = d / "site"
    assert not (site / "_health").exists() and not (site / "README.html").exists()
    assert (site / "docs/05-building-block-view/index.html").exists() and "Requirements overview" in (site / "index.html").read_text()
    assert (d / "arch-docs.json").exists() and not (site / "arch-docs.json").exists()
    nav = (site / "assets/nav.js").read_text()
    assert "1. Introduction and goals" in nav and "12. Glossary" in nav and nav.count("12. Glossary") == 1
    assert "Documentation health" not in nav and "Home" not in nav  # an architecture site, not a gap report
    page = (site / "docs/09-architecture-decisions/index.html").read_text()
    assert 'class="kicker">' not in page or "9. Architecture decisions" in page  # an index page has no section kicker
    blocks = (site / "docs/05-building-block-view/index.html").read_text()
    assert "Built " in blocks and "orders-api " in blocks  # footer names the pinned commit
    # build needs the doc-site skill; a wrong path stops with a clear message
    r = run("build", "--dir", str(d), "--doc-site", str(t / "missing.py"))
    assert r.returncode != 0 and "doc-site" in r.stderr, r.stderr
    # the names before 1.1.0 still work: archdocs.json, the archdocs/ stub script and --docsite
    (d / "arch-docs.json").rename(d / "archdocs.json")
    assert run("check", "--dir", str(d)).returncode == 0
    assert run("init", "--dir", str(d), "--title", "Again").returncode != 0  # the old config counts as existing
    assert run("pin", "--dir", str(d)).returncode == 0 and not (d / "arch-docs.json").exists()  # saves back to the old file
    old = Path(__file__).resolve().parents[2] / "archdocs/scripts/archdocs.py"
    r = subprocess.run([sys.executable, "-I", str(old), "check", "--dir", str(d)], capture_output=True, text=True)
    assert r.returncode == 0 and "now arch-docs" in r.stderr, r.stdout + r.stderr
    r = run("build", "--dir", str(d), "--docsite", str(t / "missing.py"))
    assert r.returncode != 0 and "missing.py" in r.stderr, r.stderr
print("ok")
