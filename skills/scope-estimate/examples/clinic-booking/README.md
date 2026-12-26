# Example: a physio clinic's online booking

A made-up client: three physiotherapy clinics that want online booking. Nothing here comes from a real project.

1. [scope.md](scope.md) is the client's brief. `lines` numbers its 13 requirements.
2. [draft-estimate.md](draft-estimate.md) is a first pass. `check` fails it ([draft-check.txt](draft-check.txt)): the waitlist, refunds and monthly report were never estimated, the stated P80 and P90 don't match the items, and the practice-software sync has a 1 to 12 day range.
3. [estimate.md](estimate.md) fixes all of that. The sync is split into the one-way import we can see, plus a question about writing back. Setup and QA get their own shared row. `check` passes ([check.txt](check.txt)): P80 is 51.9 days, about 20,760 USD at a made-up 400 USD a day, and 73 days if every item hits its high.
