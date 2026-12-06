# fieldkit

Agent skills I use on real client projects. Each skill works in Claude Code, Codex and any agent that reads `SKILL.md` files.

## Install

```bash
git clone https://github.com/moiz-imran/fieldkit.git
cd fieldkit && ./install.sh
```

`install.sh` symlinks each skill into `~/.claude/skills/` and `~/.agents/skills/`. Re-run it after you pull or add a skill. If a real folder with the same name is already there, the script skips it and tells you.

In Claude Code, you can install it as a plugin instead:

```
/plugin marketplace add moiz-imran/fieldkit
/plugin install fieldkit@fieldkit
```

To use one skill without the others, copy its folder from `skills/` into your agent's skills folder.

## Skills

### Documentation

| Skill | What it does |
|---|---|
| [`docsite`](skills/docsite/SKILL.md) | Builds one searchable offline site from docs spread across repos, folders, Confluence and Office files. Then it reports the gaps: missing kinds of docs, broken links, undefined IDs and abbreviations, undocumented components and config keys, and stale or orphaned pages. |
| [`archdocs`](skills/archdocs/SKILL.md) | Writes and maintains an architecture docs repo from the code. Every claim cites code as `service:path:line`, pinned to a commit. `check` verifies the citations in CI, and `repin` moves them when the code changes. |

Use `docsite` to see what docs a project already has. Use `archdocs` to write the architecture docs it should have.

### Writing

| Skill | What it does |
|---|---|
| [`spec-writing`](skills/spec-writing/SKILL.md) | Writes specs, briefs, prompts and tickets in controlled technical English, after the ASD-STE100 standard. The goal is text that an agent or a non-native reader cannot misread. |

### Talks

| Skill | What it does |
|---|---|
| [`talk-deck`](skills/talk-deck/SKILL.md) | Designs and builds an animated talk as a static web deck. Each talk gets its own visual world, with one movement per click, a presenter view, speaker notes, cues and a Play mode. It works in stages: outline, concept, storyboard, then build. `share_build.py` makes a copy with the notes removed, for sharing. See [a deck built with it](https://moiz-imran.github.io/agent-workflow/deck/). |

### Code review

| Skill | What it does |
|---|---|
| [`cross-review`](skills/cross-review/SKILL.md) | Reviews a PR, a branch or uncommitted changes for correctness, standards and simplicity. It uses the repo's own rules first and built-in [backend](skills/cross-review/references/backend.md) and [frontend](skills/cross-review/references/frontend.md) baselines second. If Codex is installed, a second model does the read. For a PR, it drafts inline comments and posts only after you approve. |

For the full loop, where one model builds, a fresh model reviews each round, and scripts block the push until review is clean, see [agent-workflow](https://github.com/moiz-imran/agent-workflow).

## Requirements

- Python 3.9 or later for the `archdocs` and `docsite` scripts. They use the standard library only.
- The scripts read local files only and never use the network. Your agent gets the content: it clones repos and fetches Confluence or Drive pages with the tools you have connected. Without an agent, export or clone the content first.
- `docsite` can't read Word, PDF, PowerPoint or Excel files itself. Your agent converts them with a document skill, or with `pandoc` or `markitdown`.

## Notes per skill

**archdocs**

- Code links work for GitHub, GitLab and Bitbucket.
- `init` writes a GitHub Actions workflow. On another CI system, run `python3 -I archdocs/scripts/archdocs.py check --docs-only` on each pull request.
- The folder layout is the 12 sections of [arc42](https://arc42.org), one folder each, from `01-introduction-and-goals` to `12-glossary`. Drop a section only when it does not apply, and record why.

**cross-review**

- Optional: the [Codex CLI](https://github.com/openai/codex) for the second-model read, and the [ponytail](https://github.com/DietrichGebert/ponytail) plugin for the simplicity angle. Without them, the agent does both itself.
- Needs the `gh` CLI for PR targets.

**docsite**

- Confluence is optional. A repo with a `README` and a `docs/` folder is enough.

## Tests

Agents that work on this repo should read [`AGENTS.md`](AGENTS.md) first.

```bash
python3 -I skills/archdocs/tests/test_archdocs.py
python3 -I skills/docsite/tests/test_docsite.py
```

## License

MIT
