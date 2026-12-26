---
name: growth-evidence
description: Gather evidence for a 1:1, a performance review or a promotion case from one person's GitHub pull requests, code reviews and tracker tickets, then check the written notes against it. A script numbers every item (E-001, E-002...) with its link and summarises activity by month. The agent writes notes per area that describe the behaviour first and score it second, and the script fails any claim without evidence, any score before its behaviour, and any personal matter, and warns on character labels and on notes that only cite the last few weeks. Use when an engineering manager asks to prepare a review, a 1:1, a promotion packet or feedback for someone on their team, or an engineer asks for evidence of their own work.
---

# Growth evidence

`SKILL` below means this skill's directory. Standard library Python only; nothing else to install. The script reads local exports and never uses the network.

```bash
python3 -I SKILL/scripts/growth-evidence.py collect --person LOGIN --authored authored.json --reviewed reviewed.json \
    --tickets tickets.csv --from 2026-07-01 --to 2026-12-31 --out .growth
python3 -I SKILL/scripts/growth-evidence.py check --evidence .growth/evidence.json --notes notes.md
```

## Ground rules

This skill handles data about a person, so these come first.

- Only for the user themselves or someone they manage. If that isn't clear, ask before collecting anything.
- Keep it local. `collect` writes to `.growth/`, which ignores itself in git. Never commit the evidence or the notes, paste them into a public issue, or send them anywhere the user didn't name.
- Leave out health, family, religion and other personal matters, even when the user mentions them. `check` fails on the common ones. If a personal matter explains a gap, the user raises it in person, not in writing.
- Describe what the person did, never who they are. "Reviewed all three of the new hire's first PRs" is evidence. "Great mentor" is a label.
- Counts describe activity, not quality. Never score someone on a count alone, and never compare two people's counts.
- The notes are a draft for the user to edit. The score is the user's call.

## Workflow

### 1. Export

With the `gh` CLI, for the period and the person's GitHub login:

```bash
gh api -X GET search/issues -f q="type:pr author:LOGIN org:ORG created:2026-07-01..2026-12-31" -f per_page=100 > authored.json
gh api -X GET search/issues -f q="type:pr reviewed-by:LOGIN org:ORG updated:2026-07-01..2026-12-31" -f per_page=100 > reviewed.json
```

Fetch page 2 and on with `-f page=N` when `total_count` is over 100, and save the pages as a JSON list. A tracker export goes in as CSV with `Key`, `Summary`, `Resolved` and, if you have it, `URL`.

### 2. Collect

Run `collect`. It keeps only the person's own PRs, drops reviews of their own PRs, keeps the period, and writes `evidence.md`: a table by month and every item with its ID and link. Open the items you'll write about. A title alone says what changed, not how well.

### 3. Write

Write `notes.md` with one `##` section per area, using the user's own rubric if they have one (for example delivery, code review, ownership). In each area:

1. Bullets that each describe one behaviour and cite the items it rests on, like `(E-008, E-011)`.
2. Then one line: `Score: 3/5`.

Include what's missing as well as what's strong, said as a question for the 1:1, like a draft that has been open for months.

### 4. Check

Run `check` until it passes, and read the warnings. More than half the citations in the last quarter of the period means the notes are mostly about recent work. Go back to the earlier months.

### 5. Report

Give the item counts, the areas and scores, and anything worth raising in the 1:1. Remind the user the notes are local and a draft.
