# growth-evidence

An agent skill for engineering managers. It gathers one person's pull requests, code reviews and tickets into numbered evidence, and checks that review notes cite it, describe behaviour before scoring it, and stay off personal matters.

Python 3.9+, standard library only, no network. Everything stays local.

## Use without an agent

```bash
S=~/.claude/skills/growth-evidence/scripts/growth-evidence.py
python3 -I $S collect --person LOGIN --authored authored.json --reviewed reviewed.json --from 2026-07-01 --to 2026-12-31
python3 -I $S check --notes notes.md
```

## Example

[examples/made-up-team](examples/made-up-team/README.md): a made-up engineer's half-year. A first draft fails on uncited claims, a score before behaviour and a personal matter; the revised notes cite 20 of 32 items.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent, privacy rules first |
| `scripts/growth-evidence.py` | `collect` and `check` |
| `examples/made-up-team/` | Made-up exports, a failing draft and the fixed notes |
| `tests/test_growth_evidence.py` | End-to-end check: `python3 -I tests/test_growth_evidence.py` |
