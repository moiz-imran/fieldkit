---
name: docsite
description: Old name of the doc-site skill (doc sites), kept until the next fieldkit release so existing setups keep working. Use doc-site instead. Load this only when someone asks for docsite by name.
---

# docsite is now doc-site

This skill was renamed to [doc-site](../doc-site/SKILL.md) in fieldkit 1.1.0. Follow that skill. Replace `docsite` with `doc-site` in its commands, so `SKILL/scripts/docsite.py` becomes `SKILL/scripts/doc-site.py` in the `doc-site` folder.

`scripts/docsite.py` here still runs `doc-site` for anything that calls the old path. This folder goes away in the next release.
