# AGENTS.md

Instructions for agents that maintain this repo. They are not part of any skill.

## What this is

fieldkit is a collection of agent skills (`skills/<name>/SKILL.md`) for code review, architecture docs, doc sites, spec writing and talk decks. People install the skills into their own agents with `install.sh` or as a Claude Code plugin (`.claude-plugin/`). This repo has no app to run: the product is the skill folders.

## Layout

| Path | What it holds |
|---|---|
| `skills/<name>/SKILL.md` | The skill itself: YAML front matter (`name`, `description`) and the instructions an agent follows. |
| `skills/arch-docs/` | `scripts/arch-docs.py` (CLI), `assets/arch-docs.example.json`, `tests/test_arch_docs.py`, `README.md`. Its `build` links citations, then runs doc-site for the site. |
| `skills/doc-site/` | `scripts/doc-site.py` (CLI), `assets/` (the one site CSS and JS), `references/`, `tests/test_doc_site.py`. Builds every site, arch-docs' included. |
| `skills/archdocs/`, `skills/docsite/` | The old names, kept until the release after 1.1.0: a `SKILL.md` that points to the new skill and a script that runs it. Delete both folders then. |
| `skills/takeover-audit/` | `scripts/audit.py` (scan and check), `references/report.md` (template), `examples/umami/` (a real run), `tests/test_audit.py`, `README.md`. |
| `skills/agent-ready/` | `scripts/agent-ready.py` (score), `examples/` (real runs), `tests/test_agent_ready.py`, `README.md`. |
| `skills/break-it/` | `scripts/break-it.py` (gate and run), `examples/ticket-triage/` (a full run), `tests/test_break_it.py`, `README.md`. |
| `skills/scope-estimate/` | `scripts/scope-estimate.py` (lines and check), `references/estimate.md` (template), `examples/clinic-booking/`, `tests/test_scope_estimate.py`, `README.md`. |
| `skills/upgrade-path/` | `scripts/upgrade-path.py` (scan, check, gate), `examples/umami-zustand/`, `tests/test_upgrade_path.py`, `README.md`. |
| `skills/growth-evidence/` | `scripts/growth-evidence.py` (collect and check), `examples/made-up-team/` (made-up data only), `tests/test_growth_evidence.py`, `README.md`. |
| `skills/client-update/` | `scripts/client-update.py` (collect and check), `examples/ratified-week/`, `tests/test_client_update.py`, `README.md`. |
| `skills/cross-review/` | `SKILL.md` and `references/backend.md`, `references/frontend.md` baselines. No scripts. |
| `skills/spec-writing/` | `SKILL.md` only. |
| `skills/talk-deck/` | `template/` (starter deck), `examples/thread-flow/` (a finished deck), `share_build.py` (strips speaker notes). |
| `install.sh` | Symlinks each `skills/*/` folder into `~/.claude/skills/` and `~/.agents/skills/`. |
| `.claude-plugin/plugin.json`, `marketplace.json` | Claude Code plugin and marketplace manifests. The plugin source is the repo root. |
| `README.md` | User-facing install and skill list. |
| `CHANGELOG.md`, `release-please-config.json`, `.release-please-manifest.json` | Release notes and release-please config. The release PR from release-please updates the changelog, the manifest and the plugin version. See "Releases" in `CONTRIBUTING.md`. |
| `.github/` | CI, Scorecard, release and PR title workflows, Dependabot, issue and PR templates, `scripts/check_content.py` (skill front matter and relative link check). |
| `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md` | Contributor guide, vulnerability reporting, Contributor Covenant 2.1. |

## Commands

There is no install step, build, linter or type checker in this repo. Python 3.9 or later, standard library only.

```bash
# Tests (plain assert scripts, print "ok", exit 0 on success)
python3 -I skills/arch-docs/tests/test_arch_docs.py
python3 -I skills/doc-site/tests/test_doc_site.py
python3 -I skills/takeover-audit/tests/test_audit.py
python3 -I skills/agent-ready/tests/test_agent_ready.py
python3 -I skills/break-it/tests/test_break_it.py
python3 -I skills/scope-estimate/tests/test_scope_estimate.py
python3 -I skills/upgrade-path/tests/test_upgrade_path.py
python3 -I skills/growth-evidence/tests/test_growth_evidence.py
python3 -I skills/client-update/tests/test_client_update.py

# Syntax check of every script
python3 -I -m py_compile skills/arch-docs/scripts/*.py skills/doc-site/scripts/doc-site.py skills/archdocs/scripts/archdocs.py skills/docsite/scripts/docsite.py skills/takeover-audit/scripts/audit.py skills/agent-ready/scripts/agent-ready.py skills/break-it/scripts/break-it.py skills/scope-estimate/scripts/scope-estimate.py skills/upgrade-path/scripts/upgrade-path.py skills/growth-evidence/scripts/growth-evidence.py skills/client-update/scripts/client-update.py skills/talk-deck/share_build.py

# Skill front matter and relative links in tracked Markdown (prints "ok")
python3 -I .github/scripts/check_content.py

# Manifests and installer
python3 -I -m json.tool .claude-plugin/plugin.json >/dev/null
python3 -I -m json.tool .claude-plugin/marketplace.json >/dev/null
bash -n install.sh
shellcheck install.sh               # CI runs it; install locally if you change install.sh
claude plugin validate .            # needs the Claude Code CLI

# Script CLIs
python3 -I skills/arch-docs/scripts/arch-docs.py --help   # init, check, pin, repin, build
python3 -I skills/doc-site/scripts/doc-site.py --help     # init, ingest, gaps, build, all
python3 -I skills/talk-deck/share_build.py <deck-folder> <new-empty-folder>
```

None of these commands use the network, an API key or a paid API.

## Conventions

- Python scripts use the standard library only. Run them with `python3 -I`.
- Tests are plain scripts in `skills/<name>/tests/test_<name>.py` with bare `assert` statements, not pytest.
- A skill's scripts find their own files from `Path(__file__)`, relative to the skill folder. The `arch-docs`, `doc-site` and `cross-review` `SKILL.md` files call that folder `SKILL`.
- Skill folder names are lowercase with hyphens and match the `name` in the `SKILL.md` front matter.
- `SKILL.md` text is plain technical English with short sentences. See `skills/spec-writing/SKILL.md` for the style.
- Commit messages and PR titles: Conventional Commits with a short lowercase subject (`feat: ...`, `fix(arch-docs): ...`), then a body that says why. The squash commit takes the PR title, and release-please reads it to pick the next version.
- Pick the PR type by what users get. `fix:` releases a patch, `feat:` a minor version, and `feat!:` or a `BREAKING CHANGE:` footer a major version. Use `docs:`, `test:`, `refactor:`, `ci:` or `chore:` for changes users do not get. These start no release. CI (`.github/workflows/pr-title.yml`) fails a PR whose title is not a Conventional Commit.

## Rules

- Keep repo-maintenance instructions in `AGENTS.md` and `CLAUDE.md`. Never put them in a `SKILL.md`, because users install those files into their own projects.
- Do not add third-party Python dependencies to the scripts. The README promises the standard library only.
- Do not add network calls to the scripts. The README promises they read local files only.
- Keep each skill self-contained. A user can copy one `skills/<name>/` folder alone, so a skill must not read files from another skill or the repo root.
- When you add, rename or remove a skill, update the skill tables in `README.md` and the plugin `description` and `keywords` if they list skills.
- Do not commit `__pycache__/`, `.arch-docs/`, `.doc-site/` or `.upgrade/` output. `.gitignore` covers them.
- Do not commit `__pycache__/`, `.arch-docs/`, `.doc-site/` or `.growth/` output, and never real people's review data. `.gitignore` covers them.
- Do not commit `__pycache__/`, `.arch-docs/`, `.doc-site/` or `.client-update/` output. `.gitignore` covers them.
- Do not run `install.sh` unless asked. It writes symlinks into the user's home folder.
- Do not edit `version` in `.claude-plugin/plugin.json` or `CHANGELOG.md` by hand. The release PR from release-please updates both. Only the owner merges it or pushes.

## Test a skill change locally

1. Run the tests and syntax checks above for any skill with scripts.
2. Load the working copy into an agent:
   - Claude Code: `claude --plugin-dir .` from the repo root loads this checkout as the plugin for one session.
   - Codex and other agents: `./install.sh` symlinks the skills, so later edits show up without a re-run. Ask before you run it.
3. Ask the agent for a task that the skill `description` should trigger, and check that it loads the skill and follows the changed steps.
4. For `talk-deck`, serve a deck with `python3 -m http.server` in its folder and open it in a browser.

## Verify a change

Before you call work done:

1. Both test scripts and `check_content.py` exit 0 and print `ok`.
2. `py_compile` passes for every script you touched.
3. If you changed `.claude-plugin/`, `json.tool` passes and `claude plugin validate .` passes.
4. If you changed `install.sh`, `bash -n install.sh` and `shellcheck install.sh` pass. Test it only with a temp home: `HOME="$(mktemp -d)" ./install.sh`.
5. If you changed a `SKILL.md`, its front matter still has `name` and `description`, and every path it names exists.
6. `git status` shows no generated files.

## More docs

- `README.md`: install, skill list, requirements and per-skill notes.
- `skills/arch-docs/README.md`: arch-docs CLI use without an agent and `arch-docs.json` fields.
- `skills/doc-site/references/config.md`: doc-site configuration.
- `skills/doc-site/references/gap-review.md`: the doc-site content review.
- `skills/cross-review/references/`: backend and frontend review baselines.
