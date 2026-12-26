# client-update

An agent skill for writing a weekly client or stakeholder update from what actually merged, shipped and closed. A script makes sure nothing client-facing is missing and nothing internal leaks.

Python 3.9+, standard library only, no network.

## Use without an agent

```bash
S=~/.claude/skills/client-update/scripts/client-update.py
python3 -I $S collect --merged merged.json --releases releases.json --from 2026-12-19 --to 2026-12-25
python3 -I $S check --update update.md --deny deny.txt
```

## Example

[examples/ratified-week](examples/ratified-week/README.md): a real week of ratified. The first draft misses 11 of 15 client-facing items and leaks a localhost link; the revised update passes.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/client-update.py` | `collect` and `check` |
| `examples/ratified-week/` | A real run on a public repo |
| `tests/test_client_update.py` | End-to-end check: `python3 -I tests/test_client_update.py` |
