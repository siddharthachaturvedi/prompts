# RTK: fewer tokens on shell output

RTK (Rust Token Killer) is a free command-line tool. It sits between an agent and the shell and trims what commands print before the agent reads it: only the failing tests, a short `git status`, lint results grouped. Its makers say this cuts the tokens spent on command output by 60 to 90 percent.

Source: https://github.com/rtk-ai/rtk, read on 6 December 2026. Commands change. If one below fails, read the project page again before trying anything else.

## Before you install

RTK is software. Ask the person first, and say what it changes: a hook in each agent's settings that rewrites shell commands, so `git status` runs as `rtk git status`. The agent's own file tools (read, search) are not touched.

Two things to check before you install:

- **The right package.** A different project called `rtk` exists on crates.io. Install from one of the sources below, then confirm that `rtk gain` answers.
- **The license.** The command-line tool is Apache 2.0. Two optional extras, the pipeline engine and the proxy, are under the Business Source License (BUSL 1.1). This guide uses only the command-line tool.

## Install

| Where | Command |
|---|---|
| macOS, or Linux with Homebrew | `brew install rtk` |
| Windows | `winget install rtk-ai.rtk` |
| Linux, macOS, WSL | `curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh \| sh` |

Prefer the package manager. If the person wants only Apache-licensed code, the project offers an open-source edition: `brew install rtk-ai/tap/rtk-oss`.

## Set it up for each agent

`-g` sets it up for every project. Without it, only the current one.

| Agent | Command | How it works |
|---|---|---|
| Claude Code | `rtk init -g` | Hook: rewrites commands automatically |
| Codex | `rtk init -g --codex` | Hook |
| Mistral Vibe | `rtk init -g --agent vibe` | Hook |
| Gemini CLI | `rtk init -g --gemini` | Hook |
| Cursor | `rtk init -g --agent cursor` | Hook |
| GitHub Copilot | `rtk init -g --copilot` | Hook |
| Windsurf | `rtk init -g --agent windsurf` | Rules file only |
| Cline, Roo Code | `rtk init --agent cline` | Rules file only |

For an agent set up with a rules file only, RTK asks the model to prefer `rtk` commands. Nothing is automatic, so check that it does.

Start a new session in each agent afterwards, so it picks up the hook.

## Check the saving

- `rtk gain`: the total saved so far.
- `rtk gain --daily` or `rtk gain --graph`: by day.
- `rtk discover`: commands that could have been trimmed and were not.

Report the number, and say how it is measured: RTK estimates tokens as bytes divided by four. The percentage is fair; the absolute count is approximate. A 90 percent cut in command output is not a 90 percent cut in cost, because output is only part of what an agent reads.

## Leave alone

- **Telemetry** is off unless someone turns it on. Do not turn it on.
- **`rtk pipeline add`** runs pipeline definitions written by other people, which can rewrite commands and send content to a model. Do not add one without reading it and asking the person.
- **If a filter fails**, RTK passes the raw output through and keeps the exit code. Nothing breaks; that command just saves nothing.
