#!/usr/bin/env bash
# Symlink every skill in this repo into ~/.claude/skills, so edits here are live immediately.
set -euo pipefail
repo="$(cd "$(dirname "$0")" && pwd)"
dest="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
mkdir -p "$dest"
for skill in "$repo"/*/SKILL.md; do
  dir="$(dirname "$skill")"; name="$(basename "$dir")"; link="$dest/$name"
  if [ -L "$link" ]; then
    ln -sfn "$dir" "$link"
  elif [ -e "$link" ]; then
    echo "skip $name: $link exists and is not a symlink (move it away first)" >&2; continue
  else
    ln -s "$dir" "$link"
  fi
  echo "linked $name -> $dir"
done
