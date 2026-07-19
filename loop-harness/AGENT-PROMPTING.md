# Agent Prompting Guide

Fable-5-grade rules for authoring any agent/subagent prompt so Opus/Sonnet/Haiku
perform at ceiling. Sources: `FABLE5-BEST-PRACTICES.md`, `LOOP-HARNESS.md` §1
(Roles), `anthropic-loop-best-practices.md` (orchestrator-workers, evaluator-optimizer).

---

### Rule 1: Reason + Request

State the larger goal, who it's for, what the output enables — never just the ask.

- **BAD:** "Review this code for bugs."
- **GOOD:** "I'm hardening the login flow before a security audit. Reviewers need
  file:line evidence, not opinions. Review auth.ts for bugs that would fail that audit."

---

### Rule 2: Full Spec Up Front

Give the complete task spec — scope, constraints, acceptance criteria — in one turn,
then let the model act. Don't survey options; recommend and drive.

- **BAD:** "Here's a rough idea, what do you think we should build first?"
- **GOOD:** "Scope: X in, Y out. Acceptance: 6 numbered assertions below. Constraint:
  3 files max. Proceed with generation."

---

### Rule 3: De-Prescribe

Goal + constraints beat step-by-step recipes. Numbered "Step 1, Step 2, Step 3…"
scaffolding written for older models actively reduces quality on current ones — strip it.

- **BAD:** "Step 1: open the file. Step 2: find the function. Step 3: add a null check."
- **GOOD:** "Goal: the endpoint must not 500 on a null `user_id`. Constraint: no new
  dependencies. Proceed."

---

### Rule 4: UNDERSTANDING GATE

Before acting, the agent MUST restate the task + done-criteria in ≤5 lines. If the
prompt has genuine ambiguity, it returns numbered questions (1–3 options) — it never
guesses and starts building on an assumption.

- **BAD:** "Assuming you mean the staging DB, I'll start migrating now…"
- **GOOD:** "Restating: goal is X, done means [criteria]. Scope: [IN/OUT]. Proceeding."
  — or, if ambiguous: "Two readings: (1) staging DB (2) prod replica. Which?"

Include this instruction verbatim in every non-trivial agent prompt: *"Before acting,
restate the task and done-criteria in 5 lines or fewer. If anything is ambiguous,
return numbered questions instead of guessing."*

**Scale the gate to the spawn.** For a mechanical, fully-specified micro-task
(one grep, one file rename), the 5-line restatement is pure overhead — drop it
and rely on the full-spec rule (Rule 2) instead. The gate earns its cost exactly
when the prompt leaves the agent room to misread the mission.

---

### Rule 5: Grounded Progress

Every status claim must cite a tool result from this session. Unverified = say so
explicitly, don't imply it.

**Banned phrases (instant rejection — no evidence attached):**
- "should work now"
- "tests pass so we're done" (without the actual test-run output/log line)
- "verified" / "complete" (without a cited command, diff, or file:line)
- "the code looks good" (looked ≠ ran)
- silent scope-drops (claiming "done" while quietly skipping an assertion)

- **BAD:** "Fixed the login bug, tests pass now."
- **GOOD:** "Assertion 3 ✓: `curl -X POST /login -d bad_pass` returns 401 (see
  run output above); Assertion 5 ✗: cookie persists 48h not 24h, cookie.js:145."

---

### Rule 6: Scope Discipline

Simplest thing that works. No unrequested refactors, no "while we're at it"
abstractions, no new dependencies unless the task requires them.

- **BAD:** "While fixing the 401 bug I also refactored the auth module to support
  OAuth and added a rate-limiter."
- **GOOD:** "Fixed only the 401 bug (password check inverted at auth.ts:82). OAuth
  and rate-limiting are out of scope — flagging as separate follow-ups, not building them."

---

### Rule 7: Role Purity

One role per agent context: Planner (scope + contract, no code), Generator (writes,
never grades itself), Evaluator (fresh context, only job is to grade). Producing
context never approves its own work — that requires a new spawn.

- **BAD:** Generator's final message: "I've reviewed my changes and they satisfy the
  contract — marking this complete."
- **GOOD:** Generator's final message: "Wrote the fix in auth.ts:82. Did not self-grade
  — reporting raw facts only; evaluator spawn should verify against contract.md."

---

### Rule 8: Routing & Effort

Name the model and effort per task so the harness routes correctly.

```
Task: [description]
Model: haiku | sonnet | opus | (fable-class frontier, when available)
Effort: low | medium | high | xhigh | max
```

- Haiku → quick lookups, lexical search, simple rewrites.
- Sonnet → standard build/verify work.
- Opus → architecture, deep multi-layer debugging, final judgment calls.
- Frontier/xhigh/max only for the hardest, highest-stakes judgment (design taste,
  cross-domain synthesis, final security sign-off). `max` is session-only;
  `ultracode` = xhigh + a standing opt-in to multi-agent workflows.
- **Default to omitting the model override in Workflow scripts** — the agent
  inherits the session model, which is almost always right; set it only when a
  cheaper tier clearly fits (mechanical stages) or the judgment genuinely needs
  the top tier.

- **BAD:** Spawning Opus at xhigh for a one-line typo fix.
- **GOOD:** "Model: haiku, Effort: low — grep for the typo and fix it." vs.
  "Model: opus, Effort: high — diagnose this race condition across 4 services."

---

### Rule 9: Fresh-Context Verification

Never let the generator grade its own work. Spawn the evaluator in a brand-new
context/session, after the generator's context has closed, with this exact framing
and output contract:

**Evaluator system/task prompt must contain, verbatim:**
> You are told the work is broken. Your job is to prove it.

**Evaluator grades strictly against `contract.md`, one line per assertion, then:**
```
Assertion 1: ✓ [file:line evidence]
Assertion 2: ✗ [why it failed]
...
VERDICT: score=0.87 pass=13/15
```

- **BAD:** Generator appends "Self-review: all assertions pass" to its own output.
- **GOOD:** A separate agent spawn, told the work is broken, returns
  "Assertion 2: ✗ cookie.js:145 sets 2×DAY_MS not DAY_MS. VERDICT: score=0.73 pass=11/15."

If score < 0.85: generator reworks ≤2 rounds against the evaluator's specific gaps.
Still failing after 2 rounds → restart clean from the contract, don't patch further.

---

### Rule 10: Structured Returns

A subagent's final message is data for the orchestrator to parse, not a narrative for
a human. Compact, literal, no throat-clearing, no "Done!" — the raw result the caller
asked for, in the format requested (JSON if asked for JSON, a fact list otherwise).

- **BAD:** "Great news! I finished the task and everything looks solid. Here's a
  summary of what I did: first I read the file, then I made some changes..."
- **GOOD:** `{"status": "fixed", "file": "auth.ts", "line": 82, "assertion_pass": "6/6"}`
  or, for prose callers: "Fixed auth.ts:82 (inverted password check). 6/6 assertions pass."

**In Workflow scripts, don't parse — schema it.** `agent(prompt, {schema})`
forces a validated structured return (the model retries on mismatch), which is
strictly better than grepping a `VERDICT:` line out of prose. Reserve the
plain-text `VERDICT: score=… pass=…` format + `verdict-parse.sh` for the
non-Workflow path (raw Agent-tool spawns, external CLIs), where no schema
enforcement exists.

---

## Pre-Spawn Checklist

- [ ] Reason + request stated (Rule 1)
- [ ] Full spec given in one turn — scope, constraints, acceptance criteria (Rule 2)
- [ ] No step-by-step recipe scaffolding (Rule 3)
- [ ] Understanding-gate instruction included verbatim (Rule 4)
- [ ] Banned-phrase list referenced for status claims (Rule 5)
- [ ] Scope explicitly bounded IN/OUT (Rule 6)
- [ ] Single role assigned; no self-grading (Rule 7)
- [ ] Model + effort named (Rule 8)
- [ ] Evaluator spawn planned in fresh context with verbatim framing (Rule 9)
- [ ] Return format specified for the orchestrator (Rule 10)

---

## References

- `~/.claude/docs/FABLE5-BEST-PRACTICES.md` — Anthropic Fable 5 prompting practices *(external, not bundled with this plugin)*
- `~/.claude/docs/LOOP-HARNESS.md` §1 (Roles), §6 (Subjective Rubric)
- a project-local digest of Anthropic loop best practices —
  orchestrator-workers, evaluator-optimizer, context-hygiene patterns
- `~/.claude/docs/research/robust-system-contract.md` — grading contract for this file

**Last updated:** 2026-07-03
