# Contributing

## Prerequisites

- Python 3.9 or later. The scripts use the standard library only.
- Bash, for `install.sh`. [ShellCheck](https://www.shellcheck.net) if you change it.
- An agent that reads `SKILL.md` files, such as Claude Code or Codex, to try a skill change.

## Setup

```bash
git clone https://github.com/moiz-imran/fieldkit.git
cd fieldkit
claude --plugin-dir .   # loads this checkout as the fieldkit plugin for one session
```

There is no install or build step. [`AGENTS.md`](AGENTS.md) has the repo layout and rules.

## Checks before a PR

CI runs the same checks:

```bash
python3 -I skills/arch-docs/tests/test_arch_docs.py
python3 -I skills/doc-site/tests/test_doc_site.py
python3 -I skills/takeover-audit/tests/test_audit.py
python3 -I skills/agent-ready/tests/test_agent_ready.py
python3 -I skills/break-it/tests/test_break_it.py
python3 -I skills/scope-estimate/tests/test_scope_estimate.py
python3 -I skills/upgrade-path/tests/test_upgrade_path.py
python3 -I skills/growth-evidence/tests/test_growth_evidence.py
python3 -I skills/client-update/tests/test_client_update.py
python3 -I -m py_compile skills/arch-docs/scripts/*.py skills/doc-site/scripts/doc-site.py skills/archdocs/scripts/archdocs.py skills/docsite/scripts/docsite.py skills/takeover-audit/scripts/audit.py skills/agent-ready/scripts/agent-ready.py skills/break-it/scripts/break-it.py skills/scope-estimate/scripts/scope-estimate.py skills/upgrade-path/scripts/upgrade-path.py skills/growth-evidence/scripts/growth-evidence.py skills/client-update/scripts/client-update.py skills/talk-deck/share_build.py
python3 -I -m json.tool .claude-plugin/plugin.json >/dev/null
python3 -I -m json.tool .claude-plugin/marketplace.json >/dev/null
python3 -I .github/scripts/check_content.py
bash -n install.sh && shellcheck install.sh
```

The test scripts and the content check print `ok`. If you change `.claude-plugin/`, also run `claude plugin validate .`.

Do not add third-party Python dependencies or network calls to the scripts.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org): a short lowercase subject with a type such as `feat:`, `fix:` or `docs:`, and the skill name as the scope when one skill changes (`fix(arch-docs): ...`). The body says why.

PRs are squash-merged, so the PR title becomes the commit on `main`. CI fails a PR whose title is not a Conventional Commit.

## Releases

[release-please](https://github.com/googleapis/release-please) keeps a release PR open. Each merged `fix:` PR adds a patch release to it, `feat:` a minor release, and `feat!:` or a `BREAKING CHANGE:` footer a major release. The release PR updates `CHANGELOG.md` and `version` in `.claude-plugin/plugin.json`. Merging it tags the version and publishes the GitHub release.

release-please opens the release PR with a one-hour token from a GitHub App, so CI runs on it like on any other PR. The app is installed only on the repositories that use release-please, with read and write access to Contents, Issues and Pull requests. Its Client ID is the `RELEASE_APP_CLIENT_ID` Actions variable, and its private key is the `RELEASE_APP_PRIVATE_KEY` Actions secret. Without the variable, release-please falls back to `GITHUB_TOKEN`, and the required checks do not run on the release PR.

## Review

The maintainer reviews every PR. CI must pass before merge. Keep a PR to one change.
