# Twe agent skills

[Agent Skills](https://agentskills.io) that teach a coding agent (Claude Code, Cursor, Codex,
Gemini CLI, Copilot and others) to write, check and ship Twe games. An agent reads each
skill's description and loads the body only when a task matches.

| Skill | Loads for |
|---|---|
| [`twe-core`](twe-core/SKILL.md) | writing and debugging `.twe` code: scenes, states, entities, input, HUDs, the `twec verify` then run loop; carries the full [language primer](twe-core/references/primer.md) |
| [`twe-3d`](twe-3d/SKILL.md) | 3D scenes: `look:` blocks, models and animation, procedural materials, lights, post-effects, particles, the camera |
| [`twe-ship`](twe-ship/SKILL.md) | `twec build` for the browser and the desktop, `twe.toml`, assets, publishing |

## Install

With the [`skills`](https://www.npmjs.com/package/skills) CLI, which detects the agent you use:

```bash
npx skills add Tusdang-ctw/Twe-language
```

By hand: copy the three folders into your agent's skills directory. For Claude Code that is
`.claude/skills/` in a game project, or `~/.claude/skills/` for every project.

The skills call `twec`; put it on the `PATH`, or tell the agent where it is.

## How they stay correct

`cargo test --test skills` (in CI with the rest of the suite) checks that:

- each skill follows the format: frontmatter with exactly `name` and `description`, a "Not
  for" clause naming the neighbouring skill, under 500 lines, a `## Gotchas` table and a dated
  `## Version notes` section;
- every ` ```twe ` block passes `twec verify` with no errors or warnings;
- every `namespace.function(...)` a skill mentions is a real builtin (`twec stdlib`);
- `twe-core/references/primer.md` is identical to [`docs/llm-primer.md`](../docs/llm-primer.md).
  After editing the primer: `cp docs/llm-primer.md skills/twe-core/references/primer.md`.

Each Gotchas row is a trap a model or a programmer coming from another language has hit;
where `twec verify` reports it, the row names the diagnostic kind. When you find a new trap,
add a row, and if `verify` could prove it, add the check too (`src/habit_check.rs` is where
the 2026-11-21 ones live).
