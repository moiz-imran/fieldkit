#!/usr/bin/env bash
# Symlink every skill in skills/ into the folders that Claude Code and Codex read.
# Re-run after you add a skill. A real file or folder in the way is skipped and reported.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

for dest in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
  mkdir -p "$dest"
  for src in "$here"/skills/*/; do
    name="$(basename "$src")"
    target="$dest/$name"
    if [ -L "$target" ]; then
      ln -sfn "${src%/}" "$target"
      echo "linked   $target"
    elif [ -e "$target" ]; then
      echo "skipped  $target (a real file or folder is there)"
    else
      ln -s "${src%/}" "$target"
      echo "linked   $target"
    fi
  done
done
