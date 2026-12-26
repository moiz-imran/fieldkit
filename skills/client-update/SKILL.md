---
name: client-update
description: Write a weekly status update for a client or stakeholder from what actually merged, shipped and closed, with each line linked to its PR, release or ticket. A script collects the period's items and marks internal ones (ci, chore, build, test, refactor, dependency bumps), then checks the draft: every client-facing item is in the update or left out on purpose, no link points outside the period, and nothing internal leaks, such as private hosts and addresses, tokens, TODO or WIP notes, or names on a deny list like other clients and codenames. Use when asked for a client update, a weekly status, a stakeholder report or release notes for a non-technical reader.
---

# Client update

`SKILL` below means this skill's directory. Standard library Python only; nothing else to install. The script reads local exports and never uses the network.

```bash
python3 -I SKILL/scripts/client-update.py collect --merged merged.json --releases releases.json \
    --from 2026-12-19 --to 2026-12-25 --out .client-update
python3 -I SKILL/scripts/client-update.py check --items .client-update/items.json --update update.md --deny deny.txt
```

## Ground rules

- The update goes out in the user's name. Draft it, check it, and hand it over. Never send, post or email it yourself unless the user asks, and then only to the people they name.
- Write for the client, not for developers: what they can now do, what got fixed that they might have hit, and anything waiting on them. No Conventional Commit prefixes, branch names or internal ticket keys.
- Don't promise next steps the user hasn't told you. Leave the "Next week" section for them, or fill it only from their own words.
- Keep a `deny.txt` per client with other clients' names, codenames and people who shouldn't be named, and pass it to every `check`.

## Workflow

### 1. Export

With the `gh` CLI, for each repo the client sees:

```bash
gh api -X GET search/issues -f q="type:pr is:merged repo:OWNER/REPO merged:2026-12-19..2026-12-25" -f per_page=100 > merged.json
gh api repos/OWNER/REPO/releases > releases.json
```

A tracker export goes in as CSV with `Key`, `Summary`, `Resolved`, `URL` and, optionally, `Internal` (yes for tickets the client shouldn't see).

### 2. Collect

Run `collect` and read `items.md`. Each item has an ID, a date and whether it's client-facing. A PR is internal when its Conventional Commit type is in `--internal` (default `ci,chore,build,test,refactor,style`) or a label says so. Prereleases are internal. Read any item whose title doesn't make its effect clear before you write about it.

### 3. Write

Write `update.md`:

1. One or two sentences on the week, then whether anything is waiting on the client.
2. **Shipped:** grouped by what the client gets, one bullet each, with links to the items behind it.
3. **Fixes** or **Docs** if the week had them.
4. **Waiting on you** only if something is.

Several small items can share a bullet. An item the client won't care about can stay out, with `--omit U-12`.

### 4. Check

Run `check` until it passes. It fails on a client-facing item that is neither linked nor omitted, a link to a PR, issue or release outside the period, and anything that looks internal. It warns when an internal item is linked and on bullets with no link.

### 5. Report

Give the item counts, what was omitted and why, and the update itself, ready for the user to send.
