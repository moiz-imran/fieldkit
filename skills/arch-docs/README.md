# arch-docs

An agent skill for writing and maintaining a project's architecture docs repo in the [arc42](https://arc42.org) structure. It scaffolds the repo, writes and updates pages from the code, checks the docs in CI and keeps code citations pinned to commits. The [doc-site](../doc-site/SKILL.md) skill builds the site from it.

Python 3.9+, standard library only. `build` needs the doc-site skill next to this one, which `install.sh` sets up.

## Install

Run `./install.sh` from the fieldkit root. It symlinks this skill into `~/.claude/skills/` (Claude Code) and `~/.agents/skills/` (Codex and other agents that read that folder). To install it alone, copy this folder to either place.

Then ask the agent to "start the architecture docs for <project>" or "write the docs PR for <code PR>". It reads `SKILL.md` and does the rest.

## Use without an agent

```bash
S=~/.claude/skills/arch-docs/scripts/arch-docs.py
python3 -I $S init  --dir orders-docs --title "Orders platform" \
  --service orders-api=../orders-api=https://github.com/acme/orders-api
python3 -I $S pin   --dir orders-docs   # record each service's current commit
python3 -I $S check --dir orders-docs   # exit 1 on a failure
python3 -I $S repin --dir orders-docs --write   # move citations to new commits
python3 -I $S build --dir orders-docs   # orders-docs/site/index.html, built by doc-site
```

## Configure

Each docs repo has an `arch-docs.json` at its root. `init` writes one; `assets/arch-docs.example.json` shows every field.

- `services`: the repos to build on. Each one has an alias (the citation prefix), its local path, its browse URL, the branch that counts as current, and the pinned commit.
- `sources`: Confluence pages, folders, Jira and client documents for the agent to read.
- `folders`: the required folders. The default is the 12 arc42 sections, `01-introduction-and-goals` to `12-glossary`.
- `ids`, `retired_ids`: ID patterns, and withdrawn IDs that must never come back.
- `restricted`, `publish`, `secret_patterns`: a separate repo for sensitive detail, where the site goes, and extra secret checks.

## Citations

Claims cite code as `alias:path:line` or `alias:path:12-18` anywhere in the text, or as `` `alias:path symbol` `` inside a code span. `check` verifies each one against the pinned commit. `build` turns each one into a link to the code at that commit, then has doc-site build the site with the 12 sections as its menu.

## CI

`init` copies this skill into the docs repo as `arch-docs/` and adds `.github/workflows/docs-check.yml`. The workflow runs `check --docs-only` on every pull request: structure, links, IDs and secrets. It needs no service repos and no secrets.

Code citations are checked locally, with the service repos cloned at their `path`:

```bash
python3 -I arch-docs/scripts/arch-docs.py check
```

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Instructions for the agent |
| `scripts/arch-docs.py` | The commands |
| `assets/arch-docs.example.json` | The example config |
| `tests/test_arch_docs.py` | End-to-end check: `python3 -I tests/test_arch_docs.py` |
