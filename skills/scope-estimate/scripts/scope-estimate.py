#!/usr/bin/env python3
"""scope-estimate: check an estimate written from a scope document, and total its ranges.

Standard library only. Reads two local Markdown or text files; never uses the network.

  scope-estimate.py lines --scope SCOPE.md                      number the scope's requirement lines (S-01, S-02...)
  scope-estimate.py check --scope SCOPE.md --estimate EST.md [--day-rate N --currency C]
                                                                check coverage, ranges and maths; print the totals

Every requirement line in the scope must be covered by a work item, or listed under Out of scope or Questions.
Work that serves the whole project (setup, QA, launch) says "shared" in Covers.
"""
import argparse, math, re, sys
from pathlib import Path

SECTIONS = ["Work items", "Out of scope", "Questions for the client", "Totals"]
REQ = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.+)$")
REF = re.compile(r"\bS-\d{2,3}\b")


def requirements(scope_text):
    """Each bullet or numbered line in the scope is one requirement, numbered in order."""
    out, in_code = [], False
    for n, ln in enumerate(scope_text.splitlines(), 1):
        if ln.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else REQ.match(ln)
        if m and len(m[1].split()) >= 3:
            out.append({"ref": f"S-{len(out) + 1:02}", "line": n, "text": m[1].strip()})
    return out


def sections(text):
    out, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"##\s+(.+?)\s*$", ln)
        if m:
            cur = m[1]
            out[cur] = []
        elif cur:
            out[cur].append(ln)
    return out


def cells(ln):
    return [c.strip() for c in ln.strip().strip("|").split("|")]


def num(s):
    try:
        v = float(s.replace(",", ""))
    except ValueError:
        return None
    return v if v >= 0 else None


def cmd_lines(a):
    for r in requirements(Path(a.scope).read_text()):
        print(f"{r['ref']}  line {r['line']:<4} {r['text']}")


def cmd_check(a):
    reqs = requirements(Path(a.scope).read_text())
    refs = {r["ref"] for r in reqs}
    text = Path(a.estimate).read_text()
    secs = sections(text)
    errs, warns = [], []
    for s in SECTIONS:
        if s not in secs:
            errs.append(f"missing section: ## {s}")

    rows = [cells(l) for l in secs.get("Work items", []) if l.strip().startswith("|")]
    rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    items = []
    if rows:
        head = [h.lower() for h in rows[0]]
        want = ["id", "item", "covers", "assumption", "low", "likely", "high"]
        if [h.split(" (")[0] for h in head[:7]] != want:
            errs.append("work items columns must start: ID | Item | Covers | Assumption | Low | Likely | High")
        seen = set()
        for r in rows[1:]:
            rid = r[0] if r else "?"
            if not re.fullmatch(r"E-\d{2,3}", rid):
                errs.append(f"row {rid!r}: ID must look like E-01")
            if rid in seen:
                errs.append(f"{rid}: ID used twice")
            seen.add(rid)
            if len(r) < 7:
                errs.append(f"{rid}: fewer than 7 cells")
                continue
            cov = set(REF.findall(r[2]))
            if not cov and r[2].lower() != "shared":
                errs.append(f"{rid}: covers no scope line; name one like S-03")
            for c in cov - refs:
                errs.append(f"{rid}: {c} is not a line in the scope")
            if not r[3] or r[3] in ("-", "n/a", "none"):
                errs.append(f"{rid}: no assumption; every estimate rests on one")
            lo, ml, hi = num(r[4]), num(r[5]), num(r[6])
            if None in (lo, ml, hi):
                errs.append(f"{rid}: low, likely and high must be numbers of days")
                continue
            if not lo <= ml <= hi:
                errs.append(f"{rid}: needs low <= likely <= high, got {r[4]}, {r[5]}, {r[6]}")
                continue
            if lo == 0:
                errs.append(f"{rid}: low is 0; drop the item or give it a real low")
            elif hi / lo > 4:
                warns.append(f"{rid}: high is {hi / lo:.0f}x low; split the item or turn the unknown into a question")
            items.append({"id": rid, "covers": cov, "lo": lo, "ml": ml, "hi": hi})
        if not items and len(rows) < 2:
            errs.append("work items table has no rows")
    elif "Work items" in secs:
        errs.append("work items section has no table")

    # coverage: every requirement is estimated, out of scope or a question
    covered = set().union(*(i["covers"] for i in items)) if items else set()
    parked = set(REF.findall("\n".join(secs.get("Out of scope", []) + secs.get("Questions for the client", []))))
    for c in parked - refs:
        errs.append(f"{c} under Out of scope or Questions is not a line in the scope")
    for r in reqs:
        if r["ref"] not in covered | parked:
            errs.append(f"{r['ref']} (scope line {r['line']}) is not estimated, out of scope or a question: {r['text'][:70]}")
    qs = [l for l in secs.get("Questions for the client", []) if REQ.match(l)]
    if "Questions for the client" in secs and not qs:
        warns.append("no questions for the client; a real scope always leaves some")

    # totals: three-point (PERT) per item, summed; the spread adds as variance
    mean = sum((i["lo"] + 4 * i["ml"] + i["hi"]) / 6 for i in items)
    sd = math.sqrt(sum(((i["hi"] - i["lo"]) / 6) ** 2 for i in items))
    p50, p80, p90 = mean, mean + 0.84 * sd, mean + 1.28 * sd
    stated = re.findall(r"(?i)\b(P50|P80|P90)\b[^\d]{0,20}(\d[\d,.]*\d|\d)", "\n".join(secs.get("Totals", [])))
    for label, val in stated:
        calc = {"p50": p50, "p80": p80, "p90": p90}[label.lower()]
        v = num(val)
        if v is None or abs(v - calc) > max(0.5, 0.02 * calc):
            errs.append(f"Totals says {label.upper()} {val} days; the items give {calc:.1f}")
    missing = [p for p in ("P50", "P80", "P90") if p not in {l.upper() for l, _ in stated}]
    if items and "Totals" in secs and missing:
        errs.append(f"Totals must state {', '.join(missing)} in days; run check and copy them in")

    print(f"{len(items)} items cover {len(covered)} of {len(reqs)} scope lines; {len(parked)} parked as out of scope or questions.")
    if items:
        line = f"Totals: P50 {p50:.1f} days, P80 {p80:.1f}, P90 {p90:.1f} (sum of likely {sum(i['ml'] for i in items):.1f}, every item at its high {sum(i['hi'] for i in items):.1f})."
        if a.day_rate:
            line += (f" At {a.day_rate:,.0f} {a.currency}/day: P50 {p50 * a.day_rate:,.0f}, "
                     f"P80 {p80 * a.day_rate:,.0f}, P90 {p90 * a.day_rate:,.0f} {a.currency}.")
        print(line)
    for w in warns:
        print("warn:", w)
    if errs:
        for e in errs:
            print("FAIL:", e)
        sys.exit(1)
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["lines", "check"])
    ap.add_argument("--scope", required=True)
    ap.add_argument("--estimate")
    ap.add_argument("--day-rate", type=float)
    ap.add_argument("--currency", default="USD")
    a = ap.parse_args()
    if a.command == "check" and not a.estimate:
        ap.error("check needs --estimate")
    {"lines": cmd_lines, "check": cmd_check}[a.command](a)


if __name__ == "__main__":
    main()
