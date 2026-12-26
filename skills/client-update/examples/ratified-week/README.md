# Example: a week of ratified

A real run on [ratified](https://github.com/moiz-imran/ratified), the author's own public repo, for December 19 to 25, 2026, written as if for a stakeholder. The exports were trimmed to the fields the script reads. `deny.txt` holds made-up names.

1. `collect` found 20 items: 18 merged PRs and 2 releases ([items.md](out/items.md)). 15 are client-facing; the release PRs, CI changes and a plugin move are internal.
2. [draft-update.md](draft-update.md) is a quick first draft. `check` fails it 14 times ([draft-check.txt](draft-check.txt)): 11 client-facing items left out, a localhost link, a WIP note and a name from the deny list.
3. [update.md](update.md) covers 14 of the 15, groups the small docs changes, and leaves one slide-deck tweak out on purpose (`--omit U-12`). `check` passes ([check.txt](check.txt)).
