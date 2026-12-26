# The content review

The automatic checks find gaps in the shape of the documentation. This review finds gaps in what it says. Write the result to `.doc-site/review.md`. The build publishes it as "Gap review" under Documentation health.

## Inputs

- `.doc-site/gaps.json`: the automatic findings. Do not repeat them; refer to them by ID (G-012) where a finding builds on one.
- `.doc-site/state/inventory.json`: each repository's components, config keys, API specs and CI files.
- `.doc-site/corpus/`: every document as Markdown. Paths in this review are relative to it, such as `platform/docs/architecture.md`.
- The source repositories themselves, read-only, to compare what the docs say with the code.

Read the overview and architecture pages first, then each component's README, then decisions, specs and runbooks. On a large corpus, sample: every overview, every decision, and two to three pages per area. Say in the review what you read and what you sampled.

## Questions to answer

1. **Orientation.** Could a new engineer find out from these docs alone what the system does, its parts and how they talk, how to run it locally, how to ship a change, and who owns what?
2. **Agreement with the code.** Do the documented services, endpoints, environment variables, commands, versions and data stores match the inventory and the repositories? A doc that names a service the code no longer has, or misses one it has, is a finding.
3. **Contradictions.** Do two documents disagree about a fact, a decision, a number or an owner? Quote both.
4. **Decisions.** Are the significant choices visible in the code recorded with their reasons: frameworks, data stores, messaging, cloud services, authentication, and anything costly to reverse? Is each decision's status current, and is a superseded decision marked as superseded?
5. **Operations.** For each deployable component: how it is deployed, configured, monitored and alerted on, how it fails and how to recover it, and who is on call.
6. **Security and data.** Authentication, authorization, secrets handling, personal data, retention and backups, at the level the product's risk calls for.
7. **Interfaces.** Is each API, event and integration between components or with vendors described with its contract, errors and versioning?
8. **Open questions.** Which open items and TBDs block work, and who owns each?
9. **Audience.** Is something missing for a reader the docs should serve, such as support, product or auditors?

## Severity

- **High:** a reader would act wrongly or be stuck. For example: contradicting docs on a money or security path, no way to run or deploy a component, or a decision in force with no record.
- **Medium:** a reader would lose significant time or need to ask someone. For example: a missing runbook, a stale architecture overview, or a component with no owner.
- **Low:** polish, or a gap with an easy workaround.

## Format

Write plain Markdown, in the structure below. Links to corpus pages are relative to the corpus root, so they work in the site. Give code evidence as `repo-label:path/to/file:line`.

```markdown
# Gap review

Reviewed on 2026-11-14. Read: every overview and ADR, the READMEs of 9 components, and 2 pages per area from Confluence ENG (34 pages in all). The checks found 41 gaps (gaps.json); this review adds what needs reading to see.

## Summary

Three or four sentences: the state of the documentation, its strongest and weakest areas, and the most important thing to fix.

## Findings

| ID | Severity | Area | Finding | Evidence | Suggested fix |
|---|---|---|---|---|---|
| R-01 | High | Contradiction | The retry limit for payment webhooks is 3 in the runbook and 5 in the spec | [Runbook](platform/docs/runbooks/payments.md) line 40; [Spec](confluence-eng/payments/webhooks.md) line 12 | Decide on one value and correct the other page |
| R-02 | Medium | Code agreement | `billing-worker` is deployed, and no page mentions it | billing:deploy/worker.yaml; G-007 | Add a README: purpose, queues, configuration, alerts |

## Questions for the team

Questions the docs cannot answer and the review cannot settle. Give each the person or team best placed to answer.

## What was not reviewed

Sources or areas you did not read, and why.
```

Number findings R-01, R-02 and so on, and keep the numbers stable when the review is updated. A finding that is resolved is moved to a "Resolved" section with the date, not deleted.
