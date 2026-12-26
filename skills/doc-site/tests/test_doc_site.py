"""Self-check for doc-site. Run: python3 -I tests/test_doc_site.py  (no test framework needed)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("doc_site", HERE.parent / "scripts" / "doc-site.py")
ds = importlib.util.module_from_spec(_spec)
sys.modules["doc_site"] = ds
_spec.loader.exec_module(ds)


def test_helpers():
    assert ds.gmatch("a/b/adr/x.md", ["**/adr/**"]) and ds.gmatch("adr/x.md", ["**/adr/**"])
    assert ds.gmatch("README.md", ["**/README.md"]) and not ds.gmatch("a/b.txt", ["**/*.md"])
    fm, body, n = ds.split_front_matter("---\nID: ADR-0001\nTags: [a, \"b c\"]\nowners:\n  - x\n  - y\n---\n# T\n")
    assert fm == {"id": "ADR-0001", "tags": ["a", "b c"], "owners": ["x", "y"]} and body == "# T\n" and n == 7
    assert ds.remote_web("git@github.com:org/repo.git") == "https://github.com/org/repo"
    assert ds.remote_web("https://user:tok@gitlab.com/g/r.git") == "https://gitlab.com/g/r"


def test_html_to_md():
    raw = ("<html><head><title>ENG : Payments</title></head><body><div id='header'>chrome</div>"
           "<div id='main-content'><h2>Flow</h2><p>Use <b>retries</b> <a href='Other_1.html'>see</a></p>"
           "<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>x|y</td></tr></table>"
           "<ul><li>one<ul><li>two</li></ul></li></ul><dl><dt>Term</dt><dd><p>Def</p><p>more</p></dd></dl>"
           "<pre>code\n  kept</pre></div><p>Last modified on Jan 05, 2024</p></body></html>")
    md, meta = ds.html_to_md(raw.replace("<p>Last", "<p>last modified on Jan 05, 2024 <p>Last"), "x")
    assert md.startswith("# Payments") and "chrome" not in md, md
    assert "## Flow" in md and "**retries**" in md and "[see](Other_1.html)" in md
    assert "| A | B |" in md and "x\\|y" in md
    assert "- one\n  - two" in md and "Term\n: Def more" in md and "```\ncode\n  kept\n```" in md
    assert meta["updated"] == "2024-01-05"


def make_project(tmp):
    repo = tmp / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "svc").mkdir()
    (repo / "package.json").write_text('{"name": "demo"}')
    (repo / "svc" / "package.json").write_text('{"name": "@x/orders"}')
    (repo / ".env.example").write_text("DB_URL=\nSECRET_TOKEN=\n")
    (repo / "README.md").write_text("# Demo\n\nSee [arch](docs/architecture.md), [gone](nope.md) and ADR-0001, ADR-0009.\n"
                                    "Configure DB_URL. TODO: write more.\n")
    (repo / "docs" / "architecture.md").write_text(
        "---\nstatus: Accepted\n---\n# Architecture\n\nThe orders service follows ADR-0001. KMS and HSM are used, "
        "and KMS holds keys while HSM signs.\n\n| ID | Rule |\n|---|---|\n| RL-001 | Always encrypt |\n\n"
        "1. first\n   - nested `RL-001` in code\n2. second\n\n- [ ] open task\n\n> [!WARNING]\n> Careful **now**\n\n"
        "```mermaid\ngraph TD; A-->B\n```\n\nSee [x][ref] and https://example.com/path.\n\n[ref]: https://example.org\n"
        "<script>alert(1)</script><img src=x onerror=alert(1)>[bad](javascript:alert(1))\n")
    (repo / "docs" / "adr" / "0001-first.md").write_text(
        "# ADR-0001: First\n\n## Status\nAccepted\n\n## Context\nHSM and KMS matter. RL-001 applies.\n\n## Decision\nDo it.\n")
    (repo / "docs" / "glossary.md").write_text("# Glossary\n\n| Term | Definition |\n|---|---|\n| KMS | Key service |\n")
    return repo


def test_end_to_end():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        repo = make_project(tmp)
        cfg_path = tmp / "ws" / "doc-site.json"
        ds.main(["init", "--config", str(cfg_path), "--source", str(repo)])
        cfg = json.loads(cfg_path.read_text())
        cfg["ids"].append({"name": "Rule", "pattern": r"RL-\d{3}", "expect_refs": True})
        cfg_path.write_text(json.dumps(cfg))
        ds.main(["all", "--config", str(cfg_path)])
        ws = cfg_path.parent
        gaps = json.loads((ws / "gaps.json").read_text())["gaps"]
        by = {}
        for g in gaps:
            by.setdefault(g["category"], []).append(g)
        assert [g["title"] for g in by["broken-link"]] == ["Broken link: nope.md"], by.get("broken-link")
        assert by["undefined-id"][0]["title"].startswith("ADR-0009"), by.get("undefined-id")
        assert any("Consequence" in g["title"] or "consequence" in g["title"] for g in by["missing-section"])
        assert any("TODO" in g["title"] for g in by["open-item"])
        assert any("SECRET_TOKEN" in g["detail"] for g in by["undocumented-config"])
        assert any("HSM" in g["title"] for g in by["undefined-term"]) and not any("KMS" in g["title"] for g in by["undefined-term"])
        assert any("@x/orders" in g["title"] for g in by["component-no-readme"])
        assert "unsafe-link" in by
        page = (ws / "site" / "repo" / "docs" / "architecture.html").read_text()
        assert '<a class="idref" href="adr/0001-first.html" title="First">ADR-0001</a>' in page
        assert '<tr id="RL-001">' in page and "<code>RL-001</code>" in page
        assert "<ol><li>first\n<ul><li>nested" in page and 'class="task"' in page and 'callout warning' in page
        assert '<pre class="mermaid">' in page and 'href="https://example.org"' in page and 'href="https://example.com/path"' in page
        assert "<script>" not in page.split("<article")[1].split("</article>")[0] and "onerror" not in page and 'href="javascript' not in page
        assert "<li>second</li>" in page
        readme = (ws / "site" / "repo" / "README.html").read_text()
        assert 'class="broken" title="Broken link: nope.md"' in readme and 'href="docs/architecture.html"' in readme
        for name in ("index.html", "_health/gaps.html", "_health/ids.html", "_health/sources.html",
                     "assets/nav.js", "assets/search.js", "assets/terms.js", "assets/site.css", "assets/site.js"):
            assert (ws / "site" / name).exists(), name
        r = subprocess.run(["node", "--check", str(ws / "site" / "assets" / "site.js")], capture_output=True, text=True)
        assert r.returncode in (0, 127) or "not found" in r.stderr, r.stderr


def test_review_regressions():
    md, _ = ds.html_to_md("<main><p>&lt;script&gt;x&lt;/script&gt; a*b*</p><pre>```\nin\n```</pre></main>", "t")
    assert "\\<script\\>" in md and "a\\*b\\*" in md and "````\n```\nin\n```\n````" in md, md
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = tmp / "src"
        (src / "service").mkdir(parents=True)
        (tmp / "outside.png").write_text("PRIVATE SENTINEL")
        (src / "leak.png").symlink_to(tmp / "outside.png")
        (src / "README.md").write_text("# Main\n\n[setext](setext.md) [evil](evil.md) [service](service/README.md)\n")
        (src / "evil.md").write_text("---\nsource_url: javascript:alert(1)\n---\n# Evil\n\n[r] and [missing][r2]\n\n"
                                     "[r]: README.md\n[r2]: absent.md\n")
        (src / "service" / "README.md").write_text("# Service\n")
        (src / "setext.md").write_text("ADR-7: Decision\n==============\n\nContext\n-------\n\nText.\n")
        cfg_path = tmp / "ws" / "doc-site.json"
        ds.main(["init", "--config", str(cfg_path), "--source", str(src)])
        cfg = json.loads(cfg_path.read_text())
        cfg["ids"] = [{"name": "ADR", "pattern": r"ADR-\d+"}]
        cfg["kinds"]["service"] = {"match": ["**/service/README.md"], "require": ["owner"]}
        cfg_path.write_text(json.dumps(cfg))
        ds.main(["all", "--config", str(cfg_path)])
        ws = cfg_path.parent
        assert not (ws / "corpus" / "src" / "leak.png").exists() and "PRIVATE" not in "".join(
            p.read_text(errors="ignore") for p in (ws / "site").rglob("*") if p.is_file())
        evil = (ws / "site" / "src" / "evil.html").read_text()
        assert "javascript:" not in evil and 'href="README.html"' in evil, evil
        gaps = json.loads((ws / "gaps.json").read_text())["gaps"]
        assert any(g["title"] == "Broken link: absent.md" for g in gaps), gaps
        assert any(g["category"] == "missing-section" and g["page"] == "src/service/README.md" for g in gaps)
        site = ds.Site(ds.load_config(cfg_path))
        setext = site.by_rel["src/setext.md"]
        assert setext.title == "ADR-7: Decision" and "ADR-7" in site.defs and (2, "Context", 3) in setext.headings


def adr_page(site):
    return (site / "docs" / "09-architecture-decisions" / "0001-x.html").read_text()


def test_folders_layout():
    """"nav": "folders" with "health": false: an architecture site, as arch-docs builds it."""
    assert ds.folder_label("09-architecture-decisions") == "9. Architecture decisions"
    assert ds.folder_label("runbooks") == "Runbooks"
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = tmp / "staged"
        for f in ("01-introduction-and-goals", "09-architecture-decisions", "12-glossary"):
            (src / f).mkdir(parents=True)
        (src / "01-introduction-and-goals" / "index.md").write_text("# Introduction\n\nThe goals. See ADR-0001.\n")
        (src / "09-architecture-decisions" / "index.md").write_text("# Decisions\n\nThe register.\n")
        (src / "09-architecture-decisions" / "0001-x.md").write_text("# ADR-0001: Use files\n\nA receipt is kept.\n")
        (src / "12-glossary" / "index.md").write_text("# Glossary\n\n| Term | Meaning |\n|---|---|\n| receipt | proof |\n")
        cfg_path = tmp / "doc-site.json"
        cfg_path.write_text(json.dumps({"title": "Orders", "home": "staged/01-introduction-and-goals/index.md",
                                        "sources": [{"path": "staged", "label": "docs", "type": "docs",
                                                     "git_dates": False}],
                                        "ids": [{"name": "ADR", "pattern": r"ADR-\d{4}"}], "nav": "folders",
                                        "health": False, "footer": "orders-api 1234567"}))
        ds.main(["ingest", "--config", str(cfg_path)])
        ds.main(["build", "--config", str(cfg_path)])
        site = tmp / "site"
        nav = json.loads((site / "assets" / "nav.js").read_text().split("=", 1)[1].rstrip(";\n"))
        assert [n["t"] for n in nav] == ["1. Introduction and goals", "9. Architecture decisions", "12. Glossary"], nav
        assert not (site / "_health").exists()
        home = (site / "index.html").read_text()
        assert "The goals." in home and 'class="stats"' not in home and "orders-api 1234567" in home
        assert '<base href="docs/01-introduction-and-goals/">' in home and "Broken link" not in home, home
        assert 'href="../09-architecture-decisions/0001-x.html"' in home and "Source:" not in adr_page(site)
        adr = (site / "docs" / "09-architecture-decisions" / "0001-x.html").read_text()
        assert 'class="kicker">9. Architecture decisions<' in adr
        assert "receipt" in (site / "assets" / "terms.js").read_text()  # 12-glossary/index.md counts as a glossary


def test_old_default_config():
    """With no --config, a workspace made before 1.1.0 (.docsite/docsite.json) is still found."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "repo"; src.mkdir(); (src / "README.md").write_text("# Repo\n\nHello.\n")
        script = HERE.parent / "scripts" / "doc-site.py"
        old = tmp / ".docsite"; old.mkdir()
        (old / "docsite.json").write_text(json.dumps({"title": "Old", "sources": [{"path": "../repo", "label": "repo"}]}))
        r = subprocess.run([sys.executable, "-I", str(script), "ingest"], cwd=tmp, capture_output=True, text=True)
        assert r.returncode == 0 and (old / "corpus").exists() and not (tmp / ".doc-site").exists(), r.stdout + r.stderr
        old2 = HERE.parents[1] / "docsite" / "scripts" / "docsite.py"
        r = subprocess.run([sys.executable, "-I", str(old2), "gaps"], cwd=tmp, capture_output=True, text=True)
        assert r.returncode == 0 and "now doc-site" in r.stderr, r.stdout + r.stderr


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
