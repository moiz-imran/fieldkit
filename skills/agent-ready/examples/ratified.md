# Agent readiness: ratified

**82/100.** Measured by agent-ready, with the repo's own commands run.

| Area | Score |
|---|---|
| Instructions | 33/33 |
| Feedback | 22/36 |
| Workflow | 19/19 |
| Guardrails | 10/17 |
| Environment | 15/15 |

## Fix first

1. **The test command passes on a clean checkout** (8 points): List the tools the tests need (rsync) in AGENTS.md, or check for them and skip with a clear message. Now: fails here because rsync is missing.
2. **A lint or type check is defined** (6 points): Add a lint or type-check command so an agent catches its own mistakes before review.
3. **Pushes are gated on review** (4 points): Gate git push on a clean review, for example with `npx ratified init`.
4. **Agent permissions or hooks are configured** (3 points): Add agent settings that deny destructive commands and ask before pushes.

## Commands

- test: `npm run test` (from package.json, exit 1 in 29.6s)
- lint: none found
- typecheck: none found
- format: none found
- build: none found

## Instructions

`AGENTS.md`: 1213 words, 75 sentences, 0 over 25 words, 0 hedges.

## All checks

- ✓ Instructions: An agent instructions file exists
- ✓ Instructions: The instructions give the exact commands
- ✓ Instructions: Sentences stay under 26 words
- ✓ Instructions: Rules say must or must not, not should or ideally
- ✓ Instructions: No vague advice like best practices
- ✓ Feedback: A test command is defined
- ✓ Feedback: Test files exist
- ✗ Feedback: A lint or type check is defined
- ✗ Feedback: The test command passes on a clean checkout
- ✓ Feedback: The test command finishes in under 5 minutes
- ✓ Workflow: CI runs on every change
- ✓ Workflow: CI runs the tests
- ✓ Workflow: A pre-commit hook or formatter config exists
- ✓ Workflow: A PR template or CODEOWNERS routes the review
- ✓ Guardrails: .gitignore keeps env files out
- ✓ Guardrails: No env file is committed
- ✗ Guardrails: Agent permissions or hooks are configured
- ✗ Guardrails: Pushes are gated on review
- ✓ Environment: A lockfile pins dependencies
- ✓ Environment: The runtime version is pinned
- ✓ Environment: Required settings have an example file
- ✓ Environment: The README says how to set up and run it
