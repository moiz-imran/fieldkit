# break-it

An agent skill for building an eval set for an LLM feature. One agent drafts normal, edge and adversarial cases. A second agent, ideally on another model, tries to break each one. A script keeps only the cases that survive and pass its checks, then scores any command on them, by case kind.

Python 3.9+, standard library only. The script never calls a model; `run` executes the command you give it.

## Use without an agent

```bash
S=~/.claude/skills/break-it/scripts/break-it.py
python3 -I $S gate --cases cases.jsonl --attacks attacks.jsonl --out .break-it   # .break-it/eval.jsonl
python3 -I $S run  --cases .break-it/eval.jsonl --cmd "python3 my_feature.py" --out .break-it
```

## Example

[examples/ticket-triage](examples/ticket-triage/README.md): 31 drafted support tickets, 29 survivors. A keyword router passes all 18 normal cases and 1 of 5 adversarial ones.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/break-it.py` | `gate` and `run` |
| `examples/ticket-triage/` | A full run with made-up data |
| `tests/test_break_it.py` | End-to-end check: `python3 -I tests/test_break_it.py` |
