# Takeover audit: PROJECT

Audited at commit `HEAD SHA`, DATE. Facts from `takeover-audit scan`; every risk below was checked in the code.

## Summary

One paragraph: what the system is, who uses it, the stack, and its state in one sentence. Then the top three risks by ID.

## Risk register

| ID | Risk | Severity | Evidence | First step |
|---|---|---|---|---|
| R-01 | What can go wrong, in one sentence | High | `path/to/file.ext:12-18` | The first thing to do about it |

## First 30 days

- Days 1-5: steps that remove High risks (R-01).
- Days 6-15: steps that make change safe, like tests around hotspots.
- Days 16-30: steps that spread knowledge and pay down Medium risks.

## Questions for the previous team

- One question per line, each tied to a risk or an unknown.

## What was not checked

- Dependency licenses and known vulnerabilities: the scan runs offline.
- Runtime behaviour, production data and infrastructure outside the repo.
