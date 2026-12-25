---
name: upgrade-path
description: Plan a library swap or a major-version upgrade, and gate each phase on what's left. A script finds every import of the library, every call of what it imports, and the stores, clients or wrappers built from those calls, groups each use by pattern (store.setState, client.get(...), create(...)) and counts them. The agent writes phases that each own a set of patterns and files, with a test for each. A gate then fails a phase while any of its sites remain, and fails the last phase while a manifest still lists the library. Use when asked to replace, remove, migrate off or upgrade a dependency, to size that work, or to check how far a migration has got.
---

# Upgrade path

`SKILL` below means this skill's directory. Standard library Python only; nothing else to install. The script reads the repo and never changes a file.

```bash
python3 -I SKILL/scripts/upgrade-path.py scan  --repo . --module zustand          # .upgrade/inventory.md
python3 -I SKILL/scripts/upgrade-path.py check --plan plan.md --sites .upgrade/sites.json
python3 -I SKILL/scripts/upgrade-path.py gate  --repo . --module zustand --plan plan.md --phase 2
```

JavaScript, TypeScript and Python. The module name is the import name: `zustand`, `@tanstack/react-query`, `requests`.

## Ground rules

- Plan first, change later. Make code changes only when the user asks for them, one phase at a time, on a branch.
- Read the release notes or the replacement's docs yourself, and cite them in the plan. Never guess an API from memory.
- Run the gate before calling a phase done. A phase whose gate fails isn't done, whatever the tests say.
- The scan is regex, not a type checker. Spot-check the inventory with a plain search before you trust a count, and say what you checked.

## Workflow

### 1. Scan

Run `scan` and read `inventory.md`. Each row is a pattern with its site count, file count, the share in tests, and a first site. `<store>` stands for any name bound to a call of the library (`const store = create(...)`) or an exported alias of one (`export const useApp = store`), which `scan` follows one step into the files that import it.

The inventory tells you what the replacement has to support. A library used through four shapes of its API needs a much smaller replacement than one used through forty.

### 2. Plan

Write `plan.md` with one section per phase:

```markdown
## Phase 2: <title>
Files: `src/store/*`
Patterns: `import zustand`, `create(...)`, `<store>.setState(...)`
Test: <what proves this phase works>
Done when: <the gate passes, plus anything else>
```

- A site belongs to the first phase that names its pattern and, if the phase lists `Files`, matches the file.
- Write `Patterns: none` for a phase with no sites, like building the replacement.
- Put removing the dependency in the last phase. The last gate checks every `package.json`, `requirements*.txt` and `pyproject.toml`.
- Smaller phases that each leave the app working beat one big swap. When the replacement keeps the same API, moving a store's definition also moves its callers, and the gate shows that.

Run `check` until it passes.

### 3. Gate

Run `gate --phase N` after each phase. It scans again and fails while any site owned by phases 1 to N remains, or while a use appears that no phase owns (new code written during the migration).

### 4. Report

Give the site, file and pattern counts, what the replacement must support, the phases with their site counts, and the riskiest pattern. After each phase, give the gate's line.
