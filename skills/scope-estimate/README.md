# scope-estimate

An agent skill for turning a client's scope document into an estimate that can be defended line by line. Every requirement gets a number, every work item says what it assumes, and a script checks that nothing in the scope was skipped and the totals add up.

Python 3.9+, standard library only, no network.

## Use without an agent

```bash
S=~/.claude/skills/scope-estimate/scripts/scope-estimate.py
python3 -I $S lines --scope scope.md                          # S-01, S-02...
python3 -I $S check --scope scope.md --estimate estimate.md --day-rate 400
```

## Example

[examples/clinic-booking](examples/clinic-booking/README.md): a made-up physio clinic. The first draft misses three requirements and states totals that don't add up; the revised estimate covers all 13 lines with P80 at 51.9 days.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/scope-estimate.py` | `lines` and `check` |
| `references/estimate.md` | The estimate template |
| `examples/clinic-booking/` | A draft, its failed check, and the fixed estimate |
| `tests/test_scope_estimate.py` | End-to-end check: `python3 -I tests/test_scope_estimate.py` |
