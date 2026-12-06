"""Check skill front matter and relative links in tracked Markdown files.

Run from the repo root: python3 -I .github/scripts/check_content.py
"""
import re
import subprocess
import sys
from pathlib import Path

errors = []

for skill in sorted(Path("skills").iterdir()):
    if not skill.is_dir():
        continue
    md = skill / "SKILL.md"
    if not md.is_file():
        errors.append(f"{skill}: no SKILL.md")
        continue
    m = re.match(r"---\n(.*?)\n---\n", md.read_text(encoding="utf-8"), re.S)
    if not m:
        errors.append(f"{md}: no YAML front matter")
        continue
    fields = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", m.group(1), re.M))
    if fields.get("name") != skill.name:
        errors.append(f"{md}: name {fields.get('name')!r} does not match folder {skill.name!r}")
    if not fields.get("description", "").strip():
        errors.append(f"{md}: empty or missing description")

files = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True, check=True).stdout.split()
for name in files:
    path = Path(name)
    # Drop fenced and inline code so example links are not checked.
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"`[^`\n]*`", "", text)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"[a-z]+:|#", target):
            continue
        if not (path.parent / target.split("#")[0]).exists():
            errors.append(f"{name}: broken link {target}")

for e in errors:
    print(e)
if errors:
    sys.exit(1)
print("ok")
