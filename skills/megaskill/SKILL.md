---
name: megaskill
description: Sets up and tunes a person's whole agent system in one pass. Every agent gets full context, work moves between agents with nothing lost, shell output costs fewer tokens, every change is checked and every instruction tested, and the writing and the files come out plain and lean. Carries the six skills from prompts.sidc.ai, a guide to RTK (Rust Token Killer) and a guide to verification and validation loops. Use when the user asks to make their system wow, overhaul or set up how their agents work, get Claude Code, Codex, Vibe or Gemini working together, cut token use, or apply every skill at once.
---

# MegaSkill

Most agent setups fail the same few ways. Each agent starts without the context it needs. Work changes hands and loses half of what was known. Agents read pages of shell output they did not need. Changes are called done without proof. Instructions nobody has tested get trusted. Notes pile up until nobody can find the true one.

This skill fixes all of them in one pass, in the order they depend on each other. It carries everything it needs:

| Part | What it fixes | Where it lives |
|---|---|---|
| Full context backbone | Agents start without context | `parts/full-context-backbone/` |
| Handoff | Work loses what was known when it changes hands | `parts/handoff/` |
| RTK | Agents spend tokens on shell output | `references/rtk.md` |
| Verification and validation loops | Changes are called done without proof | `references/loops.md` |
| Fresh agent test | Instructions are trusted before anyone tests them | `parts/fresh-agent-test/` |
| Claims audit | Public claims say more than the sources do | `parts/claims-audit/` |
| Plainspoken | Rules and briefs are hard to read | `parts/plainspoken/` |
| Grooming | Notes and files pile up | `parts/grooming/` |

Each folder in `parts/` is a full copy of that skill, refreshed every time the collection is built. `README.md` in each is that skill's `SKILL.md`. If the same skill is also installed on its own, read that copy instead: it may carry the person's local settings. Read a part when its phase starts, not before.

## The rules for the whole pass

- **Plan first, then ask.** Nothing changes until the person has seen the plan and said yes.
- **Read before you write.** The first phase changes nothing.
- **Ask before you install anything.** RTK is software. So is any tool a part suggests.
- **Never delete.** Move what goes to an archive folder the person names, and say so.
- **One writer per file.** If another agent is working here, lease the files first or leave them alone.
- **Prove each phase before the next.** Each phase ends with its check. A phase that fails its check stops the pass.
- **Say what you did not do.** The last report lists what was skipped and what was not verified.

## Phase 0: Look

Change nothing. Find out what is there.

1. Which agents does the person use here? Claude Code, Codex, Vibe, Gemini CLI, others. Which ones run at the same time?
2. Where do instructions live now? Rules files (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`), skills folders, memory, notes. Read them.
3. What goes wrong today? Ask the person for two or three recent examples. Their examples beat your guesses.
4. Is RTK installed (`rtk gain` answers)? Is there a way to lease files or pass messages between agents?
5. What must never happen without asking them?

Then write the plan: one short list per phase, saying which files you will create or change and where. Mark every step that installs software, writes outside the project, or touches another agent's configuration. Ask for a yes on the whole plan, and a separate yes for each marked step.

## Phase 1: Coordinate

Read `parts/full-context-backbone/README.md`, then follow its section on building it. It sets up six things in fixed places: whose word counts, a map of where things are, what is true right now, shared memory, who else is working, and how work moves. Use the agent cards in `parts/full-context-backbone/references/` for each tool the person named.

Then read `parts/handoff/README.md`. Put its brief template where every agent will find it, and add one line to the rules file: work that changes hands goes with a brief, and finished work comes back with a report.

**Check:** start a new session in each agent the person uses. Ask it, cold, three questions: where the rules live, what it must not do without asking, and how it would hand work to another agent. Every agent answers all three from the files, not from you.

## Phase 2: Spend less

Read `references/rtk.md`. With the person's yes, install RTK and set it up for each agent they use. If they say no, skip to the next phase and note it.

**Check:** run a few ordinary commands through each agent, then `rtk gain`. Report the saving it shows, and say that its token counts are estimates.

## Phase 3: Verify

Read `references/loops.md`. Write its two loops into the rules file, in the person's words where they gave any: the verification loop for every change, and the validation loop before anything goes to other people.

Then put the loop to work on the setup itself:

- Read `parts/fresh-agent-test/README.md`. Give the new rules file, and any skill or brief written in this pass, to a fresh agent. Fix the words where it stumbles. Two clean runs in a row is a pass.
- If the person publishes claims about themselves or their work (a CV, a bio, a site), offer `parts/claims-audit/README.md` as a separate task. Do not start it in this pass without a yes.

**Check:** the fresh agent test passes on the rules file.

## Phase 4: Refine

Read `parts/plainspoken/README.md`. Edit the rules file and every brief written in this pass so a tired reader gets them in one read. Keep every rule; cut the words around it.

Read `parts/grooming/README.md`. Run its inventory on the places Phase 0 found: duplicate rules files, stale notes, skills that say the same thing twice. Propose what to keep, merge, refresh or archive. Do only what the person approves. Archive; never delete.

**Check:** one source for each rule. If the same rule appears in two files, one of them points at the other.

## Phase 5: Prove it

End with one short report, written with plainspoken:

- **Before and after.** For each thing that went wrong in Phase 0, what is different now.
- **Numbers you measured.** The RTK saving, the files merged or archived, the instructions that passed the fresh agent test and in how many runs.
- **What needs a yes.** Anything left waiting on the person.
- **What you did not do or could not verify.** Every skipped phase, and why.

Offer one next step, the one with the most effect for the least work.

## When to run only part of it

The phases stand on their own. If the person asks for one thing, run that phase and its check, and leave the rest:

- "My agents keep losing context." Phase 1.
- "This costs too much." Phase 2.
- "It says done but it isn't." Phase 3.
- "My notes are a mess." Phase 4.

## What this skill cannot do

- It cannot make an agent obey a rule it never reads. The check in Phase 1 is how you find out.
- It cannot measure quality the person has not described. The validation loop needs their words for what good looks like.
- It does not replace the parts. Each part has more than this page says. When a phase gets hard, read the part in full.
