# Verification and validation loops

Two questions, asked at different times.

- **Verification: did we build it right?** The work does what it was meant to do. Asked after every change.
- **Validation: did we build the right thing?** The work is what the person needed. Asked before anything reaches other people.

An agent that only verifies ships the wrong thing well. An agent that only validates ships the right thing broken. Run both.

## The verification loop

After every change, before you say it is done:

1. **Name the check that would prove it.** The narrowest one: a syntax check, a build, the one failing test, the page at a phone width and a desktop width, a link check. If no check exists, say so; do not call it done.
2. **Run it, and read the output.** All of it, not the last line. A green build with a warning in it is a warning.
3. **If it fails, fix the cause, not the check.** Never weaken a test, skip a step or loosen a rule to get a pass.
4. **Run it again.** A fix can break something that worked, so run the whole check, not only the part you fixed.
5. **Stop after three failed fixes** of the same thing. Report what you tried and what you saw. A fourth guess is rarely better than a person's look.

Then report in three lines: what changed, how you checked it (the command and what it showed), and what you did not check.

### Pick the check by the change

| Change | The check |
|---|---|
| Code | The build, the tests that cover it, then the thing running |
| A page or screen | Open it at phone and desktop widths, use it with the keyboard, read the console |
| A config or rules file | Parse it, then start a new session and see it take effect |
| Data or a migration | Count before and after; spot-check rows |
| Writing | Read it aloud, or have a fresh agent summarise it back |

## The validation loop

Before work goes to anyone else (a push, a post, a send, a published page):

1. **Restate the goal in the person's words.** If you cannot, ask before you go on.
2. **Show the result, not a description of it.** A screenshot, a diff, a link. Wait for a yes on anything that cannot be taken back.
3. **Test instructions on a reader who was not there.** Any rule, skill, prompt or brief goes through the fresh agent test before others rely on it.
4. **Check claims against sources.** Anything said in public about people or results goes through the claims audit.
5. **Get a second reader.** The author of a change is never its only reviewer. Another agent, a fresh session, or the person.

## How often

| When | Verification | Validation |
|---|---|---|
| Every change | Yes | No |
| End of a task | Yes, the whole set | Restate the goal; show the result |
| Before anything public or permanent | Yes | All five steps |

## Signs the loops are missing

- "Done" with no command or screenshot behind it.
- A test changed in the same commit as the code it tests, to pass.
- The same bug fixed twice.
- A rule that every agent follows differently.
- A claim on a page that nobody can source.
