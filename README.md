# claude-skills

Personal [Claude Code](https://claude.com/claude-code) skills.

| Skill | What it does |
| --- | --- |
| [`scala-style`](scala-style/SKILL.md) | General Scala 3 writing style: pure FP, given-based DI, braces syntax, naming. |
| [`pr-walkthrough`](pr-walkthrough/SKILL.md) | Builds a single-file HTML review aid for a pull request. |

## Install

```sh
git clone git@github.com:kubukoz/claude-skills.git ~/projects/claude-skills
~/projects/claude-skills/install.sh
```

`install.sh` symlinks each skill directory into `~/.claude/skills/`. Claude Code reads the skills
straight from this checkout, so local edits take effect right away. Commit and push them as usual.
Run it again after adding a new skill (any top-level directory with a `SKILL.md`).
