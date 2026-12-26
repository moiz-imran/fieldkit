#!/usr/bin/env python3
"""growth-evidence: gather one person's work into numbered evidence, then check review notes against it.

Standard library only. Reads local exports; never uses the network.

  growth-evidence.py collect --person LOGIN --authored a.json [--reviewed r.json] [--tickets t.csv]
                             --from YYYY-MM-DD --to YYYY-MM-DD [--out .growth]
      a.json and r.json are GitHub search results (gh api search/issues), as one response, a list of
      responses, or a list of items. t.csv is a tracker export with Key, Summary, Resolved and an optional
      URL column. Writes evidence.json and evidence.md: every item numbered E-001, E-002..., and a summary
      by month.
  growth-evidence.py check --evidence .growth/evidence.json --notes notes.md [--scale 5]
      Every claim in the notes cites evidence, every area describes behaviour before its score, and the
      notes stay off personal matters and character labels.
"""
import argparse, csv, json, re, statistics, sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

PERSONAL = re.compile(r"(?i)\b(health|medical|illness|sick|pregnan\w*|maternity|paternity|divorce\w*|religio\w*|"
                      r"disabilit\w*|therapy|diagnos\w*|mental|family (?:issue|problem)s?)\b")
LABELS = re.compile(r"(?i)\b(lazy|smart|genius|brilliant|attitude|personality|natural talent|rockstar|"
                    r"not a team player|difficult person)\b")
CITE = re.compile(r"\bE-\d{3}\b")


def day(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).date() if s else None


def items_from(path):
    data = json.loads(Path(path).read_text())
    pages = data if isinstance(data, list) else [data]
    out = []
    for p in pages:
        if isinstance(p, dict) and "items" in p:
            out.extend(p["items"])
        elif isinstance(p, dict) and "html_url" in p:
            out.append(p)
    return out


def repo_of(url):
    m = re.match(r"https://[^/]+/([^/]+/[^/]+)/", url or "")
    return m[1] if m else ""


def collect(a):
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    rows, seen = [], set()

    def add(kind, url, title, when, **extra):
        if url in seen or not when or not start <= when <= end:
            return
        seen.add(url)
        rows.append({"kind": kind, "url": url, "title": title.strip(), "date": when.isoformat(),
                     "repo": repo_of(url), **extra})

    for it in items_from(a.authored):
        if (it.get("user") or {}).get("login", "").lower() != a.person.lower():
            continue
        merged = day((it.get("pull_request") or {}).get("merged_at"))
        opened = day(it.get("created_at"))
        add("pr", it["html_url"], it.get("title", ""), merged or opened, merged=bool(merged),
            days_open=(merged - opened).days if merged and opened else None,
            comments=it.get("comments", 0), labels=[l.get("name", "") for l in it.get("labels", [])])
    if a.reviewed:
        for it in items_from(a.reviewed):
            if (it.get("user") or {}).get("login", "").lower() == a.person.lower():
                continue  # their own PR, not a review of someone else's
            add("review", it["html_url"], it.get("title", ""), day(it.get("closed_at") or it.get("updated_at")),
                author_is_person=False)
    if a.tickets:
        with open(a.tickets, newline="") as f:
            for r in csv.DictReader(f):
                when = r.get("Resolved") or r.get("resolved") or ""
                try:
                    d = date.fromisoformat(when[:10])
                except ValueError:
                    continue
                key = r.get("Key") or r.get("key") or ""
                add("ticket", r.get("URL") or r.get("url") or key, f"{key} {r.get('Summary', '')}", d)
    rows.sort(key=lambda r: (r["date"], r["url"]))
    for i, r in enumerate(rows, 1):
        r["id"] = f"E-{i:03}"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("*\n")
    meta = {"person": a.person, "from": a.start, "to": a.end}
    (out / "evidence.json").write_text(json.dumps({**meta, "items": rows}, indent=1) + "\n")
    (out / "evidence.md").write_text(render(meta, rows))
    k = Counter(r["kind"] for r in rows)
    print(f"{len(rows)} items for {a.person} from {a.start} to {a.end}: "
          f"{k['pr']} PRs, {k['review']} reviews of others' PRs, {k['ticket']} tickets. Wrote {out}/evidence.md")


def render(meta, rows):
    months = defaultdict(list)
    for r in rows:
        months[r["date"][:7]].append(r)
    lines = [f"# Evidence: {meta['person']}, {meta['from']} to {meta['to']}", "",
             "Counts describe activity, not quality. Read the items before you write about them.", "",
             "| Month | PRs merged | Median days to merge | Reviews given | Tickets resolved |", "|---|---|---|---|---|"]
    for m, rs in sorted(months.items()):
        merged = [r for r in rs if r["kind"] == "pr" and r.get("merged")]
        days = [r["days_open"] for r in merged if r.get("days_open") is not None]
        med = f"{statistics.median(days):g}" if days else "-"
        lines.append(f"| {m} | {len(merged)} | {med} | {sum(r['kind'] == 'review' for r in rs)} | "
                     f"{sum(r['kind'] == 'ticket' for r in rs)} |")
    repos = Counter(r["repo"] for r in rows if r["repo"])
    if repos:
        lines += ["", "Repos: " + ", ".join(f"{k} ({v})" for k, v in repos.most_common(8)) + "."]
    lines += ["", "## Items", "", "| ID | Date | Kind | Item |", "|---|---|---|---|"]
    for r in rows:
        title = r["title"].replace("|", "\\|")
        lines.append(f"| {r['id']} | {r['date']} | {r['kind']} | [{title}]({r['url']}) |")
    return "\n".join(lines) + "\n"


def check(a):
    ev = json.loads(Path(a.evidence).read_text())
    items = {r["id"]: r for r in ev["items"]}
    text = Path(a.notes).read_text()
    errs, warns, cited = [], [], []
    areas = re.split(r"^##\s+(.+)$", text, flags=re.M)
    if len(areas) < 3:
        errs.append("no areas; write one ## section per area, like ## Delivery")
    for title, body in zip(areas[1::2], areas[2::2]):
        title = title.strip()
        bullets, score_at, late_bullet = 0, None, False
        for n, ln in enumerate(body.splitlines()):
            s = ln.strip()
            sm = re.match(r"(?i)score:\s*(\S+)", s)
            if sm:
                if score_at is not None:
                    errs.append(f"{title}: more than one score")
                score_at = n
                v = re.match(r"(\d+)(?:\s*/\s*(\d+))?$", sm[1])
                if not v or not 1 <= int(v[1]) <= a.scale or (v[2] and int(v[2]) != a.scale):
                    errs.append(f"{title}: score must be 1 to {a.scale}, like Score: 3/{a.scale}")
                if bullets == 0:
                    errs.append(f"{title}: score comes before any behaviour; describe what they did first")
                continue
            if re.match(r"[-*]\s+\S", s):
                if score_at is not None and not late_bullet:
                    errs.append(f"{title}: behaviour after the score; describe first, then score")
                    late_bullet = True
                bullets += 1
                ids = CITE.findall(s)
                if not ids:
                    errs.append(f"{title}: no evidence cited: {s[2:72]}")
                for i in ids:
                    if i not in items:
                        errs.append(f"{title}: {i} is not in the evidence")
                    else:
                        cited.append(i)
        if score_at is None and bullets:
            errs.append(f"{title}: no score; end the area with Score: N/{a.scale}")
    for n, ln in enumerate(text.splitlines(), 1):
        for m in PERSONAL.finditer(ln):
            errs.append(f"line {n}: '{m[0]}' is a personal matter; keep it out of written evidence")
        for m in LABELS.finditer(ln):
            warns.append(f"line {n}: '{m[0]}' labels the person; describe what they did instead")
    if cited:
        start, end = date.fromisoformat(ev["from"]), date.fromisoformat(ev["to"])
        cut = end - (end - start) * 0.25
        late = sum(date.fromisoformat(items[i]["date"]) >= cut for i in cited)
        if late / len(cited) > 0.5:
            warns.append(f"{late} of {len(cited)} citations are from the last quarter of the period; "
                         "look at the earlier months too")
    unused = len(items) - len(set(cited))
    print(f"{len(set(cited))} of {len(items)} evidence items cited ({unused} unused).")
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
    c.add_argument("--person", required=True)
    c.add_argument("--authored", required=True)
    c.add_argument("--reviewed")
    c.add_argument("--tickets")
    c.add_argument("--from", dest="start", required=True)
    c.add_argument("--to", dest="end", required=True)
    c.add_argument("--out", default=".growth")
    k = sub.add_parser("check")
    k.add_argument("--evidence", default=".growth/evidence.json")
    k.add_argument("--notes", required=True)
    k.add_argument("--scale", type=int, default=5)
    a = ap.parse_args()
    {"collect": collect, "check": check}[a.command](a)


if __name__ == "__main__":
    main()
