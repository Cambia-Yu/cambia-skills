# cambia-skills

A personal collection of agent skills — reusable, agent-readable skill packages for AI coding assistants (ZCode, Claude Code, etc.).

Each skill lives in its own directory named `<YYMMDD>-<slug>`, where `YYMMDD` is the creation date and `<slug>` is the skill name. This keeps the collection naturally sorted by creation time while preserving a readable skill name.

## Skills

| Date | Skill | Description |
|------|-------|-------------|
| 260626 | [wechat-public-article-archive](./260626-wechat-public-article-archive) | Convert public WeChat Official Account articles into Markdown + localized images, and maintain the Chrome capture extension that saves/syncs them. |

## Skill layout convention

```
<YYMMDD>-<slug>/
├── SKILL.md            # Agent-readable skill definition (frontmatter + body)
├── README.md           # Human-readable overview
├── scripts/            # Optional helper scripts
├── templates/          # Optional templates / schemas
└── examples/           # Optional examples
```

## Adding a new skill

1. Create a new directory `<YYMMDD>-<slug>/` at the repo root.
2. Add at least a `SKILL.md` (with frontmatter: `name`, `description`, `version`, `tags`) and a `README.md`.
3. Add a row to the **Skills** table above.
4. Commit.

## Notes

- Skills here are shared publicly. Prefer summary/excerpt/citation guidance in skill bodies; do not include third-party copyrighted full text.
- Skill frontmatter `version` is the skill's own version, independent of any wrapped tool.
