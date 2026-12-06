@AGENTS.md

## Claude Code notes

This repo ships a Claude Code plugin (`.claude-plugin/`). These notes are for maintaining it, not for using its skills.

- `claude --plugin-dir .` loads this checkout as the `fieldkit` plugin for one session.
- `claude --plugin-dir . plugin details fieldkit` lists the skills the plugin exposes and their token cost. Run it after you add, rename or remove a skill. It should list every folder in `skills/`.
- `claude plugin validate .` checks the manifests.
- If `install.sh` already symlinked the skills into `~/.claude/skills/`, the same skills also load from there. They point at this checkout, so they show your edits too.
