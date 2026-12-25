# Facts: umami

Measured 2026-12-25 by takeover-audit. Every number below comes from the files and the git history; nothing is estimated.

## Size

- Lines by language: TypeScript 124,860, SQL 2,908, JavaScript 1,504, CSS 1,110, Shell 21
- Source files 1253, test files 257, test-to-source line ratio 0.37
- TODO/FIXME/HACK markers: 0

## Dependencies

- `package.json` (npm): 93 deps, lockfile pins 85 version ranges
- `packages/api-client/package.json` (npm): 4 deps, lockfile pins 4 version ranges
- `packages/mcp/package.json` (npm): 8 deps, lockfile pins 8 version ranges, runtime >=20

## CI and docs

- `.github/workflows/cd-cloud.yml`: tests no, lint no, deploy yes
- `.github/workflows/cd.yml`: tests no, lint no, deploy yes
- `.github/workflows/ci.yml`: tests yes, lint yes, deploy no
- `.github/workflows/gitleaks.yml`: tests no, lint no, deploy no
- `.github/workflows/stale-issues.yml`: tests no, lint no, deploy no
- readme `README.md`, contributing `CONTRIBUTING.md`, license `LICENSE`, env_example missing, architecture missing, agents missing, docker `Dockerfile`
- License kind: MIT; README lines: 135

## Secrets

- None matched

## History

- First commit 2025-12-03, last commit 2026-12-02 (shallow clone: first commit is the clone's, not the project's)
- Last 12 months: 1216 commits by 130 authors

Hotspots (changed often and large):

- `src/components/messages.ts`: 65 commits, 550 lines, 9 authors
- `src/lib/constants.ts`: 41 commits, 778 lines, 12 authors
- `src/app/(main)/websites/[websiteId]/(reports)/heatmaps/Heatmap.tsx`: 34 commits, 1079 lines, 5 authors
- `src/lib/prisma.ts`: 32 commits, 954 lines, 7 authors
- `src/lib/types.ts`: 39 commits, 401 lines, 6 authors
- `src/lib/clickhouse.ts`: 28 commits, 777 lines, 5 authors
- `src/app/(main)/boards/[boardId]/BoardComponentSelect.tsx`: 32 commits, 573 lines, 4 authors
- `src/recorder/index.js`: 26 commits, 730 lines, 4 authors
- `src/tracker/index.ts`: 24 commits, 814 lines, 9 authors
- `src/lib/schema.ts`: 30 commits, 427 lines, 4 authors

Areas (top folder, share of commits by its most active author):

- `src/app`: 617 commits, 50 authors, top author 44%
- `src/components`: 331 commits, 27 authors, top author 42%
- `src/lib`: 268 commits, 41 authors, top author 46%
- `(root)`: 237 commits, 21 authors, top author 37%
- `src/queries`: 230 commits, 27 authors, top author 62%
- `public/intl`: 130 commits, 27 authors, top author 28%
- `src/tracker`: 50 commits, 11 authors, top author 28%
- `prisma/migrations`: 47 commits, 5 authors, top author 55%
- `packages/api-client`: 44 commits, 6 authors, top author 39%
- `scripts`: 42 commits, 7 authors, top author 33%
- `src/permissions`: 40 commits, 5 authors, top author 48%
- `prisma`: 39 commits, 5 authors, top author 49%
