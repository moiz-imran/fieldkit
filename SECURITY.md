# Security policy

## Supported versions

Only the `main` branch gets fixes.

## Report a vulnerability

Use GitHub private vulnerability reporting: open the Security tab and click "Report a vulnerability", or go to <https://github.com/moiz-imran/fieldkit/security/advisories/new>. Do not report a vulnerability in a public issue.

The maintainer replies within 7 days.

## Scope

In scope:

- The scripts (`arch-docs`, `doc-site`, `share_build.py`) read or write files outside the folders they are given, run code from the content they read, or use the network.
- `arch-docs check` misses a secret that matches one of its built-in patterns.
- `share_build.py` leaves speaker notes in the shared copy.
- `install.sh` writes outside `~/.claude/skills/` and `~/.agents/skills/`, or replaces a real file or folder.
- A `SKILL.md` tells an agent to send code or documents to a third party, or to post to GitHub without the user's approval.

Out of scope: what your agent does with tools you connected to it, and content that you ask an agent to publish.
