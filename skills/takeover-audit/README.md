# takeover-audit

An agent skill for auditing a codebase you are about to take over. A script measures the repo offline. The agent reads the code behind each signal and writes a risk register where every risk cites a file and line, a first-30-days plan, and questions for the previous team. A second command checks the report.

Python 3.9+, standard library only. The script reads local files and the local git history and never uses the network.

## Use without an agent

```bash
S=~/.claude/skills/takeover-audit/scripts/audit.py
python3 -I $S scan  --repo ../client-app   # ../client-app/.takeover/facts.md
# write ../client-app/.takeover/report.md from references/report.md
python3 -I $S check --repo ../client-app   # exit 1 on a failure
```

## What the scan measures

- Lines by language, source and test files, and TODO and FIXME markers.
- Each manifest's dependencies, version ranges, lockfile, git dependencies and runtime floor (npm, pip, pyproject, Go).
- CI files and whether they run tests, lint and deploys. README, contributing guide, license kind, env example, architecture docs, Dockerfile.
- Possible committed credentials and env files, by kind, file and line. No part of a value is stored.
- From git: commits and authors in the window, hotspots (files that change often and are large), and folders where one author made 80% or more of the changes. Authors are counted, never named.

## What the check verifies

The report's sections, the risk table (IDs, High, Medium or Low, evidence in backticks, a first step), that every cited path and line exists in the repo, and that no secret value from the scan appears in the report.

## Example

[examples/umami](examples/umami/report.md) is a real run on [umami](https://github.com/umami-software/umami), an open-source analytics app: 7 risks, every one cited.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/audit.py` | `scan` and `check` |
| `references/report.md` | The report template |
| `examples/umami/` | A real run: `facts.md` and `report.md` |
| `tests/test_audit.py` | End-to-end check: `python3 -I tests/test_audit.py` |
