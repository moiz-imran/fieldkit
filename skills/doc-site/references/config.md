# doc-site.json

All paths are relative to the directory that holds `doc-site.json`. Fields left out take their default. `kinds` and `expect` replace the defaults entirely when given, so `init` writes the defaults out for you to edit.

```json
{
  "title": "Acme platform documentation",
  "home": "intro.md",
  "sources": [
    {"path": "..", "label": "platform", "type": "repo", "exclude": ["**/CHANGELOG.md", "third_party/**"]},
    {"path": "../../billing-service", "label": "billing", "type": "repo"},
    {"path": "inbox/confluence-ENG", "label": "Confluence ENG", "type": "docs"},
    {"path": "/Users/me/Downloads/ARCH-export.zip", "label": "Architecture space", "type": "confluence"},
    {"path": "inbox/converted/requirements", "label": "Requirements", "type": "docs"}
  ],
  "ids": [
    {"name": "ADR", "pattern": "ADR-\\d{4}"},
    {"name": "Requirement", "pattern": "(?:FR|NFR)-\\d{2,3}", "expect_refs": true},
    {"name": "Jira", "pattern": "(?:PLAT|BILL)-\\d+", "url": "https://acme.atlassian.net/browse/{id}"}
  ],
  "sections": [
    {"title": "Decisions", "match": ["**/adr/**", "**/decisions/**"]},
    {"title": "Runbooks", "match": ["**/runbooks/**"]}
  ],
  "kinds": {
    "adr": {"match": ["**/adr/**"], "require": ["status", "context", "decision", "consequence"]},
    "service": {"match": ["*/services/*/README.md"], "require": ["owner", "run|setup", "deploy", "depend"]}
  },
  "expect": [
    {"name": "Getting started", "keywords": ["getting started", "onboarding", "setup"]},
    {"name": "Data retention", "keywords": ["retention", "deletion"], "why": "Customer data is regulated"}
  ],
  "stale_days": 365,
  "min_words": 60,
  "orphans": true,
  "mermaid": true,
  "meta_fields": ["status", "date", "owner", "authors", "tags"],
  "ignore_gaps": [
    {"category": "orphan-page", "page": "platform/docs/archive/**"},
    {"category": "undefined-term", "title": "“SKU”"}
  ]
}
```

## Fields

| Field | Meaning |
|---|---|
| title | The site name, shown in the header and on the home page |
| home | Optional Markdown file shown at the top of the home page |
| sources[].path | A directory, a single file or a `.zip` |
| sources[].label | The name in the menu. Its slug is the source's folder in the corpus, so links between sources resolve when labels match folder names |
| sources[].type | `repo`: Markdown and MDX, plus a code inventory. `docs`: Markdown, text, HTML and images. `confluence`: an HTML export |
| sources[].include, exclude | Globs over paths inside the source. `**/` matches any depth. The default excludes cover dependency, build and VCS directories |
| sources[].scan_code | Inventory code in a source whose type is not `repo` |
| sources[].git_dates | `false` skips the git history scan for last-changed dates |
| ids[].pattern | A regular expression for one ID scheme. It is matched only as a whole token |
| ids[].url | A link template with `{id}`, for IDs defined outside the docs. They link out and are never reported as undefined |
| ids[].expect_refs | Report IDs of this type that are defined but never referred to |
| sections | Menu groups. A page goes to the first section whose glob matches it; the remaining pages are listed under their source |
| kinds | Page types with required sections. Each `require` entry is satisfied by a heading containing it, a front matter key starting with it, or a `Name:` line. `a|b` accepts either |
| expect | Kinds of documentation the project should have. Each is satisfied by a page whose title or path contains a keyword as a word, or whose path matches a `match` glob |
| stale_days, min_words | Thresholds for the stale and thin page checks |
| orphans | `false` turns off the orphan page check |
| meta_fields | Front matter keys shown as chips under a page title |
| health | `false` leaves out the documentation-health pages and the stats on the home page, for a site that is only the docs. Default `true` |
| nav | `folders` puts each source's folders straight into the menu, named from the folder (`09-architecture-decisions` reads "9. Architecture decisions"), and shows that name above each page. A `home` page inside a source is served as the home page. Default `sources`, a menu group per source. arch-docs builds with `folders` |
| footer | Text shown after the build date, such as the commits the docs describe |
| ignore_gaps | Accepted gaps. Each rule may give `category`, `page` (a glob) and `title` (a substring); a gap matching every field given is dropped |

## Where an ID counts as defined

In order of precedence: a page's front matter `id`; a heading that starts with the ID (`## ADR-0007: ...`); the first cell of a table row (`| NFR-04 | ... |`). Every other occurrence is a reference, and links to the definition.

## Glossary

A page is a glossary when its front matter has `kind: glossary`, its file name starts with `glossary` or `terminology`, or it is the index or README of a folder with that name (`12-glossary/index.md`). Terms are read from two-column tables, `**Term**: definition` lines, definition lists (`Term` then `: definition`) and headings followed by a paragraph. The first use of each term on every other page shows its definition on hover.
