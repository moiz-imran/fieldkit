# Takeover audit: umami

Audited at commit 71b7be54 of [umami](https://github.com/umami-software/umami), 2026-12-25. Facts from `takeover-audit scan`; every risk below was checked in the code.

## Summary

umami is an open-source web analytics app: a Next.js and TypeScript app (about 156,000 lines) with a tracker script, a session recorder, and storage in PostgreSQL through Prisma or in ClickHouse. It is in good shape for a takeover: 257 test files, lockfiles, a secret scan in CI, and no folder with 10 or more changes in the last year where one person made 80% of them. The top risks are that release images ship without a test run (R-01), that every query exists twice, once per database, while CI tests neither database for real (R-02), and that the workflows holding Docker Hub credentials run actions by tag, not by commit (R-03).

## Risk register

| ID | Risk | Severity | Evidence | First step |
|---|---|---|---|---|
| R-01 | Release images are built and pushed to GHCR and Docker Hub on a version tag with no test step, so a tag on a failing commit still ships | Medium | `.github/workflows/cd.yml:20-28`, tests only in `.github/workflows/ci.yml:37-39` | Make the release job wait for CI to pass on the tagged commit |
| R-02 | 78 query files each hold a PostgreSQL and a ClickHouse version, and CI runs only unit tests; the API suites against each database never run in CI, so the two versions can drift apart | Medium | `src/lib/db.ts:26-40`, `src/queries/sql/getWebsiteStats.ts:20-23`, `package.json:63-64` | Add `test:api` and `test:api:clickhouse` to CI with service containers |
| R-03 | The workflows that log into Docker Hub run actions by version tag, including a third-party build action, so a moved tag could run new code with the credentials | Medium | `.github/workflows/cd.yml:43-49`, `.github/workflows/cd-cloud.yml:21-28` | Pin every action to a commit SHA and let Dependabot move the pins |
| R-04 | Two of the busiest large files have no direct tests: the heatmap report (1,079 lines, 34 changes in a year) and the session recorder (730 lines of untyped JavaScript, 26 changes) | Medium | `src/app/(main)/websites/[websiteId]/(reports)/heatmaps/Heatmap.tsx`, `src/recorder/index.js` | Add tests around the recorder's event capture before its next change |
| R-05 | `runQuery` returns nothing for any database other than PostgreSQL or ClickHouse, and `SKIP_DB_CHECK` skips the startup check that would catch a wrong `DATABASE_URL` | Low | `src/lib/db.ts:35-40`, `scripts/check-db.js:11-13` | Throw an error for an unknown database type |
| R-06 | Every build sends version and platform details to api.umami.is unless `DISABLE_TELEMETRY` is set, which a client deployment may need to switch off | Low | `scripts/postbuild.js:5-6`, `scripts/telemetry.js:9` | Decide the telemetry setting per deployment and document it |
| R-07 | Required settings live only in the README, with no `.env` example and no architecture docs, so a new developer learns the two-database design from the code | Low | `README.md:46-47`, `src/lib/db.ts:26-40` | Add `.env.example` and a one-page overview of the storage paths |

## First 30 days

- Days 1-5: gate releases on CI (R-01) and pin the Docker Hub workflows' actions to SHAs (R-03). Decide the telemetry setting for each deployment (R-06).
- Days 6-15: run the API suites against PostgreSQL and ClickHouse in CI (R-02). Add recorder tests before anyone changes `src/recorder/index.js` (R-04).
- Days 16-30: write `.env.example` and a storage overview (R-07), and make `runQuery` fail loudly on an unknown database (R-05). Pair on one heatmap change to spread how it works (R-04).

## Questions for the previous team

- Which database do production deployments use, and is the PostgreSQL path still a first-class target or a fallback? (R-02)
- What deploys the `cloud-latest` image after `cd-cloud.yml` pushes it, and who can push to the `cloud` branch? (R-03)
- Is there a manual test step before tagging a release today? (R-01)
- Are the API suites run anywhere outside CI, for example before a release? (R-02)

## What was not checked

- Dependency licenses and known vulnerabilities: the scan runs offline. The gitleaks workflow covers committed secrets only.
- History older than 12 months: the clone is shallow from December 2025.
- Runtime behaviour, production data and the infrastructure behind the Docker images.
