# Contributing

This kit exists because real agent loops fail in specific, repeatable ways. If you've hit a failure mode it doesn't cover — or a fix that's cleaner than what's here — send it.

## What's especially welcome

- **New failure modes** with a fix. The README table is the heart of the project; a documented failure + its structural fix is the most valuable PR you can open.
- **Ports.** The harness is markdown discipline and the enhancer is stdlib Python emitting JSON. Ports to other agent runners (not just Claude Code) are wanted.
- **Sharper role prompts.** Better `loop-planner` / `loop-generator` / `loop-evaluator` definitions — especially anything that tightens the "never self-grade" or "falsify, don't confirm" framing.
- **Contract rubric assertions.** Additions to `contract-rubric.md` that catch a real class of underspecified plan.
- **War stories.** A real trace where a self-grading loop shipped a wrong result — sanitized, no private data. These make the case better than any doc.

## Ground rules

- **No dependencies** in the enhancer. It's stdlib Python by design; keep it that way.
- **Sanitize.** No API keys, employer names, private project details, or personal data in examples or war stories. PRs with leaked info will be asked to scrub before review.
- **Show the evidence.** If you claim a change fixes something, say how you verified it — ideally the observable check, not "seems to work." (Yes, this is the project's own discipline applied to the project.)
- **Keep it readable in twenty minutes.** New machinery has to earn its place against the deletion instinct.

## How to submit

1. Open an issue first for anything bigger than a typo — quick alignment saves a rewrite.
2. Fork, branch, PR against `main`.
3. If you touched `enhancer.py`, run `python3 test_enhancer.py` (uses a scratch DB) and mention the result.

MIT in, MIT out. By contributing you agree your work ships under the repo's MIT license.
