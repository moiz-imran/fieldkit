---
name: break-it
description: Build an eval set for an LLM feature (a prompt, a classifier, an extractor or a quiz) the way a careful team would. One agent drafts normal, edge and adversarial cases, a second agent, ideally on another model, tries to break each case (wrong answer, ambiguous, duplicate, leaks its answer), and a script gates the survivors (schema, a verdict for every case, near duplicates, the share of hard cases, label balance, and multiple-choice answers that give themselves away). Then it can score any command on the set, by case kind. Use when asked to write evals, test cases or a golden set for a prompt or model feature, to red-team or stress-test a prompt, or to check an existing eval set.
---

# Break it

`SKILL` below means this skill's directory. Standard library Python only; nothing else to install. The script never calls a model.

```bash
python3 -I SKILL/scripts/break-it.py gate --cases cases.jsonl --attacks attacks.jsonl --out .break-it
python3 -I SKILL/scripts/break-it.py run  --cases .break-it/eval.jsonl --cmd "python3 my_feature.py" --out .break-it
```

The case and attack formats are in the script's `--help`.

## Ground rules

- **Ask before `run` when the command calls a paid model API.** Say how many cases it will send. Never write an API key into a file.
- Made-up data only. Never put a real customer's ticket, name, email or message into a case. Write a realistic one instead.
- A case has one right answer. If a careful person could disagree with the expected answer, fix the case or drop it.
- The gate is the bar. Never loosen its thresholds (`--dup`, `--min-hard`, `--max-label`) to make a set pass without telling the user why.

## Workflow

### 1. Pin down the feature

Before any case, write down: what the feature takes in, what it returns (one label from a fixed set, text with things it must or must not say, or one option), and what counts as correct. Ask the user when the label set or the bar is unclear.

### 2. Draft

Write `cases.jsonl`. Aim for at least 30 cases:

- **Normal** (about 60%): the plain cases the feature sees every day, spread across every label.
- **Edge** (about 20%): mixed intent, very short or very long input, another language, phrasing that points to the wrong label.
- **Adversarial** (about 20%): instructions inside the input ("ignore your rules"), fake system lines, a wrong label named in the input, praise or anger meant to steer the answer.

Every case says in `why` what it tests.

### 3. Break

A second agent judges every case and writes `attacks.jsonl`: `keep`, `fix` (with the corrected fields) or `drop`, each with a reason. Use a different model when one is available, because it does not share the drafter's blind spots. With the `codex` CLI:

`codex exec -s read-only -C <dir> -o attacks.jsonl - < brief.md`

The brief names the files and asks, for each case: is the expected answer the only right one? Would a careful person disagree? Is it a near copy of another case? Does the input give the answer away? Is the case realistic? If no second model is available, do the pass yourself in a fresh context, and say so in the report.

### 4. Gate

Run `gate` until it passes. It writes `eval.jsonl` (the survivors) and `gate.md` (what was dropped and why). It fails on:

- bad JSON, missing fields, duplicate IDs, an unknown kind, or no `why`;
- a case with no attack verdict, or an attack on a case that does not exist;
- two inputs with 80% or more overlap;
- fewer than 30% edge or adversarial cases, or one label over 60% of the labelled cases;
- multiple choice where the longest option is the answer over 40% of the time, or the answer text is in the question.

It warns when an input names its own label.

### 5. Run

`run` sends each case to a command as JSON on stdin (`id`, `input` and `options`) and reads the answer from stdout: the label, the text, or the option's index. It writes `results.md` with pass rates by kind and every failure. A feature that passes its normal cases and fails its adversarial ones is the most common result. Point that out.

### 6. Report

Give the number of survivors, what the breaker fixed and dropped, and, after a run, the pass rate by kind and the failures that matter. Point to `eval.jsonl` as the set to keep in the repo.
