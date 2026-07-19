# LOOP-HARNESS.md — Universal Agentic Loop Harness

Source discipline: field notes on long-running agent loops, distilled into the operational rules below.
Drop this into any project. Zero project-specific content below — replace only the
bracketed placeholders when you instantiate a phase.

---

## §0 Quickstart

1. `mkdir -p <phase-dir>` — this phase's workspace.
2. Create three files: `progress.md`, `contract.md`, `log.md` (templates in §3).
3. Spawn **Planner** (fresh context): turns the human ask into scope + a draft
   contract of 15+ testable assertions. No code.
4. Planner + Generator negotiate `contract.md` on disk until both agree. This is
   the grading document — nothing else counts.
5. Spawn **Generator** (fresh context): builds against `contract.md` only. Forbidden
   from grading itself.
6. Spawn **Evaluator** (fresh context, different session/agent than Generator):
   scores against `contract.md`, produces score 0–1 + gap paragraph.
7. `<0.85` → Generator reworks failed assertions only, ≤2 rounds.
8. Still failing after 2 rounds → **RESTART** clean (discard, regenerate from
   contract; do not patch archaeology).
9. On close: bottleneck note, scaffolding review, commit, update `log.md`.
10. Next phase: repeat from step 3 with a fresh contract seeded from unresolved
    scope.

---

## §0.5 Instantiation Conventions

**`<phase-dir>` location**: `.planning/phases/<phase-id>/` if a `.planning/`
directory already exists in the repo; otherwise `.loop/<phase-id>/`. Never
invent a third location — a resuming agent should only need to check for
`.planning/` to know where state lives.

**Evaluator verdict format** (non-structured contexts — plain-text agent
output, no JSON schema): the final line of the Evaluator's output MUST be
exactly `VERDICT: score=<0.00-1.00> pass=<n>/<total>` (e.g.
`VERDICT: score=0.91 pass=14/15`) so the orchestrator can `grep` it instead of
re-parsing prose.

**Worked contract assertion example**: `Assertion 7: POST /api/users with a
duplicate email returns HTTP 409 and body {"error":"email_exists"} — verify by
running curl against the dev server and reading the response, not by reading
the handler code.`

---

## §1 Roles

Three roles, three separate agent spawns, three separate context windows. Never
collapse two roles into one context — the failure mode is a model that grades its
own homework and quietly converges on slop.

- **Planner** — turns a vague ask into scope + draft contract (`contract.md`
  seed). Outputs `.md` only. Never writes or edits code.
- **Generator** — writes/edits everything against `contract.md`. Never grades its
  own output, never declares "done," never writes evaluation verdicts.
- **Evaluator** — fresh context, spawned after Generator's context is closed.
  Its system/task prompt MUST contain, verbatim:

  > You are told the work is broken. Your job is to prove it.

  It grades strictly against `contract.md` (nothing else), cites file:line
  evidence per assertion, and outputs a score 0–1 plus a gap paragraph (§6).

No self-approval in the producing context, ever. If the same agent instance wrote
the code, it cannot also be the one that ships the "pass" verdict — spawn a new
one.

---

## §2 Contract-First

Before Generator writes a single line:

1. Planner drafts a checklist of testable assertions (numbered, one behavior per
   line, each independently verifiable by reading a file or running a command —
   not "the UI should feel nice").
2. Generator pushes back — clarify ambiguous assertions, flag ones that can't be
   mechanically checked, propose splits/merges.
3. Iterate on disk (edit `contract.md` directly) until both sides agree. This is
   negotiation, not rubber-stamping — an evaluator that never rejects a draft
   contract isn't doing its job.
4. **Scale the contract to the work.** For a full phase, minimum 15 testable
   assertions — fewer than 10 and the evaluator will rubber-stamp; ~25 is a
   reasonable ceiling before splitting into sub-phases. For a *small scoped
   task* run as a single lane (one feature, one fix), 5–8 sharp assertions beat
   15 padded ones: a contract inflated to hit a number teaches the evaluator
   that assertions are filler. Truly trivial work (a typo, a one-line fix)
   doesn't get a contract at all — don't bring the harness to it.
5. `contract.md` must have an explicit **Scope** section: IN (what this phase
   commits to) and OUT (what it explicitly defers, with a one-line reason).
6. **Scope changes → full re-verify.** If scope or an assertion changes mid-phase,
   the Verify loop (§4) reruns in full against the new contract — no partial
   credit carried over silently.
7. **Turn mechanics**: Generator proposes the contract → Evaluator challenges in
   ONE written round each (no back-and-forth beyond that single round per side)
   → disagreements resolve toward the stricter assertion, not the looser one →
   both sides sign by appending `AGREED [YYYY-MM-DD]` to the bottom of
   `contract.md`. Signing closes negotiation; further changes go through the
   Scope-change re-verify rule in point 6.

The contract, not the original ask, is what gets graded. The original ask is the
boundary; the contract is the ruler.

---

## §3 3-File State

Every phase gets exactly three files. If you can't describe phase state in three
files, the phase is too complicated — split it.

```
<phase-dir>/
  progress.md   — step statuses, updated in place
  contract.md   — the negotiated assertions (§2), shared by all three roles
  log.md        — append-only history
```

**`progress.md`** — one dated status line per step, current status only (not
history). Every entry carries the date it was last updated so a resuming agent
knows how stale it is:
```
- [ ] YYYY-MM-DD Planner: scope + draft contract
- [ ] YYYY-MM-DD Contract negotiated (N assertions agreed)
- [ ] YYYY-MM-DD Generator: build
- [ ] YYYY-MM-DD Evaluator: score = ?/1, ?/N assertions
- [ ] YYYY-MM-DD Rework round 1 (if <0.85)
- [ ] YYYY-MM-DD Rework round 2 (if still <0.85)
- [ ] YYYY-MM-DD Closed / Restarted
```
Example of a completed entry: `- [x] 2026-07-03 lane-1: verified 0.91`

**`contract.md`** — the assertions list from §2, plus Scope IN/OUT. This file is
read by Generator and Evaluator both — it is the single source of truth for what
"done" means.

**`log.md`** — append-only, never edited retroactively, one line format:
```
## [YYYY-MM-DD] op | title
one-line outcome, evidence pointer (file:line, command run, score)
```

**Crash-resume rule**: a fresh agent with zero prior context must be able to read
these three files ONLY and know exactly what to do next. If resuming requires
anything else (chat history, a human's memory, a Slack thread), the state design
has failed.

---

## §4 The Loops

### BUILD loop
```
contract.md (agreed)
  → Generator produces artifact
  → fresh-context Evaluator scores 0–1 + gap paragraph (§6)
  → score >= 0.85 AND >=90% assertions passing → ship, log, close
  → score <  0.85                              → Generator reworks
                                                   failed assertions ONLY
                                                   (max 2 rework rounds)
  → still <0.85 after 2 rounds                 → RESTART clean (§5):
                                                   discard artifact, regenerate
                                                   from contract.md, do not patch
```
Rework rounds are targeted — the Evaluator's per-assertion breakdown tells
Generator exactly which lines failed; Generator does not re-touch passing
assertions.

### VERIFY loop
Reruns the Evaluator in a **fresh context** on any of: scope change, contract
edit, a later phase touching the same files, or a scheduled re-audit. Never
reuses a stale verdict. Never verifies in the same context that built the thing.

### DEEPEN loop
For a partially-passing or ambiguous assertion: spawn a follow-up Evaluator turn
scoped to *that one axis*, requiring concrete `file:line` references for both the
claim and the counter-evidence. Sharpens existing evidence — it does not re-open
already-settled assertions and does not re-explore the whole artifact from
scratch.

### MEMORY loop
For repeated audits of the same artifact/codebase over time: read the prior
state-digest (or `log.md` history), **diff new findings against it**, and report
only what changed. Never re-scan the whole thing cold when a prior digest exists
— that is wasted context and produces re-litigated findings.

### USERFLOW loop
Per project (once, not per phase): enumerate every user-facing flow as
`entry point → steps → data dependencies` in a flow register file
`userflows.md`. Each flow gets a status:

| Status | Meaning |
|---|---|
| `verified-green` | driven end-to-end live and passed |
| `wired-untested` | code path exists, connected, never exercised live |
| `partial` | some steps verified, some not |
| `broken` | exercised and failed |
| `missing` | flow does not exist yet |

Any phase that closes a lane touching a registered flow **must re-verify that
flow live** — curl the endpoint, drive it with a browser tool, or run it
manually — before marking the lane closed. Unit/integration tests passing is not
sufficient evidence for `verified-green`; the flow must actually run in the real
environment. Update `userflows.md` status in the same commit that closes the
lane.

---

## §5 Restart & Bottleneck

**Restart rule**: when a build loop goes sideways — repeated rework rounds still
failing, the codebase turning into archaeology, patches fighting each other —
throw it away and regenerate clean from `contract.md`. This is the loop working
correctly, not a failure. Interrupt with a human only when the *contract itself*
is wrong (ambiguous, untestable, or solving the wrong problem) — never interrupt
merely because the build is broken; that's what the loop is for.

**Bottleneck review at every phase close.** One line, honest, in `log.md`:
```
Bottleneck: coding | planning | verification | taste
```
The bottleneck moves as each layer gets solved: coding-bound → planning-bound →
verification-bound → taste-bound. Naming it tells you what to fix next; skipping
it means you're guessing.

**Harness anti-bloat rule**: the harness (this file, phase templates, spawn
scripts) grows ONLY when a new model release or a concrete failure proves a gap.
Otherwise it shrinks. At each phase close, maintain a **scaffolding inventory** —
a short list of every harness mechanism currently in force and the one-line
reason it still earns its keep:
```
- 3-file state: still needed, resume happens across sessions
- rework cap of 2: still needed, prevents infinite patch loops
- <mechanism X>: NO LONGER NEEDED as of <model/date> — remove
```
A harness that only ever grows is a harness nobody is reading. Delete dead
scaffolding; don't let it accrete.

---

## §6 Subjective Rubric

For anything with a taste dimension (design, prose, UX, architecture aesthetics),
score 0–1 on four weighted axes:

| Axis | Weight | Question |
|---|---|---|
| Design | 0.25 | Does it look/read considered, not templated? |
| Originality | 0.25 | Does it avoid the generic default? |
| Craft | 0.25 | Are the details (spacing, wording, edge cases) finished? |
| Functionality | 0.25 | Does it actually work end-to-end? |

Calibrate the Evaluator with named references before scoring:
- **Good (3):** Stripe's API documentation (precision + economy of words), the
  SQLite codebase (restraint, readability over cleverness), the Dieter Rams
  Braun SK4 radio (considered, functional, no ornament).
- **Slop (3):** an auto-generated SEO farm page (keyword-stuffed, no distinct
  voice), a default Bootstrap admin template left unstyled (generic scaffolding
  presented as finished), a lorem-ipsum stub app (placeholder content padded to
  look complete).

These are universal, domain-neutral picks any session can look up without
project access. Swap in your own concrete named exemplars per project/domain
when a better fit exists — the point is a fixed reference point, not that
these exact ones are mandatory.

Output is mandatory: **a number 0–1 and a gap paragraph** explaining specifically
what separates the artifact from a 1.0 — not a restatement of the score, an
actual diagnosis an author could act on.

---

## §7 Traces

Two spawn mechanisms, two tracing rules — don't apply the wrong one.

**In-session (Task/Agent-tool spawns)**: the harness already persists the full
transcript (task output files / `<transcript-dir>`) — no shell redirect
needed. The rule here is simpler: record the task-id and its output path in
`log.md` the moment the spawn completes.

**Raw CLI runs** (no Task/Agent tool — a standalone script or external agent
binary): pipe full output to a file explicitly, since nothing else persists
it:
```
<agent-cmd> > <phase-dir>/traces/<role>-<round>.log 2>&1
```

Either way: on any failure or unexpected verdict, read the raw transcript (not
a summary) — for in-session spawns, that means the recorded task-id's output,
not a re-summarized memory of it — find the exact line where judgment
diverged from what you wanted, edit the *prompt* at that exact point, rerun,
and commit the fixed prompt alongside the fix. This is the same discipline as
reading a stack trace — skipping it means you are tuning by vibe, not by
evidence.

---

## §8 Model Routing & Budget

| Task | Model | Effort |
|---|---|---|
| Recon / cheap classification / mechanical checks | haiku | low |
| Build (Generator) | sonnet | default/high |
| Verify (Evaluator, fresh context) | sonnet | default/high |
| Planner / restart decisions / final arbiter | frontier model (opus, or fable-class when available), ONLY when user demands or stakes are high | high/xhigh |

Effort levels run `low | medium | high | xhigh | max` (`max` is session-only;
`ultracode` = xhigh + standing multi-agent opt-in). Reserve xhigh/max for the
hardest judgment steps — Planner contracts, multi-lens verify on high-stakes
lanes (§12), restart calls — not for mechanical build rounds.

**Budget gates** (set before starting, hard stop on breach):
- max rework rounds: 2 (then RESTART, §5)
- max iterations per phase: agree up front, log every iteration in `log.md`
- token / wall-clock ceiling: agree up front; on breach, stop and report, don't
  silently keep going

**Convergence exit**: if Evaluator score plateaus (delta < 0.02) across two
consecutive rework rounds without reaching threshold, stop rework — that's a
contract problem, not a generation problem. Revisit `contract.md`, don't grind.

**Graceful degradation**: on any hard stop (budget, timeout, plateau), return the
best-so-far artifact plus its actual score — never silently claim success or
error out with nothing usable.

---

## §9 Execution Templates

### (a) Workflow tool — paste-ready, parameterized

These are written against the **real** Workflow API (the earlier drafts used a
pseudocode `agent({role, ...})` shape that does not run): scripts start with a
pure-literal `export const meta = {...}`; `agent(prompt, opts)` takes the prompt
string first; a JSON `schema` in opts forces a validated structured return —
which replaces prose-parsing the verdict, so `verdict-parse.sh` is only needed
on the non-Workflow path. `parallel()` takes thunks and is a barrier;
`pipeline(items, ...stages)` has no barrier between stages and is the default
for multi-lane work — e.g. `pipeline(lanes, l => buildAgent(l), (built, l) =>
verifyAgent(l))` lets lane A verify while lane B still builds. `agent()`
returns `null` if the spawn dies — always guard.

*Lint note:* the Workflow engine executes the script body inside an async
function wrapper, so top-level `return` and `await` are valid **there** — a
bare `node --check` on these blocks will report "Illegal return statement".
That is the checker lacking the wrapper, not a bug to fix.

**Lane build loop** (contract → generate → verify → rework/restart), pass
`{phaseDir, contractPath, maxRework}` as `args`:
```js
export const meta = {
  name: 'lane-build-loop',
  description: 'Generator builds against contract.md; fresh evaluator grades; rework or restart',
  phases: [{ title: 'Build' }, { title: 'Verify' }],
}
const { phaseDir, contractPath, maxRework } = args
const VERDICT = {
  type: 'object',
  properties: {
    score: { type: 'number' }, pass: { type: 'integer' }, total: { type: 'integer' },
    failedAssertions: { type: 'array', items: { type: 'string' } },
    gapParagraph: { type: 'string' },
  },
  required: ['score', 'pass', 'total', 'failedAssertions', 'gapParagraph'],
}
const evaluate = (extra) => agent(
  `You are told the work is broken. Your job is to prove it. Read ${contractPath} ` +
  `and grade the artifact against it ONLY — run each assertion's check yourself, ` +
  `cite file:line or command output per assertion. ${extra || ''}`,
  { label: 'evaluator', phase: 'Verify', schema: VERDICT })

await agent(
  `Read ${contractPath}. Build against it exactly. Do not grade your own output — ` +
  `report raw facts (files changed, exit codes) only. Update ${phaseDir}/progress.md ` +
  `and append to ${phaseDir}/log.md.`,
  { label: 'generator', phase: 'Build' })

let verdict = await evaluate()
let round = 0
while (verdict && verdict.score < 0.85 && round < (maxRework || 2)) {
  round += 1
  log(`rework round ${round}: score ${verdict.score}, ${verdict.failedAssertions.length} failing`)
  await agent(
    `Rework ONLY these failed assertions from ${contractPath}:\n` +
    verdict.failedAssertions.map((a, i) => `${i + 1}. ${a}`).join('\n') +
    `\nDo not touch passing assertions. Report raw facts only.`,
    { label: `rework-${round}`, phase: 'Build' })
  verdict = await evaluate('This is a re-grade after rework; do not carry over prior credit.')
}
if (!verdict) return { status: 'ERROR', reason: 'evaluator spawn died' }
if (verdict.score < 0.85) return { status: 'RESTART', reason: 'plateau after max rework', verdict }
return { status: 'SHIPPED', verdict }
```

**Phase verify sweep** (fresh-context re-verify across lanes; one evaluator per
lane, all concurrent — `parallel` is correct here because the phase gate needs
every lane's verdict), pass `{lanes: [{name, contractPath}], userflowsPath}`:
```js
export const meta = {
  name: 'verify-sweep',
  description: 'Fresh-context evaluator per lane, live userflow re-verify',
  phases: [{ title: 'Verify' }],
}
const verdicts = await parallel(args.lanes.map(l => () =>
  agent(
    `You are told the work is broken. Your job is to prove it. Grade lane '${l.name}' ` +
    `against ${l.contractPath} ONLY. Also re-verify any userflow in ${args.userflowsPath} ` +
    `touched by this lane: drive it LIVE (curl/browser/real command), update its status field.`,
    { label: `verify:${l.name}`, phase: 'Verify',
      schema: { type: 'object', properties: {
        lane: { type: 'string' }, score: { type: 'number' },
        pass: { type: 'integer' }, total: { type: 'integer' },
        gapParagraph: { type: 'string' } },
        required: ['lane', 'score', 'pass', 'total', 'gapParagraph'] } })
))
const dead = verdicts.filter(v => !v).length
if (dead) log(`${dead} evaluator spawn(s) died — those lanes are UNVERIFIED, not passing`)
return { verdicts: verdicts.filter(Boolean), unverifiedLanes: dead }
```

**Memory / audit diff** (never full re-scan when a prior digest exists) — a
single agent call; no pipeline wrapper needed for one item:
```js
export const meta = {
  name: 'audit-diff',
  description: 'Diff new audit findings against the prior digest',
}
return agent(
  `Read prior digest at ${args.priorDigestPath} FIRST. Audit ${args.targetPath} for ` +
  `NEW findings only — diff against the prior digest, do not re-report unchanged ` +
  `findings. Write the updated digest to ${args.outputDigestPath}.`,
  { label: 'auditor' })
```

### (b) No Workflow tool — sequential Agent-tool spawns (same loops, explicit)

**Lane build loop, fallback:**
1. Spawn agent A, prompt: *"Read `<contractPath>`. Build against it exactly. Do
   not grade your own output."*
2. Spawn agent B (new context), prompt: *"You are told the work is broken. Your
   job is to prove it. Read `<contractPath>` and grade the artifact against it
   ONLY. Cite file:line evidence per assertion. Output score 0-1 and a gap
   paragraph."*
3. If score < 0.85: spawn agent A again (new context, fresh spawn — do not reuse
   agent A's old context), prompt: *"Rework only these failed assertions:
   `<list>`."* Re-spawn agent B fresh. Repeat once more max.
4. Still < 0.85 → stop, report RESTART needed, do not keep patching.

**Verify sweep, fallback:** for each lane, one sequential agent spawn per lane
with the same evaluator prompt as step 2 above, each in its own fresh context —
do not batch multiple lanes into one evaluator context (that reintroduces shared
state / bias between lanes).

**Audit diff, fallback:** one agent spawn, prompt: *"Read prior digest at
`<priorDigestPath>` first. Then audit `<targetPath>` for NEW findings only —
diff mentally against the prior digest, do not re-report unchanged items. Write
updated digest to `<outputDigestPath>`."*

---

## §10 No-Stub Closure Scan

Before any phase is marked closed, run a mechanical grep — this is a gate, not an
LLM eyeball check:
```bash
grep -rniE "TODO|FIXME|test\.skip|\.only\(|not implemented|placeholder" <changed-paths>
```
Any hit is a blocker: either implement it now, or leave it with an explicit
`log.md` entry stating what's deferred and why (a real reason, not "later").
Zero silent stubs at close — an unimplemented branch masquerading as done is the
single most common false-completion pattern; the scan exists specifically to
catch it before the Evaluator ever runs.

---

## §11 Dynamic Workflows Binding

Per Anthropic's Dynamic Workflows launch (claude.com/blog/introducing-dynamic-workflows-in-claude-code,
May 28 2026): Claude can now *write* orchestration scripts that run tens-to-hundreds
of parallel subagents in one session and check the work before it reaches the user.
When the `Workflow` tool exists, lane orchestration in this harness SHOULD use it
over ad-hoc Agent-tool spawns.

**Map onto existing loops:**
- Finder/fix fan-outs (bughunts, migrations, multi-lane builds) → `pipeline()`.
- Verification panels (§9's Evaluator role) → `parallel()` adversarial refuters —
  each gets its own fresh context, same no-self-grading rule as §1/§9.
- `"ultracode"` (keyword or setting) = standing opt-in: effort `xhigh` + Claude
  auto-decides when to invoke a workflow. Treat it as a mode flag, not a one-off.

**Non-negotiable:** independent verification on *every* finding BEFORE it reaches
the user — this is the blog's core promise and is identical to the Evaluator
role this harness already mandates (§1, §9b step 2). A workflow that skips the
verify pass is not a Dynamic Workflow, it's just parallel spawning.

**Budget:** token-heavy by design (tens-to-hundreds of subagents). Scope the
first run narrow, measure, then widen — do not default to the widest fan-out.

---

## §12 Fableclaw-Native Extensions

When the driving model is Fable-class (or any model running fableclaw's
`FABLECLAW_CODE.md` layer), the harness can lean on habits weaker models need
spelled out — and should exploit capabilities the base harness underuses. Each
mechanism below earns its keep per the §5 anti-bloat rule; delete any a future
model does for free.

**Evaluator gap-scan (fixes the harness's one-sided trust in the contract).**
The base Evaluator grades every assertion in `contract.md` — but a contract can
*pass completely and still be wrong* if it omitted a load-bearing assertion.
Every Evaluator run ends with a gap-scan: independently ask "what should this
contract assert that it doesn't?" — bypass paths (a second code path reaching
the same state without the guard), untested behavioral assumptions, count
claims that are off, excluded sites never named. Report these as
`CONTRACT-GAP:` lines *after* the verdict. Gaps don't change the score (the
contract is still the ruler) but any load-bearing gap blocks SHIP until the
Planner amends the contract — which is a scope change and triggers the §2
full re-verify.

**Multi-lens verify panel (for high-stakes lanes only).** One fresh-context
Evaluator can still be fooled by a plausible artifact. For lanes marked
high-stakes in the contract (irreversible migrations, security-touching,
user-facing releases), replace the single Evaluator with 3 concurrent
fresh-context evaluators, each with a **distinct lens** — correctness (does the
logic hold), adversarial-input (does it survive hostile/edge input), and
live-repro (do the userflows actually run) — not three identical refuters;
diversity catches failure modes redundancy can't. Ship requires: every lens
scores ≥0.85 AND no lens reports a load-bearing CONTRACT-GAP. In a Workflow
script this is one `parallel()` over three `agent()` calls with the same
schema, different lens paragraphs. Cost is ~3× the verify step — that's why
it's opt-in per lane, not the default.

**Loop-until-dry for discovery lanes.** Bughunts, audits, and edge-case sweeps
have unknown size — a fixed "find N issues" target misses the tail, and a
single pass always undercounts. Run finder rounds until **2 consecutive rounds
surface nothing new**, deduplicating each round against everything *seen* (not
just everything confirmed — otherwise judge-rejected findings reappear every
round and the loop never converges).

**Budget as a primitive, not a promise.** The Workflow tool exposes
`budget.total` / `budget.spent()` / `budget.remaining()` — a hard ceiling, not
advisory. Encode §8's token gate with it: gate discovery loops on
`budget.total && budget.remaining() > <floor>`, and size fan-outs from the
remaining pool instead of a hardcoded lane count. No `budget.total` set →
`remaining()` is Infinity — always pair a budget loop with a round cap.

**No silent caps.** Any place the harness bounds coverage — top-N lanes,
sampling, skipped flows, a debounced check — must say so in `log.md` and in the
verdict output. Silent truncation reads as "covered everything" when it didn't;
it is the same lie as a false PASS, one level up.

**Thinking scaled to irreversibility.** Spend reasoning where reversal is
expensive: more deliberation before restarts, schema/contract edits, and
deletes than before reads and greps. Concretely: route the Planner and any
restart decision at high/xhigh effort; recon and mechanical checks at low
(§8's table already points this way — this is the *why*).

**Fableclaw bridge.** If `~/.claude/FABLECLAW_CODE.md` exists (fableclaw
installed), every role prompt inherits its discipline automatically via the
fableclaw-trigger hook — the harness governs how work is *structured and
judged*; that file governs how each role *thinks and writes*. Don't duplicate
its rules into role prompts; reference it. The two compose: FABLECLAW_CODE.md
never overrides a harness gate, and no harness role ever self-approves
regardless of what disposition layer is loaded.

---

*End of harness. Delete anything above that a future model does for free (§5).*
