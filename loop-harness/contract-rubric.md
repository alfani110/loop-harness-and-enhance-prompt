# Loop-Hardened Execution Plan Contract

> Provenance: negotiated by Haiku contract agent in workflow wf_914baa42-c16 (2026-07-03); original write blocked by plan mode; recovered verbatim from workflow journal. AMENDED 2026-07-06 for v1.2.0: assertions 2, 6, 12, 17, 19, 22 updated to match LOOP-HARNESS.md §2/§7/§12 (scaled contracts, gap-scan, AMEND-CONTRACT outcome, multi-lens panels, in-session traces) after a fresh-context consistency review found the drift. This is the grading contract for LOOP-HARNESS.md — the evaluator grades against THESE assertions, nothing else.

**Purpose:** Checklist of 25 testable assertions that any execution plan must satisfy to be considered "loop-hardened" per the loop-first discipline this kit distills (see LOOP-HARNESS.md). Each assertion is verifiable by reading the plan doc itself (not by running code).

## Role Separation (1–4)
1. **Planner distinct from Generator**: planner phase outputs .md specs/checklists, never code.
2. **Generator distinct from Evaluator**: distinct agent spawn prompts — one generator, and one or more evaluators (high-stakes lanes use the §12 three-lens panel: correctness / adversarial-input / live-repro), never sharing the generator's context.
3. **Evaluator prompt states "the work is broken"**: literal text — "You are told the work is broken. Your job is to prove it."
4. **No self-approval in producing context**: generator never grades own output; evaluation in distinct agent context.

## Contract Negotiation (5–7)
5. **Contract exists before first generation**: explicit step — planner and generator negotiate contract.md before generation.
6. **Contract size scales to the work**: 15+ testable assertions for a full phase; 5–8 sharp ones for a small scoped lane; each independently checkable, not vague; padding to hit a number is itself a failure.
7. **Evaluator references the contract**: evaluator prompt includes "check against contract.md".

## State on Disk (8–11)
8. **progress.md with dated entries** tracking completion.
9. **contract.md is shared state** both generator and evaluator read.
10. **log.md append-only**, entries `## [YYYY-MM-DD] op | title`.
11. **Three files suffice to resume**: explicit claim — crash-resume by reading progress.md + contract.md + log.md alone.

## Loop Restart Discipline (12–14)
12. **Restart rule explicit**: run goes sideways → restart cleanly; a load-bearing CONTRACT-GAP → AMEND-CONTRACT (route to Planner, full re-verify); interrupt a human only if the contract is wrong in a way the Planner can't fix.
13. **Bottleneck review at phase close**: "identify bottleneck: ___" (coding → planning → verification → taste).
14. **Harness review scheduled**: delete dead scaffolding after each model release / major iteration.

## Subjective Scoring (15–17)
15. **0–1 rubric for subjective outputs** (design, originality, craft, functionality axes).
16. **Calibration references**: 3 "good" + 3 "slop" named references.
17. **Evaluator output complete**: per-assertion table (assertion | pass/fail | quoted evidence) + score 0–1 + gap paragraph + `CONTRACT-GAP:` lines from the mandatory gap-scan + one recommendation: SHIP / AMEND-CONTRACT / REWORK / RESTART.

## Trace & Debug (18–20)
18. **Traces captured**: in-session spawns record the task-id + output path in log.md; raw CLI runs pipe output to a persistent transcript file.
19. **Judgment divergence debuggable**: on failure, read the raw transcript (the recorded task-id's output for in-session spawns, the piped file for CLI runs), find exact divergence moment.
20. **Prompt iteration cycle closed**: edit prompt for that moment, re-run, commit result.

## Minimal Harness (21–22)
21. **Harness documented**: scaffolding inventory with reason-for-each.
22. **Anti-bloat rule**: harness grows only when a new model release or a concrete failure proves a gap; otherwise delete.

## Scope & Boundaries (23–25)
23. **Scope written down**: explicit IN/OUT of scope section.
24. **Verify loop re-runs on scope change**: contract change → full re-verify.
25. **No unimplemented branches**: no .only/test.skip/TODO stubs; implemented or explicitly blocked with reason.

## Pre-flight use
Before spawning the first agent, read the plan against each assertion, mark ✓/✗. **22+ pass → proceed; fewer → revise plan first.** All 25 = loop-hardened.
