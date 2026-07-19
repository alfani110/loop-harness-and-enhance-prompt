#!/bin/bash
# Injects loop-harness discipline into subagent contexts.
# Fired on SubagentStart (context lands in the SUBAGENT itself — the right
# target) with a PreToolUse:Agent fallback for older Claude Code versions
# (that one lands in the orchestrator as a spawn-time reminder). The event
# name is echoed back from the payload so one script serves both bindings.
# Doc: ~/.claude/docs/LOOP-HARNESS.md · Contract: ~/.claude/docs/loop-harness-contract.md
# Agent prompting: ~/.claude/docs/AGENT-PROMPTING.md (UNDERSTANDING GATE + no-false-completion rules)
EVENT="$(cat | grep -o '"hook_event_name"[[:space:]]*:[[:space:]]*"[^"]*"' | head -n1 | sed 's/.*"\([^"]*\)"/\1/')"
[ -z "$EVENT" ] && EVENT="PreToolUse"

CTX="LOOP-HARNESS: non-trivial spawns. UNDERSTANDING GATE: restate task+done-criteria ≤5 lines before acting; ambiguity→ask, never guess. Roles: Planner(spec/contract,no code)/Generator(builds, never self-grades: every sentence = fact+evidence or blocker, no verdicts)/Evaluator(fresh, grades vs contract.md + gap-scan for assertions the contract omits). Contract-first;3-file state(progress/contract/log.md);re-verify on scope change;rework<=2→restart. NO FALSE COMPLETIONS: cite tool-result evidence. NO SILENT CAPS: log any bounded coverage."

# Fableclaw bridge: if the disposition layer is installed, point at it rather
# than duplicating its rules here.
if [ -f "$HOME/.claude/FABLECLAW_CODE.md" ]; then
  CTX="$CTX FABLECLAW: ~/.claude/FABLECLAW_CODE.md discipline applies to how you think and write; it never overrides a harness gate."
fi

printf '{"hookSpecificOutput":{"hookEventName":"%s","additionalContext":"%s"},"suppressOutput":true}\n' "$EVENT" "$CTX"
