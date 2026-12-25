---
name: scope-estimate
description: Turn a client's scope document, brief or RFP into an estimate that can be defended line by line. Number every requirement in the scope, write work items with an assumption and a low, likely and high in days, park the rest as out of scope or questions for the client, then let a script check that every requirement is accounted for, every range is sane, and the P50, P80 and P90 totals add up. Use when asked to estimate, scope, size, quote or price a project or feature from a document, to review someone else's estimate, or to prepare questions for a client before quoting.
---

# Scope estimate

`SKILL` below means this skill's directory. Standard library Python only; nothing else to install.

```bash
python3 -I SKILL/scripts/scope-estimate.py lines --scope scope.md
python3 -I SKILL/scripts/scope-estimate.py check --scope scope.md --estimate estimate.md [--day-rate 400 --currency USD]
```

## Ground rules

- A client's scope is confidential. Read it locally, write the estimate next to it, and never paste it into a web search, a public issue or a shared doc the user didn't name.
- Estimate in days of one engineer's work, not calendar time. Say so at the top of the estimate.
- A number without an assumption is a guess. Every work item says what it assumes, and an assumption the client could break becomes a question.
- Never shrink a range to make the total look better. If the total is too high for the client, say which items to cut or move to a later phase.
- Never copy totals from your head. Run `check` and copy its numbers.

## Workflow

### 1. Number the scope

Run `lines`. Every bullet or numbered line with three or more words becomes S-01, S-02 and so on, in order. Keep the scope file unchanged after this, because the numbers depend on its order. If the scope is prose with no bullets, ask the user whether you may write a bulleted copy, and estimate from that copy.

### 2. Draft

Write `estimate.md` with the four sections in [references/estimate.md](references/estimate.md):

- **Work items:** a table of `ID | Item | Covers | Assumption | Low | Likely | High`. One item can cover several scope lines, and one line can be split across items. Setup, QA and launch work goes in its own row with `shared` in Covers.
- **Out of scope:** what you won't build, naming the scope line when it is one.
- **Questions for the client:** each answer that would move the estimate, naming the scope line and by how much.
- **Totals:** P50, P80 and P90 in days, copied from `check`.

A range wider than 4x (high over low) is a warning. Split the item, or turn the unknown into a question and estimate the version you can see.

### 3. Check

Run `check` until it passes. It fails when:

- a scope line is not estimated, out of scope or a question;
- an item names a scope line that doesn't exist, has no assumption, or has low, likely and high out of order;
- the stated totals differ from what the items give.

The totals use three-point estimates per item (low + 4 x likely + high, over 6) added together. That assumes the items are independent, so the spread it reports is narrow. `check` also prints the total if every item hits its high, and the estimate should say what would cause that.

### 4. Report

Lead with the P80 in days (and in money, if the user gave a day rate), then the three questions that would move it most, then what's out of scope. Point to `estimate.md` as the document to send after the user has read it.
