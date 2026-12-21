---
name: backbone-claude-code
description: "Moved into full-context-backbone, which replaces it. The card for Claude Code in the full context backbone."
---

> **Moved.** This skill is now part of [full-context-backbone](https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md). This file is a generated copy of [`skills/full-context-backbone/references/claude-code.md`](https://prompts.sidc.ai/skills/full-context-backbone/references/claude-code.md), kept so links to its old address keep working. To install the current version, use https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md or https://prompts.sidc.ai/skills/install.md.

# Claude Code card

The card for Claude Code in the full context backbone. The method, its six layers and the eight-point card contract are in the full-context-backbone skill's [`SKILL.md`](https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md). This file supplies only what is specific to Claude Code.

**Verified on** Claude Code 2.1.112, November 2026, in a working three-agent workspace. Tools change. On your own version, check the commands against `claude --help`, and the paths by looking at them. Correct this card where it differs, and say what you could not check.

## The card

### 1. How to run it unattended

`claude -p "<prompt>"` runs one prompt and exits.

- Run it in a clean environment. Variables inherited from the desktop app can make the command-line sign-in fail.
- The command may not be on every shell's PATH. Where Node is managed by a version manager, call it by its full path.
- Sign in once with `claude auth login`. The desktop app's sign-in is separate.

### 2. What it may touch

- In the desktop app it runs under the app's permission mode. The owner approves risky tool calls.
- Unattended, confine it. Allow edits only inside its own working copy. Give it no shell or web tools unless the task needs them.

### 3. Its limits

- `--max-budget-usd` caps the cost of an unattended run.
- It is usually the most expensive agent per token. Hand it batched, well-scoped work.

### 4. Where it keeps things

- Global instructions: `~/.claude/CLAUDE.md`.
- Transcripts: `~/.claude/projects/<path-slug>/`.
- Memory: each project has its own memory folder. It can be a link into a shared store.
- MCP servers: user scope, in `~/.claude.json`.

### 5. How it loads the rules file

Put one line in `~/.claude/CLAUDE.md` that imports the rules file: `@<path to the rules file>`. Every session then loads it. Verify with a new session, not by reading the file.

### 6. Best at

Planning, review, design and writing. Evidence: it planned and ran the setup this card comes from.

### 7. Worst at

Cheap bulk work. Evidence: its cost per token.

### 8. What another agent must know to hand it work

- It reads its inbox at the start of a task and at the end of a turn. It does not read it while idle.
- When it leads, it dispatches work to the others and commits their changes on their own branches.
- It does not review its own changes.

## How the six layers land

| Layer | In Claude Code |
|---|---|
| **Authority** | The import line in `~/.claude/CLAUDE.md`. A project's own `CLAUDE.md` ranks below it |
| **Map** | Read the map file. Do not search the disk |
| **State** | Read the status file. Check version control yourself |
| **Memory** | Link each project's native memory folder into the shared store, so one store serves every agent |
| **Coordination** | Register an inbox and lease tool as an MCP server at user scope |
| **Transfer** | Use the `handoff` skill for the brief and the report |

## Traps

- **A link is not a load.** A rules file that exists is not a rules file that loaded. Test with a fresh session.
- **Two sign-ins.** The desktop app and the command line each need their own.
- **Memory held back.** Some of its memories may not be cleared for other providers. Keep those out of the shared store until the owner says so.
