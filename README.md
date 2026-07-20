# Claude Code power-user kit

Four commands and four hooks that make Claude Code meaningfully more reliable. Extracted from a larger
personal system; **these pieces carry no personal data and work on day one for anyone.**

Everything here is self-contained — no database, no server, no API key.

---

## The one that matters most

**`commands/loop-engineer.md`** (314 lines) — a complete methodology for driving a coding task through
an agent without the agent grading its own homework.

Five moves: **Discovery** (decompose into work items with dependencies) → **Handoff** (one git worktree
per task, isolated at handoff rather than at merge) → **Execute** (a generator, then a *separate*
evaluator briefed to assume the work is broken until proven otherwise) → **Persist** (state, decisions,
token spend; rejections go to a human inbox) → **Schedule** (PRs only for verified work).

The non-negotiable: **the evaluator is never the same model or turn as the generator.** Without that,
the loop is an agent nodding at itself.

It also names the anti-patterns (self-grading, no checkpoint, skipping worktrees, silent retries) and
the real costs (verification debt, token blowout, comprehension rot).

Pure prose. No dependencies. Read it even if you install nothing else.

---

## Install

```bash
git clone <this-repo> ~/claude-power-kit
cp ~/claude-power-kit/commands/*.md ~/.claude/commands/
```

Commands are then available as `/loop-engineer`, `/skill-capture`, `/skill-promote`, `/curate`.

For the hooks, add to `~/.claude/settings.json` (adjust the path):

```json
{
  "hooks": {
    "PostToolUse": [
      { "matcher": "Edit|Write|MultiEdit",
        "hooks": [{ "type": "command",
                    "command": "python3 $HOME/claude-power-kit/hooks/edit-guardrail-hook.py" }] }
    ],
    "PreToolUse": [
      { "matcher": "Bash",
        "hooks": [{ "type": "command",
                    "command": "python3 $HOME/claude-power-kit/hooks/corner-live-hook.py" }] }
    ],
    "UserPromptSubmit": [
      { "hooks": [{ "type": "command",
                    "command": "python3 $HOME/claude-power-kit/hooks/bloom-hook.py" }] }
    ],
    "PostCompact": [
      { "hooks": [{ "type": "command",
                    "command": "python3 $HOME/claude-power-kit/hooks/postcompact-hook.py" }] }
    ]
  }
}
```

> Hook matchers containing `.` or `*` are **case-sensitive JavaScript regex**. `Edit|Write` is an exact
> literal list and is fine. Learned the hard way — a matcher written in the wrong case silently matches
> nothing and the hook protects nothing, with no error.

All hooks **fail open** (exit 0 on any error), so a broken hook can never block your session.

---

## What each piece does

### Commands
| Command | What it does |
|---|---|
| `/loop-engineer` | The full build methodology above. Pure prose, no tooling. |
| `/skill-capture` | Capture a reusable skill into a staging area (`~/.claude/skills/.pending/`) |
| `/skill-promote` | Gated promotion of a staged skill into the live library, with a changelog |
| `/curate` | Validate the skill library and report problems |

### Hooks
| Hook | Event | What it does |
|---|---|---|
| `edit-guardrail-hook.py` | PostToolUse | Syntax-checks the file Claude just wrote. On a parse error it feeds the exact error back so Claude fixes it before moving on. **The highest-value hook here** — a broken file never enters the working state. |
| `corner-live-hook.py` | Pre/PostToolUse | Nudges verify-before-commit on `git commit`, and fan-out-to-subagents on wide multi-file edits |
| `bloom-hook.py` | UserPromptSubmit | Makes the session take a deliberate decision about how big a piece of work should be, instead of defaulting to the smallest thing. No model call — just a prompt. |
| `postcompact-hook.py` | PostCompact | Re-injects invariants after context compaction, so long sessions don't drift |

### Also included
`promote_skill.py`, `validate_skills.py` — the tooling `/skill-promote` and `/curate` call.

---

## Verifying edit-guardrail works

```bash
cd /tmp && printf 'def f(:\n    pass\n' > bad.py
printf '{"tool_name":"Write","tool_input":{"file_path":"/tmp/bad.py"}}' \
  | python3 ~/claude-power-kit/hooks/edit-guardrail-hook.py
```

You should get JSON back containing a `SyntaxError`. A valid file produces no output.

---

## What's deliberately not here

This kit was carved out of a larger personal system. Left behind on purpose:

- Anything reading a personal activity database (prompt coaching from your own history, session
  briefings, friction reports)
- The concurrent-swarm orchestrator and its merge gate — excellent, but they depend on a store layer
  and would need a real port rather than a file copy
- Anything requiring an MCP server to be running

The rule for what made it in: **works on day one, for anyone, with nothing else installed.**
