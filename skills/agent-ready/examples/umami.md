# Agent readiness: umami

**69/100.** Measured by agent-ready; commands were found, not run.

| Area | Score |
|---|---|
| Instructions | 0/15 |
| Feedback | 24/24 |
| Workflow | 17/19 |
| Guardrails | 10/17 |
| Environment | 11/15 |

## Fix first

1. **An agent instructions file exists** (15 points): Add AGENTS.md with the commands, the layout and the rules an agent must follow.
2. **Pushes are gated on review** (4 points): Gate git push on a clean review, for example with `npx ratified init`.
3. **Required settings have an example file** (4 points): Add .env.example with every variable the code reads, with safe dummy values.
4. **Agent permissions or hooks are configured** (3 points): Add agent settings that deny destructive commands and ask before pushes.
5. **A PR template or CODEOWNERS routes the review** (2 points): Add a PR template that asks how the change was tested.

## Commands

- test: `pnpm test` (from package.json)
- lint: `pnpm lint` (from package.json)
- typecheck: none found
- format: `pnpm format` (from package.json)
- build: `pnpm build` (from package.json)

## Instructions

No agent instructions file.

## All checks

- ✗ Instructions: An agent instructions file exists
- ✓ Feedback: A test command is defined
- ✓ Feedback: Test files exist
- ✓ Feedback: A lint or type check is defined
- ✓ Workflow: CI runs on every change
- ✓ Workflow: CI runs the tests
- ✓ Workflow: A pre-commit hook or formatter config exists
- ✗ Workflow: A PR template or CODEOWNERS routes the review
- ✓ Guardrails: .gitignore keeps env files out
- ✓ Guardrails: No env file is committed
- ✗ Guardrails: Agent permissions or hooks are configured
- ✗ Guardrails: Pushes are gated on review
- ✓ Environment: A lockfile pins dependencies
- ✓ Environment: The runtime version is pinned
- ✗ Environment: Required settings have an example file
- ✓ Environment: The README says how to set up and run it
