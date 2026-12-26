# fieldkit

Agent skills for code review, codebase takeovers, agent readiness, evals, client estimates, migrations, engineering management, client updates, architecture docs, doc sites, spec writing and talk decks. Each skill works in Claude Code, Codex and any agent that reads `SKILL.md` files.

[![CI](https://github.com/moiz-imran/fieldkit/actions/workflows/ci.yml/badge.svg)](https://github.com/moiz-imran/fieldkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/moiz-imran/fieldkit/badge)](https://scorecard.dev/viewer/?uri=github.com/moiz-imran/fieldkit)

## Why

I use these skills on real client projects. They hold the steps I want an agent to follow every time: cite the code, check the result with a script, and ask before posting anything. The skills are plain Markdown with small standard-library Python scripts, so you can read and change all of them.

## Install

Pick one of three methods.

**1. Symlink with `install.sh`** (Claude Code, Codex and other agents):

```bash
git clone https://github.com/moiz-imran/fieldkit.git
cd fieldkit && ./install.sh
```

`install.sh` symlinks each skill into `~/.claude/skills/` and `~/.agents/skills/`. Re-run it after you pull or add a skill. If a real folder with the same name is already there, the script skips it and tells you.

**2. Claude Code plugin.** Run these commands inside Claude Code:

```
/plugin marketplace add moiz-imran/fieldkit
/plugin install fieldkit@fieldkit
```

**3. Copy one skill.** To use one skill without the others, copy its folder from `skills/` into your agent's skills folder, for example `~/.claude/skills/` or `~/.agents/skills/`.

Then ask your agent for a task that a skill covers, for example "start the architecture docs for this project" for `arch-docs`.

## Skills

### Documentation

| Skill | What it does |
|---|---|
| [`doc-site`](skills/doc-site/SKILL.md) | Builds one searchable offline site from docs spread across repos, folders, Confluence and Office files. Then it reports the gaps: missing kinds of docs, broken links, undefined IDs and abbreviations, undocumented components and config keys, and stale or orphaned pages. |
| [`arch-docs`](skills/arch-docs/SKILL.md) | Writes and maintains an architecture docs repo from the code. Every claim cites code as `service:path:line`, pinned to a commit. `check` verifies the citations in CI, and `repin` moves them when the code changes. `build` hands the pages to `doc-site` for the site. |

Use `doc-site` to see what docs a project already has. Use `arch-docs` to write the architecture docs it should have. `doc-site` builds every site, so both look and search the same.

`arch-docs` and `doc-site` were called `archdocs` and `docsite` before 1.1.0. The old names still work until the next release: their folders hold a short `SKILL.md` that points to the new skill and a script that runs it, and both skills still read `archdocs.json` and `.docsite/docsite.json`.

### Writing

| Skill | What it does |
|---|---|
| [`spec-writing`](skills/spec-writing/SKILL.md) | Writes specs, briefs, prompts and tickets in controlled technical English, after the ASD-STE100 standard. The goal is text that an agent or a non-native reader cannot misread. |

### Talks

| Skill | What it does |
|---|---|
| [`talk-deck`](skills/talk-deck/SKILL.md) | Designs and builds an animated talk as a static web deck. Each talk gets its own visual world, with one movement per click, a presenter view, speaker notes, cues and a Play mode. It works in stages: outline, concept, storyboard, then build. `share_build.py` makes a copy with the notes removed, for sharing. See [a deck built with it](https://moiz-imran.github.io/agent-workflow/deck/). |

### Codebase takeovers

| Skill | What it does |
|---|---|
| [`takeover-audit`](skills/takeover-audit/SKILL.md) | Audits a codebase you are taking over. A script measures size, dependencies, tests, CI, committed secrets, hotspots and areas only one person knows, offline. Then the agent writes a risk register where every risk cites a file and line, a first-30-days plan and questions for the previous team, and `check` verifies every citation. See [a run on umami](skills/takeover-audit/examples/umami/report.md). |

### Working with agents

| Skill | What it does |
|---|---|
| [`agent-ready`](skills/agent-ready/SKILL.md) | Scores how ready a repo is for coding agents, out of 100, across instructions, feedback loops, workflow, guardrails and environment. It lints AGENTS.md or CLAUDE.md, can run and time the repo's own tests, and lists what to fix first. See [runs on umami and ratified](skills/agent-ready/README.md#examples). |

### Evals

| Skill | What it does |
|---|---|
| [`break-it`](skills/break-it/SKILL.md) | Builds an eval set for an LLM feature. One agent drafts normal, edge and adversarial cases, a second agent tries to break each one, and a script keeps the survivors: no near duplicates, enough hard cases, balanced labels, no answers that give themselves away. Then it scores any command on the set. See [a ticket-routing run](skills/break-it/examples/ticket-triage/README.md). |

### Client work

| Skill | What it does |
|---|---|
| [`scope-estimate`](skills/scope-estimate/SKILL.md) | Turns a client's scope document into an estimate that holds up line by line. Every requirement is numbered and must be estimated, out of scope or a question for the client. Every work item states its assumption and a low, likely and high. A script checks the coverage and works out P50, P80 and P90. See [a made-up clinic estimate](skills/scope-estimate/examples/clinic-booking/README.md). |
| [`client-update`](skills/client-update/SKILL.md) | Writes a weekly client update from merged PRs, releases and tickets, each line linked. A script checks that no client-facing item is missing and nothing internal leaks: private hosts, tokens, WIP notes or names on a deny list. See [a week of ratified](skills/client-update/examples/ratified-week/README.md). |

### Migrations

| Skill | What it does |
|---|---|
| [`upgrade-path`](skills/upgrade-path/SKILL.md) | Plans a library swap or major upgrade. A script finds every use of the library, including the stores and wrappers built from it, and groups them by pattern. The agent writes phases that each own some of those patterns, with a test each, and a gate fails a phase until its sites are gone. See [replacing zustand in umami](skills/upgrade-path/examples/umami-zustand/README.md). |

### Engineering management

| Skill | What it does |
|---|---|
| [`growth-evidence`](skills/growth-evidence/SKILL.md) | Gathers one person's PRs, reviews and tickets into numbered evidence for a 1:1 or review, and checks the notes: every claim cites an item, behaviour comes before the score, no personal matters. Everything stays local. See [a made-up engineer's half-year](skills/growth-evidence/examples/made-up-team/README.md). |

### Code review

| Skill | What it does |
|---|---|
| [`cross-review`](skills/cross-review/SKILL.md) | Reviews a PR, a branch or uncommitted changes for correctness, standards and simplicity. It uses the repo's own rules first and built-in [backend](skills/cross-review/references/backend.md) and [frontend](skills/cross-review/references/frontend.md) baselines second. If Codex is installed, a second model does the read. For a PR, it drafts inline comments and posts only after you approve. |

For the full loop, where one model builds, a fresh model reviews each round, and scripts block the push until review is clean, see [agent-workflow](https://github.com/moiz-imran/agent-workflow).

## How it works and limits

A skill is a folder with a `SKILL.md` file. The agent reads its `description` and loads the skill when a request matches. `arch-docs`, `doc-site` and `talk-deck` also ship scripts that the agent runs.

### Requirements

- Python 3.9 or later for the `arch-docs`, `doc-site`, `takeover-audit`, `agent-ready`, `break-it`, `scope-estimate`, `upgrade-path`, `growth-evidence` and `client-update` scripts. They use the standard library only.
- The scripts read local files only and never use the network. Your agent gets the content: it clones repos and fetches Confluence or Drive pages with the tools you have connected. Without an agent, export or clone the content first.
- `doc-site` can't read Word, PDF, PowerPoint or Excel files itself. Your agent converts them with a document skill, or with `pandoc` or `markitdown`.

### Notes per skill

**arch-docs**

- Code links work for GitHub, GitLab and Bitbucket.
- `init` writes a GitHub Actions workflow. On another CI system, run `python3 -I arch-docs/scripts/arch-docs.py check --docs-only` on each pull request.
- The folder layout is the 12 sections of [arc42](https://arc42.org), one folder each, from `01-introduction-and-goals` to `12-glossary`. Drop a section only when it does not apply, and record why.

**cross-review**

- Optional: the [Codex CLI](https://github.com/openai/codex) for the second-model read, and the [ponytail](https://github.com/DietrichGebert/ponytail) plugin for the simplicity angle. Without them, the agent does both itself.
- Needs the `gh` CLI for PR targets.

**doc-site**

- Confluence is optional. A repo with a `README` and a `docs/` folder is enough.

## Development

Agents that work on this repo should read [`AGENTS.md`](AGENTS.md) first. [`CONTRIBUTING.md`](CONTRIBUTING.md) lists every check that CI runs. The main ones:

```bash
python3 -I skills/arch-docs/tests/test_arch_docs.py
python3 -I skills/doc-site/tests/test_doc_site.py
python3 -I .github/scripts/check_content.py
```

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately as [SECURITY.md](SECURITY.md) describes.

## License

[MIT](LICENSE)
