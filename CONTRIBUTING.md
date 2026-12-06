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
python3 -I skills/archdocs/tests/test_archdocs.py
python3 -I skills/docsite/tests/test_docsite.py
python3 -I -m py_compile skills/archdocs/scripts/*.py skills/docsite/scripts/docsite.py skills/talk-deck/share_build.py
python3 -I -m json.tool .claude-plugin/plugin.json >/dev/null
python3 -I -m json.tool .claude-plugin/marketplace.json >/dev/null
python3 -I .github/scripts/check_content.py
bash -n install.sh && shellcheck install.sh
```

The test scripts and the content check print `ok`. If you change `.claude-plugin/`, also run `claude plugin validate .`.

Do not add third-party Python dependencies or network calls to the scripts.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org): a short lowercase subject with a prefix such as `feat:`, `fix:`, `docs:` or the skill name (`archdocs: ...`). The body says why.

## Review

The maintainer reviews every PR. CI must pass before merge. Keep a PR to one change.
