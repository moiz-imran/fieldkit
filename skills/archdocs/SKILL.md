---
name: archdocs
description: Old name of the arch-docs skill (architecture docs), kept until the next fieldkit release so existing setups keep working. Use arch-docs instead. Load this only when someone asks for archdocs by name.
---

# archdocs is now arch-docs

This skill was renamed to [arch-docs](../arch-docs/SKILL.md) in fieldkit 1.1.0. Follow that skill. Replace `archdocs` with `arch-docs` in its commands, so `SKILL/scripts/archdocs.py` becomes `SKILL/scripts/arch-docs.py` in the `arch-docs` folder.

`scripts/archdocs.py` here still runs `arch-docs` for anything that calls the old path. This folder goes away in the next release.
