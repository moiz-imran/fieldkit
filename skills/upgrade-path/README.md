# upgrade-path

An agent skill for planning a library swap or major upgrade. A script counts every use of the library by pattern, the agent writes phases that each own some of them, and a gate fails each phase until its sites are gone.

Python 3.9+, standard library only, no network. Reads JavaScript, TypeScript and Python.

## Use without an agent

```bash
S=~/.claude/skills/upgrade-path/scripts/upgrade-path.py
python3 -I $S scan  --repo . --module zustand                 # .upgrade/inventory.md
python3 -I $S check --plan plan.md --sites .upgrade/sites.json
python3 -I $S gate  --repo . --module zustand --plan plan.md --phase 1
```

## Example

[examples/umami-zustand](examples/umami-zustand/README.md): replacing zustand in umami. 93 sites in 25 files, a 4-phase plan, and the phase 2 gate failing before the change and passing after it.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/upgrade-path.py` | `scan`, `check` and `gate` |
| `examples/umami-zustand/` | A real run on a public repo |
| `tests/test_upgrade_path.py` | End-to-end check: `python3 -I tests/test_upgrade_path.py` |
