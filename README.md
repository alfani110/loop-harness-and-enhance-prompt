# claude-loop-kit

Two small, battle-tested tools for Claude Code (and any agentic harness): a **prompt enhancer** hook that turns raw prompts into structured specs, and a **loop harness** that makes long-running agent work verifiable instead of vibes.

Both exist because of failures observed in real multi-day sessions with frontier models — including Claude's strongest tiers. Bigger models did not fix these; harness discipline did.

## What this fixes

Documented failure modes from real sessions (each one shipped a confident wrong result before these tools):

| Failure | What happened | What fixes it here |
|---|---|---|
| **Certified from disk, not git** | Agent verified files *exist*, never that they were committed — a whole feature surface was untracked and called "confirmed" | Harness verification anchors to committed state (`git show`), not the working tree |
| **Facts asked, validity never asked** | Verifiers answered "is this claim true?" but never "do these claims support the conclusion?" — circular self-grading survived three review gates | Evaluator role is framed adversarially: *"the work is broken — prove it"*, validity-first |
| **Synthesis inflation** | "PLAUSIBLE" became "confirmed" in summaries; claim-counts became quality scores | Locked verdict vocabulary (CONFIRMED / PLAUSIBLE / REFUTED), no upgrades; evidence text copied verbatim, never compressed |
| **Self-approval in the producing context** | The same context that built the work also graded it | Hard role separation: planner / generator (forbidden from self-grading) / fresh-context evaluator |
| **Load-bearing question asked last** | The one semantic question that decided everything got asked on day 11, hour 9 | Contract-first: testable assertions negotiated *before* generation starts |
| **Pinned before deciding** | A number was locked into the contract while its defining predicate was still open | Contract changes force full re-verification |
| **Skills/procedures never invoked** | Sessions with large skill catalogues never picked one — nothing told them to | The enhancer's `<skills>` section forces the question on every prompt |

## The two tools

### 1. `prompt-enhancer/` — UserPromptSubmit hook

A ~250-line standalone Python hook. Raw prompts ("fix the search it drops filters") get a structured-spec instruction injected: intent, task, scope, unknowns, execution shape, **skills to invoke**, and what observable result proves "done". Short/conversational/correction prompts pass through untouched. Every decision logged to SQLite.

- No dependencies beyond Python 3.10+ stdlib.
- Filter chain (word count, command prefix, correction patterns vs task verbs) so it enhances tasks, not chatter.
- `PROMPT_ENHANCE_MODE=show|wait|silent|off`.
- Tested (`test_enhancer.py`, scratch-DB isolated).

**Install:** copy `enhancer.py` somewhere stable, then in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [{ "type": "command", "command": "python3 /path/to/enhancer.py", "timeout": 10 }] }
    ]
  }
}
```

### 2. `loop-harness/` — discipline for long-running agent work

The operational core (`LOOP-HARNESS.md`) plus three agent role definitions and a spawn-time reminder hook:

- **Roles:** `loop-planner` (spec + contract, writes no code) → `loop-generator` (builds, forbidden from grading itself) → `loop-evaluator` (fresh context, told the work is broken and asked to prove it; emits `VERDICT: score=`).
- **Contract-first:** "done" is a negotiated checklist of testable assertions on disk, agreed before generation.
- **3-file state:** `contract.md` + `progress.md` + append-only `log.md` — the run must be resumable by reading three files after a crash.
- **Rework ≤ 2 rounds, then restart clean.** A thrown-away run is the loop working, not failing.
- `AGENT-PROMPTING.md` — how to write prompts for each role. `contract-rubric.md` — 25 assertions any plan must pass to be loop-hardened.

**Install:** copy `agents/*.md` to `~/.claude/agents/`, docs anywhere you like (`~/.claude/docs/` suggested), optionally wire `hooks/loop-harness-reminder.sh` as a PreToolUse hook on agent spawns.

## Do I need both?

They compose but stand alone. The enhancer is a 2-minute install that upgrades every prompt. The harness is a discipline you adopt for work that runs longer than one sitting. The connection: the enhancer's `<execution>`/`<verification>`/`<skills>` sections are the single-prompt version of what the harness enforces across days.

## License

MIT
