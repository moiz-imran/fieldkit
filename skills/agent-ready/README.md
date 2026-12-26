# agent-ready

An agent skill that scores how ready a repository is for coding agents, out of 100, and lists what to fix first. It checks instructions, feedback loops, workflow, guardrails and environment, and lints the AGENTS.md or CLAUDE.md file for exact commands, long sentences, hedges and vague advice.

Python 3.9+, standard library only. It reads local files and never uses the network. It runs the repo's own test, lint and type-check commands only with `--run`.

## Use without an agent

```bash
S=~/.claude/skills/agent-ready/scripts/agent-ready.py
python3 -I $S score --repo ../app          # ../app/.agent-ready/readiness.md
python3 -I $S score --repo ../app --run    # also runs and times test, lint and type check
```

## Examples

- [umami](examples/umami.md), an open-source analytics app: 69/100. Strong tests and CI, no agent instructions file.
- [ratified](examples/ratified.md), with `--run`: 82/100. The installer tests fail on a machine without `rsync`, which no instructions file mentions.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/agent-ready.py` | `score` |
| `examples/` | Real runs |
| `tests/test_agent_ready.py` | End-to-end check: `python3 -I tests/test_agent_ready.py` |
