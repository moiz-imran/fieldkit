#!/usr/bin/env python3
"""client-update: check a client status update against what actually merged, shipped and closed.

Standard library only. Reads local exports; never uses the network.

  client-update.py collect --merged prs.json [--releases rel.json] [--tickets t.csv]
                           --from YYYY-MM-DD --to YYYY-MM-DD [--internal ci,chore,build,test,refactor] [--out .client-update]
      prs.json is gh api search/issues results for merged PRs (one response, a list of pages, or a list of items).
      rel.json is gh api repos/OWNER/REPO/releases output. t.csv is a tracker export with Key, Summary,
      Resolved and URL. Each item gets an ID (U-01...) and is marked internal when its Conventional Commit
      type or a label says so (ci, chore, build, test, refactor, or a label like internal or autorelease).
  client-update.py check --items .client-update/items.json --update update.md [--omit U-04 ...] [--deny terms.txt]
      Every client-facing item is linked from the update (or omitted on purpose with --omit), every link to
      the repo or tracker is an item from the period, and nothing internal leaks: private hosts and addresses,
      tokens, TODO or WIP notes, and any term in the deny list.
"""
import argparse, csv, json, re, sys
from datetime import date, datetime
from pathlib import Path

CC = re.compile(r"^(\w+)(?:\(([^)]*)\))?!?:\s*(.+)$")
INTERNAL_LABELS = {"internal", "autorelease: tagged", "autorelease: pending", "dependencies", "ci", "chore"}
LEAKS = [
    (re.compile(r"\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)\b|\b[\w-]+\.(?:internal|local|lan|corp)\b"), "a private host"),
    (re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"), "a private address"),
    (re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[bp]-[\w-]{10,}"),
     "a token"),
    (re.compile(r"\b(?:TODO|FIXME|HACK|WIP|XXX)\b"), "an internal note"),
]
LINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)|<(https?://[^>\s]+)>|(?<![(<])(https?://[^\s)>\]]+)")


def day(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).date() if s else None


def load(path):
    data = json.loads(Path(path).read_text())
    pages = data if isinstance(data, list) else [data]
    out = []
    for p in pages:
        if isinstance(p, dict) and "items" in p:
            out.extend(p["items"])
        elif isinstance(p, dict):
            out.append(p)
    return out


def norm(url):
    return url.rstrip("/").split("#")[0]


def collect(a):
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    internal_types = {t.strip() for t in a.internal.split(",") if t.strip()}
    rows = []
    for it in load(a.merged):
        merged = day((it.get("pull_request") or {}).get("merged_at")) or day(it.get("closed_at"))
        if not merged or not start <= merged <= end:
            continue
        title, labels = it.get("title", "").strip(), {l.get("name", "").lower() for l in it.get("labels", [])}
        m = CC.match(title)
        kind = m[1].lower() if m else ""
        rows.append({"kind": "pr", "url": norm(it["html_url"]), "title": title, "date": merged.isoformat(),
                     "type": kind, "internal": kind in internal_types or bool(labels & INTERNAL_LABELS)})
    if a.releases:
        for it in load(a.releases):
            pub = day(it.get("published_at"))
            if pub and start <= pub <= end and not it.get("draft"):
                rows.append({"kind": "release", "url": norm(it["html_url"]), "title": it.get("name") or it.get("tag_name", ""),
                             "date": pub.isoformat(), "type": "release", "internal": bool(it.get("prerelease"))})
    if a.tickets:
        with open(a.tickets, newline="") as f:
            for r in csv.DictReader(f):
                try:
                    d = date.fromisoformat((r.get("Resolved") or "")[:10])
                except ValueError:
                    continue
                if start <= d <= end and r.get("URL"):
                    rows.append({"kind": "ticket", "url": norm(r["URL"]), "title": f"{r.get('Key', '')} {r.get('Summary', '')}".strip(),
                                 "date": d.isoformat(), "type": "ticket",
                                 "internal": (r.get("Internal") or "").strip().lower() in ("yes", "true", "1")})
    rows.sort(key=lambda r: (r["date"], r["url"]))
    for i, r in enumerate(rows, 1):
        r["id"] = f"U-{i:02}"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("*\n")
    (out / "items.json").write_text(json.dumps({"from": a.start, "to": a.end, "items": rows}, indent=1) + "\n")
    lines = [f"# Items, {a.start} to {a.end}", "", "| ID | Date | Kind | Client-facing | Item |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['date']} | {r['kind']} | {'no' if r['internal'] else 'yes'} | "
                     f"[{r['title'].replace('|', '/')}]({r['url']}) |")
    (out / "items.md").write_text("\n".join(lines) + "\n")
    facing = sum(not r["internal"] for r in rows)
    print(f"{len(rows)} items from {a.start} to {a.end}: {facing} client-facing, {len(rows) - facing} internal. "
          f"Wrote {out}/items.md")


def check(a):
    data = json.loads(Path(a.items).read_text())
    items = data["items"]
    by_url = {r["url"]: r for r in items}
    ids = {r["id"] for r in items}
    text = Path(a.update).read_text()
    errs, warns = [], []
    omit = set(a.omit or [])
    for o in omit - ids:
        errs.append(f"--omit {o}: no such item")
    hosts = {re.match(r"https?://([^/]+/[^/]+/[^/]+)", r["url"])[1] for r in items
             if re.match(r"https?://([^/]+/[^/]+/[^/]+)", r["url"])}
    linked = set()
    for n, ln in enumerate(text.splitlines(), 1):
        for m in LINK.finditer(ln):
            url = norm(m[2] or m[3] or m[4])
            if url in by_url:
                linked.add(by_url[url]["id"])
                if by_url[url]["internal"]:
                    warns.append(f"line {n}: {by_url[url]['id']} is internal ({by_url[url]['title'][:50]}); "
                                 "keep it only if the client cares")
            elif any(url.startswith("https://" + h) or url.startswith("http://" + h) for h in hosts) and \
                    re.search(r"/(pull|issues|browse|releases)/", url):
                errs.append(f"line {n}: {url} is not an item from {data['from']} to {data['to']}")
        for pat, what in LEAKS:
            for m in pat.finditer(ln):
                errs.append(f"line {n}: '{m[0]}' looks like {what}")
    if a.deny:
        terms = [t.strip() for t in Path(a.deny).read_text().splitlines() if t.strip() and not t.startswith("#")]
        for n, ln in enumerate(text.splitlines(), 1):
            for t in terms:
                if re.search(r"(?i)(?<!\w)%s(?!\w)" % re.escape(t), ln):
                    errs.append(f"line {n}: '{t}' is on the deny list")
    for r in items:
        if not r["internal"] and r["id"] not in linked and r["id"] not in omit:
            errs.append(f"{r['id']} is client-facing and not in the update: {r['title'][:70]} ({r['url']})")
    for b in re.findall(r"^\s*[-*]\s+(.+)$", text, re.M):
        if not LINK.search(b) and len(b.split()) > 4:
            warns.append(f"bullet with no link: {b[:70]}")
    facing = [r for r in items if not r["internal"]]
    print(f"{len(linked & {r['id'] for r in facing})} of {len(facing)} client-facing items linked, {len(omit)} omitted on purpose.")
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("FAIL:", e)
    if errs:
        sys.exit(1)
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--merged", required=True)
    c.add_argument("--releases")
    c.add_argument("--tickets")
    c.add_argument("--from", dest="start", required=True)
    c.add_argument("--to", dest="end", required=True)
    c.add_argument("--internal", default="ci,chore,build,test,refactor,style")
    c.add_argument("--out", default=".client-update")
    k = sub.add_parser("check")
    k.add_argument("--items", default=".client-update/items.json")
    k.add_argument("--update", required=True)
    k.add_argument("--omit", action="append")
    k.add_argument("--deny")
    a = ap.parse_args()
    {"collect": collect, "check": check}[a.command](a)


if __name__ == "__main__":
    main()
