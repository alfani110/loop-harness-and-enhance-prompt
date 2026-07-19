#!/usr/bin/env python3
"""Self-test for enhancer.py — asserts the UserPromptSubmit JSON contract.

Guards the bug classes that made the hook dead for 5 months:
  1. Input read from "user_prompt" instead of "prompt" (every prompt empty).
  2. Output on "systemMessage" (UI-only) instead of hookSpecificOutput.additionalContext.
  3. Crashes on hostile-but-realistic input (hook must fail open: {} + exit 0).
Run: python3 test_enhancer.py
"""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "enhancer.py")
# Isolated scratch DB — test runs never pollute the production log
DB = os.path.join(tempfile.mkdtemp(prefix="enhancer-test-"), "test.db")
TASK = "please refactor the auth middleware to use the new token store"


def run_raw(stdin_text, mode="show"):
    env = {**os.environ, "PROMPT_ENHANCE_MODE": mode, "PROMPT_ENHANCE_DB": DB}
    p = subprocess.run([sys.executable, HOOK], input=stdin_text,
                       capture_output=True, text=True, timeout=10, env=env)
    assert p.returncode == 0, (
        f"nonzero exit {p.returncode}: stdin={stdin_text[:80]!r} stderr={p.stderr}")
    return json.loads(p.stdout)


def run(payload, mode="show"):
    return run_raw(json.dumps(payload), mode)


def ctx_of(out):
    return (out.get("hookSpecificOutput") or {}).get("additionalContext") or ""


def last_row(where):
    return sqlite3.connect(DB).execute(
        f"SELECT enhanced_prompt FROM prompt_enhancements WHERE {where} "
        "ORDER BY id DESC LIMIT 1").fetchone()


# 1. Real task via official "prompt" field -> enhanced through the working channel
out = run({"prompt": TASK, "cwd": "/tmp"})
assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit", out
assert "<enhanced_prompt>" in ctx_of(out), "enhancement instruction missing"
assert "<execution>" in ctx_of(out), "execution-shape routing section missing"
assert "<unknowns>" in ctx_of(out), "unknowns (map-vs-territory) section missing"
assert "context,\nnot constraints" in ctx_of(out), "context-not-constraints phrasing rule missing"
assert len(ctx_of(out)) <= 9800, f"over cap: {len(ctx_of(out))}"
assert "systemMessage" not in out, "systemMessage is UI-only; must not be the delivery channel"

# 2. Legacy "user_prompt" field still accepted (fallback)
assert ctx_of(run({"user_prompt": TASK, "cwd": "/tmp"})), "user_prompt fallback broken"

# 3. Skips pass through untouched; skipped rows keep enhanced_prompt NULL
assert run({"prompt": "yes", "cwd": "/tmp"}) == {}, "short prompt must skip"
assert run({"prompt": "/clawd fix the bug in auth now", "cwd": "/tmp"}) == {}, "slash command must skip"
assert run({"prompt": "bro you are doing it all wrong again", "cwd": "/tmp"}) == {}, "informal correction must skip"
row = last_row("was_skipped=1")
assert row is not None and row[0] is None, "skipped row must keep enhanced_prompt NULL"

# 4. Task verb overrides correction pattern (5+ words)
assert ctx_of(run({"prompt": "fix the wrong header color please", "cwd": "/tmp"})), "task-verb override broken"

# 5. Auditability: enhanced rows persist the template version tag (not the 1.5KB text)
row = last_row("was_skipped=0")
assert row and row[0] and len(row[0]) < 40, "enhanced_prompt must hold the version tag"

# 6. Hostile-but-realistic inputs fail open: valid JSON out, exit 0, never a crash
assert run_raw("") == {}                    # empty stdin
assert run_raw("not json {") == {}          # malformed JSON
assert run_raw("[1, 2, 3]") == {}           # valid JSON, non-dict top level
assert run_raw("\"just a string\"") == {}   # valid JSON, non-dict top level
assert run({"prompt": None, "cwd": None}) == {}  # null fields -> empty prompt -> skip
assert ctx_of(run({"prompt": TASK, "cwd": None})), "null cwd must fall back, not crash"

# 7. Modes: wait/silent/off produce mode-appropriate output
assert "Wait for confirmation" in ctx_of(run({"prompt": TASK, "cwd": "/tmp"}, mode="wait"))
silent = ctx_of(run({"prompt": TASK, "cwd": "/tmp"}, mode="silent"))
assert "show the spec as a short blockquote" not in silent, "silent must not show"
assert "do not display it" in silent, "silent replacement text missing"
assert run({"prompt": TASK, "cwd": "/tmp"}, mode="off") == {}, "off must pass through"

print("ok: all contract assertions hold")
