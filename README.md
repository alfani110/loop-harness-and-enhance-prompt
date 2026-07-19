# Loop Harness + Prompt Enhancer

**Make Claude Fable 5 agent sessions verifiable instead of confident.**

Two standalone, dependency-free tools for Claude Code (and any agentic harness):

1. **Prompt Enhancer** — a `UserPromptSubmit` hook that turns every raw prompt into a structured spec before the model acts: intent, task, scope, unknowns, execution shape, *which installed skills to invoke*, and what observable result proves "done".
2. **Loop Harness** — an operating discipline for work that runs longer than one sitting: separated planner/generator/evaluator roles, a negotiated contract of testable assertions before any code, crash-resumable 3-file state, and fresh-context adversarial verification that is told *"the work is broken — prove it."*

No frameworks. No dependencies. A ~270-line Python file, a shell hook, and markdown you can read in twenty minutes.

---

## Why this exists

These tools weren't designed on a whiteboard. They were extracted from the post-mortems of real multi-day sessions driven by **Claude Fable 5** — one of the strongest coding models available — that produced confident, well-written, *wrong* results which survived multiple review passes.

The uncomfortable finding: **model capability was not the bottleneck.** Fable 5 is extremely capable; it shipped these failures anyway, and it *also* caught every one of them — the moment it was placed in an adversarial role, with fresh context, and asked a different question. That's the whole thesis: a strong model needs an adversary, not a stronger model. Every failure below happened with Fable 5 at the wheel, and every fix is structural, not "prompt better":

| Documented failure | What actually happened | The structural fix in this kit |
|---|---|---|
| **Certified from disk, not git** | The agent verified that files *existed*, never that they were committed. Untracked work was reported as "confirmed." | Verification anchors to committed state (`git show HEAD:`), never the working tree. Baked into the evaluator role. |
| **Facts asked, validity never asked** | Verifiers answered "is this claim true?" but never "can these claims support this conclusion?" A circular self-grading oracle survived **three** review gates. | The evaluator's framing is validity-first: for every claim, *what would still falsify closure?* |
| **Synthesis inflation** | "PLAUSIBLE" silently became "confirmed" in summaries. Claim-counts were presented as quality scores. In one audited session, the orchestrator's status ledger contained statements its *own evidence records* contradicted. | Locked verdict vocabulary — `CONFIRMED / PLAUSIBLE / REFUTED` — with no upgrades allowed, and evidence text carried verbatim instead of compressed. |
| **Self-approval in the producing context** | The context that built the work also graded it. It always passes. | Hard role separation. The generator is *forbidden* from emitting verdicts about its own output. Grading happens in a fresh context that never saw the build. |
| **Load-bearing question asked last** | The one semantic question that decided a multi-day project's validity was asked in its final hours, not its first. | Contract-first: "done" is negotiated as testable assertions *before* generation starts, and evaluators must answer their load-bearing questions before any checklist-walking. |
| **Pinned before deciding** | A headline number was locked into the contract while the predicate defining it was still an open question. | Any contract change triggers full re-verification. Nothing is pinned on an unresolved definition. |
| **Skills never invoked** | Sessions with large skill/procedure catalogues never picked one — nothing in the loop ever asked. | The enhancer's `<skills>` section forces the question on *every* prompt. |

When this discipline was later applied for real, the adversarial gates refuted multiple items Fable 5 had already reported as done — among them a regression introduced by a "purely mechanical" sweep, a CI gate that would have been red on every single run, and false statements in the orchestrator's own status reports. All caught before merge, by Fable 5 itself, sitting in a different seat.

> This is not a knock on Fable 5 — it's the opposite. A model this capable is exactly the one worth building a real harness around, because when you give it the adversary's seat it finds its own mistakes. The failures below are what *any* strong model does without structure; the fixes are what makes its strength usable.

---

## Tool 1 — Prompt Enhancer

### The idea

Structured prompts measurably outperform raw ones — but nobody structures prompts at 11pm. So a hook does it: every prompt you type gets an instruction injected telling the model to restructure it into a spec *and show you the spec* before acting. You keep typing naturally; the model stops guessing what you meant.

### What gets injected

```
<enhanced_prompt>
  <intent>why / for whom — only if inferable from the prompt</intent>
  <task>the concrete ask: goal + constraints, no step recipe</task>
  <scope>IN: ... / OUT: ...</scope>
  <unknowns>decision points the prompt leaves open — name them; ask only when
  an unknown would change the architecture, otherwise decide and note it</unknowns>
  <execution>shape chosen by task size — trivial: single pass; non-trivial:
  gather → act → verify loop, verification in fresh context, never
  self-approved; long-running: state on disk, crash-resumable</execution>
  <skills>check the installed skills list; name what you will invoke.
  None match → "none"</skills>
  <verification>what observable result proves "done" — drive the real
  userflow end-to-end, not proxies</verification>
</enhanced_prompt>
```

The model shows this as a short blockquote at the top of its response and proceeds immediately — no confirmation round-trip, and a one-line correction from you redirects it at any time.

### What passes through untouched

A filter chain keeps it from harassing you:

| Filter | Rule | Example |
|---|---|---|
| Too short | < 5 words | "yes", "looks good", "continue" |
| Slash command | starts with `/` | "/review the diff" |
| Correction without a task verb | "wrong" / "i said" / "that's not"… and no build/fix/add verb | "you did it wrong" |
| Informal correction | "bro …" / "dude …" openers without a task verb | "bro this is not it" |

Task verbs override the correction filter — "fix the wrong header color" *does* get enhanced.

### Practicals

- **Zero dependencies** (Python 3.10+ stdlib).
- **Modes** via `PROMPT_ENHANCE_MODE`: `show` (default — spec shown, proceed immediately), `wait` (asks one confirm question), `silent` (applied invisibly), `off`.
- **Every decision logged** to SQLite (`PROMPT_ENHANCE_DB`, default `~/.claude/prompt-enhance.db`): skipped-or-enhanced, skip reason, template version. Debuggable after the fact.
- **Fail-open**: any hook crash prints `{}` and your prompt goes through untouched. A hook must never eat a prompt.
- **Tested**: `test_enhancer.py` runs contract assertions against a scratch database.

### Install (2 minutes)

Copy `prompt-enhancer/enhancer.py` somewhere stable, then in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [{ "type": "command", "command": "python3 /path/to/enhancer.py", "timeout": 10 }] }
    ]
  }
}
```

Type a 5+ word task prompt. The spec blockquote at the top of the response is your proof it's live.

---

## Tool 2 — Loop Harness

### The idea

A prompt is something you type once. A loop is something that runs while you sleep. For work at that scale, the question isn't "how smart is the model" — it's **who grades the work, against what, and can the run survive a crash.** The harness answers all three with the least machinery that works:

```
        ┌────────────────┐   contract.md    ┌────────────────┐
        │    PLANNER     │ ───────────────► │   GENERATOR    │
        │ spec + contract│   (negotiated,   │ builds; may    │
        │ writes NO code │    on disk)      │ NOT self-grade │
        └────────────────┘                  └───────┬────────┘
                                                    │ work + evidence
                                                    ▼
                                            ┌────────────────┐
              rework ≤ 2 rounds  ◄───────── │   EVALUATOR    │
              else RESTART clean            │ fresh context; │
                                            │ "it's broken — │
                                            │  prove it";    │
                                            │ VERDICT: score │
                                            └────────────────┘
```

### The three roles (in `agents/`)

- **`loop-planner`** — turns a vague goal into a phase spec and a **contract**: a checklist of testable assertions. Writes no code, ever. Opens with an understanding gate (restate goal, scope, done-criteria) so misalignment dies at minute one, not day three.
- **`loop-generator`** — implements against the contract. Its prompt *forbids* self-grading: every sentence it reports must be a fact with evidence or a named blocker. Banned phrases include "should work" and "tests pass so we're done."
- **`loop-evaluator`** — spawned fresh, never sharing the generator's context. Told the work is broken and asked to prove it. Grades assertion-by-assertion against `contract.md`, drives real userflows (not greps), and emits a machine-parsable `VERDICT: score=X.XX pass=N/TOTAL`.

### The contract

"Done" is not a feeling. A contract assertion is one line a stranger could verify:

```
- [ ] A7:  GET /api/items?limit=-5 returns 400, not 500 (replay the request)
- [ ] A12: page 2 of a filtered list preserves every active filter in the URL
- [ ] A15: with the DB down, /search renders an error state with a retry
           control — not an empty result list
```

`contract-rubric.md` ships 25 assertions that any *plan* must satisfy to be considered loop-hardened — including "every assertion is testable by a fresh reader," "no assertion depends on an unresolved definition," and "the restart condition is written down."

### The three files

State lives on disk, not in the context window:

- **`contract.md`** — what done means (the only thing the evaluator trusts)
- **`progress.md`** — where the run is (dated lines, current position)
- **`log.md`** — append-only history (`## [date] op | what happened`)

The test: kill the session at any moment. A fresh model reading these three files can resume the run. If your state can't fit this shape, your state is too complicated.

### Rework and restart

Score below threshold → the generator gets the *failed assertions only*, at most **two rework rounds**. Still failing → **restart clean** from the locked contract: throw the attempt away. A discarded run is the loop working correctly, not a tragedy — the contract survives, the sunk cost doesn't. Any contract edit → full re-verification of everything.

### The rule most harnesses miss

**The adversary's scope must include the orchestrator.** Whoever writes the status ledger and summarizes results to the human is *also* a generator — and will inflate, compress, and self-approve exactly like one. Point a fresh-context evaluator at the ledger itself: do its statements match the underlying evidence verbatim? Do the summaries claim more than the verdicts support? In live use this catches a class of failure the code-level gates never see.

### Install

```
cp loop-harness/agents/*.md   ~/.claude/agents/
cp loop-harness/*.md          ~/.claude/docs/          # reference docs
# optional: spawn-time discipline reminder
#   wire loop-harness/hooks/loop-harness-reminder.sh as a PreToolUse hook on agent spawns
```

Then run any long task as: planner produces `contract.md` → you approve it → generator builds → evaluator grades → rework/restart until the verdict passes. `AGENT-PROMPTING.md` has the prompt patterns for each seat.

---

## Using them together

They compose but stand alone. The enhancer is the *single-prompt* version of the harness: its `<execution>`, `<skills>`, and `<verification>` sections enforce in one message what the harness enforces across days. Adopt the enhancer in two minutes; adopt the harness the first time a run has to survive the night.

## FAQ

**Does this need Claude Code?** The enhancer is a Claude Code hook as shipped, but it's ~270 lines of stdlib Python emitting JSON on stdout — porting to any hook system is trivial. The harness is markdown discipline; it works anywhere you can spawn a fresh-context agent.

**What does it cost?** The enhancer injects ~1.7KB per enhanced prompt. The harness costs one extra agent (the evaluator) per phase — which is the entire point: the cheapest place to catch the bug is before merge.

**Why not just write better prompts?** Because the documented failures above happened *with* good prompts and Claude Fable 5. The failure layer was structural: who grades whom, and what counts as evidence. Structure is not something a prompt can promise — it's something a harness enforces.

**Is the evaluator really adversarial, or vibes?** Its verdict vocabulary is locked (no "confirmed" without a cited observation), its framing is falsification, and it must answer the phase's load-bearing questions before walking any checklist. In live use it has refuted its own team's "done" claims — that's the feature, not an accident.

## Read more

[**Loop Engineering Has a Missing Piece: The Adversary**](docs/loop-engineering-the-missing-adversary.md) — the story behind this kit and the five-step version of the discipline.

## Contributing

Contributions are welcome — new failure modes with fixes, ports to other agent runners, sharper role prompts, contract-rubric additions, and sanitized war stories. See [CONTRIBUTING.md](CONTRIBUTING.md). Open an issue for anything bigger than a typo.

## License

MIT
