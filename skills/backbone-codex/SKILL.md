---
name: backbone-codex
description: "Moved into full-context-backbone, which replaces it. The card for Codex in the full context backbone."
---

> **Moved.** This skill is now part of [full-context-backbone](https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md). This file is a generated copy of [`skills/full-context-backbone/references/codex.md`](https://prompts.sidc.ai/skills/full-context-backbone/references/codex.md), kept so links to its old address keep working. To install the current version, use https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md or https://prompts.sidc.ai/skills/install.md.

# Codex card

The card for Codex in the full context backbone. The method, its six layers and the eight-point card contract are in the full-context-backbone skill's [`SKILL.md`](https://prompts.sidc.ai/skills/full-context-backbone/SKILL.md). This file supplies only what is specific to the Codex command-line agent.

**Verified on** codex-cli 0.171 (alpha), November 2026, in a working three-agent workspace. Codex checked the commands itself, against its own help pages. Tools change. On your own version, check the commands against `codex --help` and `codex exec --help`, and the paths by looking at them. Correct this card where it differs, and say what you could not check.

## The card

### 1. How to run it unattended

```sh
codex --no-daemon -a never exec -C WORKING_COPY --sandbox workspace-write --json -o RESULT_FILE - < TASK_FILE
```

- `--no-daemon` avoids sharing a background server.
- `-a never` never asks for approval. A command that fails goes back to the model.
- The words in capitals are placeholders. The final `- < TASK_FILE` reads the task from a file.
- Outside a Git repository, add `--skip-git-repo-check`.
- `-m MODEL` chooses a model. `-c key=value` overrides configuration for one run.
- `--add-dir DIR` widens the writable roots. Use it only when the task needs it.
- `--json` prints events to standard output, one JSON object per line. `-o` writes the agent's last message, not the whole event stream.

### 2. What it may touch

- Sandbox modes: `read-only`, `workspace-write`, `danger-full-access`.
- Approval options: `on-request`, `never`.
- `--dangerously-bypass-approvals-and-sandbox` turns off both approvals and the sandbox. Do not use it for shared dispatch.

### 3. Its limits

- `exec` shows no hard cap on cost, turns, tokens or time.
- A dispatcher must add its own timeout and its own usage accounting. A budget written in the prompt is advisory.

### 4. Where it keeps things

- Home: `~/.codex`. `CODEX_HOME` selects another home with separate configuration and state.
- Global instructions: `~/.codex/AGENTS.md`.
- Sessions: `~/.codex/sessions`. Archived sessions: `~/.codex/archived_sessions`.
- Memory: `~/.codex/memories`.
- State and history are in databases under the home folder. Do not edit them directly.
- Archive a session with `codex --no-daemon archive <id>`. Undo it with `codex unarchive <id>`.

### 5. How it loads the rules file

Make `~/.codex/AGENTS.md` a link to the rules file. If you change the home folder, wire the link again. It does not follow.

### 6. Best at

Bounded debugging and evidence-driven backend work. Evidence: asked to describe itself, it checked its own command-line help and schema instead of guessing.

### 7. Worst at

Subjective design direction without examples. This is its own assessment. No design outcome was measured.

### 8. What another agent must know to hand it work

A handoff to Codex needs:

- a scope the owner authorized;
- the exact repository, working copy and branch;
- the checks that show the work is acceptable;
- a budget and a named reviewer.

Messages give it context, not authority. It reports changed files, the branch, the checks, the failures and what it did not verify.

## How the six layers land

| Layer | In Codex |
|---|---|
| **Authority** | The link at `~/.codex/AGENTS.md`. A project's own `AGENTS.md` ranks below it |
| **Map** | Read the map file. Do not search the disk |
| **State** | Read the status file. Check version control yourself |
| **Memory** | Export durable facts from its own memory into the shared store. Its own store may be empty |
| **Coordination** | Register an inbox and lease tool as an MCP server in its configuration |
| **Transfer** | Use the `handoff` skill for the brief and the report |

## Traps

- **A read-only checkout.** If the sandbox makes the repository's own data read-only, it cannot create a branch or commit. The lead session commits its work for it.
- **No cap flags.** `exec --help` lists no cost, turn, token or time cap. An unattended run with no timeout can run long.
- **Scratch is not memory.** Its temporary folders are not a place to keep facts.
