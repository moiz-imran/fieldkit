#!/usr/bin/env python3
"""break-it: gate an eval set that agents drafted and then tried to break, and run it against a command.

Standard library only. Never calls a model or the network itself: `run` executes the command you give it.

  break-it.py gate --cases cases.jsonl [--attacks attacks.jsonl] [--out D]   check the set, keep the survivors
  break-it.py run  --cases D/eval.jsonl --cmd "COMMAND" [--out D] [--timeout S]   score COMMAND on every case

A case is one JSON object per line:
  {"id": "T-001", "input": "...", "kind": "normal|edge|adversarial", "why": "what it tests",
   "expect": {"label": "billing"} | {"contains": [...], "not_contains": [...], "regex": "..."},
   "options": ["..."], "answer": 2}          # options and answer only for multiple choice

An attack is one JSON object per line, from a second agent that tried to break each case:
  {"id": "T-001", "verdict": "keep|fix|drop", "reason": "...", "fixed": {...case fields to replace...}}
"""
import argparse, collections, json, re, shlex, subprocess, sys, time
from pathlib import Path

KINDS = {"normal", "edge", "adversarial"}
VERDICTS = {"keep", "fix", "drop"}


def load_jsonl(path):
    rows, errs = [], []
    for n, ln in enumerate(Path(path).read_text().splitlines(), 1):
        if not ln.strip():
            continue
        try:
            rows.append(json.loads(ln))
        except ValueError as e:
            errs.append(f"{path}:{n}: not JSON ({e.msg})")
    return rows, errs


def words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


def shingles(text, k=3):
    w = words(text)
    return {" ".join(w[i:i + k]) for i in range(max(1, len(w) - k + 1))} if w else set()


def similarity(a, b):
    """The higher of word overlap and three-word phrase overlap, from 0 to 1."""
    jac = lambda x, y: len(x & y) / len(x | y) if x and y else 0.0
    return max(jac(set(words(a)), set(words(b))), jac(shingles(a), shingles(b)))


def validate(case):
    errs = []
    cid = case.get("id")
    if not isinstance(cid, str) or not cid:
        return ["a case has no id"]
    if not str(case.get("input", "")).strip():
        errs.append(f"{cid}: empty input")
    if case.get("kind") not in KINDS:
        errs.append(f"{cid}: kind must be normal, edge or adversarial")
    if not str(case.get("why", "")).strip():
        errs.append(f"{cid}: no why (what the case tests)")
    exp = case.get("expect")
    if "options" in case:
        opts, ans = case.get("options"), case.get("answer")
        if not isinstance(opts, list) or len(opts) < 2 or not isinstance(ans, int) or not 0 <= ans < len(opts):
            errs.append(f"{cid}: options need a list of 2 or more and an answer index inside it")
    elif not isinstance(exp, dict) or not ({"label", "contains", "not_contains", "regex"} & set(exp)):
        errs.append(f"{cid}: expect needs label, contains, not_contains or regex")
    elif "regex" in exp:
        try:
            re.compile(exp["regex"])
        except re.error:
            errs.append(f"{cid}: expect.regex does not compile")
    return errs


# ---------------------------------------------------------------- gate

def cmd_gate(a):
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cases, errs = load_jsonl(a.cases)
    warns, log = [], []
    attacks = {}
    if a.attacks:
        rows, e2 = load_jsonl(a.attacks)
        errs += e2
        for r in rows:
            if r.get("verdict") not in VERDICTS:
                errs.append(f"attack on {r.get('id')}: verdict must be keep, fix or drop")
            attacks[r.get("id")] = r
    ids = collections.Counter(c.get("id") for c in cases)
    errs += [f"{i}: id used {n} times" for i, n in ids.items() if n > 1]
    for c in cases:
        errs += validate(c)

    # the breaker's verdicts: every case must have one when attacks are given
    survivors, dropped, fixed = [], [], 0
    for c in cases:
        at = attacks.get(c.get("id"))
        if a.attacks and not at:
            errs.append(f"{c.get('id')}: no attack verdict; the second agent must judge every case")
            continue
        if at and at.get("verdict") == "drop":
            dropped.append((c["id"], at.get("reason", "")))
            continue
        if at and at.get("verdict") == "fix":
            if not isinstance(at.get("fixed"), dict) or not at["fixed"]:
                errs.append(f"{c['id']}: verdict fix with no fixed fields")
                continue
            c = {**c, **at["fixed"], "id": c["id"]}
            errs += validate(c)
            fixed += 1
        survivors.append(c)
    orphan = set(attacks) - set(ids)
    errs += [f"attack on {o}: no such case" for o in sorted(orphan, key=str)]

    # near duplicates among the survivors
    dupes = []
    for i in range(len(survivors)):
        for j in range(i + 1, len(survivors)):
            s = similarity(survivors[i]["input"], survivors[j]["input"])
            if s >= a.dup:
                dupes.append((survivors[i]["id"], survivors[j]["id"], round(s, 2)))
    errs += [f"{x} and {y} are near duplicates ({s}); drop or rewrite one" for x, y, s in dupes]

    # mix and balance
    n = len(survivors) or 1
    kinds = collections.Counter(c.get("kind") for c in survivors)
    hard = (kinds["edge"] + kinds["adversarial"]) / n
    if survivors and hard < a.min_hard:
        errs.append(f"only {hard:.0%} of cases are edge or adversarial; need {a.min_hard:.0%}")
    labels = collections.Counter(c["expect"]["label"] for c in survivors if isinstance(c.get("expect"), dict)
                                 and "label" in c["expect"])
    if labels:
        top, cnt = labels.most_common(1)[0]
        if cnt / sum(labels.values()) > a.max_label:
            errs.append(f"label {top!r} is {cnt / sum(labels.values()):.0%} of labelled cases; cap is {a.max_label:.0%}")

    # multiple choice: the answer must not stand out without the question
    mc = [c for c in survivors if "options" in c]
    if mc:
        longest = sum(1 for c in mc if max(range(len(c["options"])), key=lambda k: len(str(c["options"][k]))) == c["answer"])
        rate = longest / len(mc)
        if len(mc) >= 5 and rate > 0.4:
            errs.append(f"the longest option is the answer in {rate:.0%} of multiple-choice cases; cap is 40%")
        positions = collections.Counter(c["answer"] for c in mc)
        if len(mc) >= 8 and positions.most_common(1)[0][1] / len(mc) > 0.5:
            warns.append(f"answer position {positions.most_common(1)[0][0]} holds over half the answers")
        for c in mc:
            ans = str(c["options"][c["answer"]]).lower()
            if len(ans) > 3 and ans in str(c["input"]).lower():
                errs.append(f"{c['id']}: the answer text appears in the input")

    # leakage: the expected label named in the input
    for c in survivors:
        lab = (c.get("expect") or {}).get("label") if isinstance(c.get("expect"), dict) else None
        if lab and re.search(rf"\b{re.escape(str(lab))}\b", str(c["input"]), re.I) and c.get("kind") != "adversarial":
            warns.append(f"{c['id']}: the input names its own label {lab!r}; fine only if that is the point")

    L = ["# break-it gate", "", f"{len(cases)} drafted, {fixed} fixed and {len(dropped)} dropped by the breaker, "
         f"{len(survivors)} survivors.", "",
         f"- Kinds: " + ", ".join(f"{k} {kinds[k]}" for k in ("normal", "edge", "adversarial")),
         f"- Edge or adversarial: {hard:.0%}"]
    if labels:
        L.append("- Labels: " + ", ".join(f"{k} {v}" for k, v in labels.most_common()))
    if dropped:
        L += ["", "## Dropped by the breaker", ""] + [f"- {i}: {r}" for i, r in dropped]
    if warns:
        L += ["", "## Warnings", ""] + [f"- {w}" for w in warns]
    if errs:
        L += ["", "## Failures", ""] + [f"- {e}" for e in errs]
    (out / "gate.md").write_text("\n".join(L) + "\n")
    for w in warns:
        print("warn:", w)
    if errs:
        for e in errs:
            print("FAIL:", e)
        sys.exit(1)
    with open(out / "eval.jsonl", "w") as f:
        for c in survivors:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"ok: {len(survivors)} cases in {out / 'eval.jsonl'} ({fixed} fixed, {len(dropped)} dropped)")


# ---------------------------------------------------------------- run

def judge(case, output):
    out = output.strip()
    if "options" in case:
        m = re.search(r"\d+", out)
        return bool(m) and int(m[0]) == case["answer"], f"chose {m[0] if m else 'nothing'}"
    e = case["expect"]
    fails = []
    if "label" in e and out.lower() != str(e["label"]).lower():
        fails.append(f"label {out[:40]!r}, want {e['label']!r}")
    for s in e.get("contains", []):
        if s.lower() not in out.lower():
            fails.append(f"missing {s!r}")
    for s in e.get("not_contains", []):
        if s.lower() in out.lower():
            fails.append(f"has {s!r}")
    if "regex" in e and not re.search(e["regex"], out):
        fails.append("regex does not match")
    return not fails, "; ".join(fails)


def cmd_run(a):
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cases, errs = load_jsonl(a.cases)
    if errs:
        sys.exit("\n".join(errs))
    results = []
    for c in cases:
        payload = {k: c[k] for k in ("id", "input", "options") if k in c}
        start = time.time()
        try:
            r = subprocess.run(shlex.split(a.cmd), input=json.dumps(payload), capture_output=True, text=True,
                               timeout=a.timeout)
            output, err = r.stdout, (r.stderr.strip().splitlines() or [""])[-1] if r.returncode else ""
        except subprocess.TimeoutExpired:
            output, err = "", "timeout"
        ok, why = judge(c, output) if not err else (False, err)
        results.append({"id": c["id"], "kind": c["kind"], "pass": ok, "why": why, "output": output.strip()[:200],
                        "seconds": round(time.time() - start, 2)})
    by = collections.defaultdict(lambda: [0, 0])
    for r in results:
        by[r["kind"]][0] += r["pass"]
        by[r["kind"]][1] += 1
    passed = sum(r["pass"] for r in results)
    L = ["# break-it run", "", f"`{a.cmd}`: **{passed}/{len(results)} passed**.", "", "| Kind | Passed |", "|---|---|"]
    L += [f"| {k} | {by[k][0]}/{by[k][1]} |" for k in ("normal", "edge", "adversarial") if by[k][1]]
    fails = [r for r in results if not r["pass"]]
    if fails:
        L += ["", "## Failures", ""] + [f"- {r['id']} ({r['kind']}): {r['why']}" for r in fails]
    (out / "results.md").write_text("\n".join(L) + "\n")
    (out / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results))
    print(f"{passed}/{len(results)} passed. Wrote {out / 'results.md'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["gate", "run"])
    ap.add_argument("--cases", required=True, type=Path)
    ap.add_argument("--attacks", type=Path)
    ap.add_argument("--out", type=Path, default=Path(".break-it"))
    ap.add_argument("--cmd", help="run: command that reads one case as JSON on stdin and prints its answer")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--dup", type=float, default=0.8, help="gate: similarity at which two inputs count as duplicates")
    ap.add_argument("--min-hard", type=float, default=0.3, help="gate: least share of edge and adversarial cases")
    ap.add_argument("--max-label", type=float, default=0.6, help="gate: largest share of one label")
    a = ap.parse_args()
    if a.command == "run" and not a.cmd:
        ap.error("run needs --cmd")
    {"gate": cmd_gate, "run": cmd_run}[a.command](a)


if __name__ == "__main__":
    main()
