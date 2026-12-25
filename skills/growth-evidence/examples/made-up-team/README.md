# Example: a made-up engineer's half-year

Everything here is made up: the person (`riley-ng`), the team, the repos and the tickets. The exports have the same shape as `gh api search/issues` results.

1. `collect` turned [authored.json](authored.json), [reviewed.json](reviewed.json) and [tickets.csv](tickets.csv) into 32 numbered items for July to December 2026 ([evidence.md](out/evidence.md)). It dropped one PR from June and one review of Riley's own PR.
2. [draft-notes.md](draft-notes.md) is a typical first draft. `check` fails it six times ([draft-check.txt](draft-check.txt)): a score before any behaviour and bullets after it, three claims with no evidence, and a sick week written down. It also warns about a label ("smart") and that 4 of its 5 citations are from the last six weeks.
3. [notes.md](notes.md) is the revised version. It cites 20 of the 32 items across all six months, describes before it scores, and raises an open question: a draft PR that has been open since September. `check` passes ([check.txt](check.txt)).
