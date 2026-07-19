#!/usr/bin/env python3
"""Prompt Enhancer Hook — injects structured context into Claude's processing.

Design doc: ~/.claude/docs/prompt-enhancer-design.md
Changelog:  ~/.claude/docs/prompt-enhancer-changelog.md
"""

import json
import os
import re
import sqlite3
import subprocess
import sys

# --- Configuration ---

MIN_WORDS = 5
MODE = os.environ.get("PROMPT_ENHANCE_MODE", "show")
# Logged instead of the full injected text: the template is a constant, storing
# 1.5KB of it per row is pure bloat. Bump when the template text changes.
TEMPLATE_VERSION = "2026-07-19.1"
# Env override so tests log to a scratch DB instead of the production log
DB_PATH = os.path.expanduser(os.environ.get("PROMPT_ENHANCE_DB", "~/.claude/prompt-enhance.db"))

TASK_VERBS = {
    "fix", "build", "add", "create", "implement", "deploy", "test", "update",
    "refactor", "configure", "setup", "install", "remove", "delete", "migrate",
    "optimize", "debug", "design", "integrate", "connect", "write", "make",
    "change", "modify", "set", "enable", "disable", "move", "rename", "convert",
}

# Pre-compiled word boundary pattern to avoid substring false positives
# e.g. "fix" should NOT match inside "suffix" or "prefix"
_TASK_VERB_RE = re.compile(r"\b(" + "|".join(TASK_VERBS) + r")\b")

CORRECTION_PATTERNS = [
    r"\bwrong\b", r"\bi said\b", r"\bi told you\b", r"\bnot what i\b",
    r"\bthat'?s not\b", r"\byou are doing it\b", r"\byou'?re not\b",
    r"\byou did\b", r"\byou missed\b", r"\bi already\b", r"\bi meant\b",
]

INFORMAL_OPENERS = ["bro ", "bro,", "dude ", "dude,", "man ", "man,"]

STACK_FILES = {
    "package.json": "Node.js",
    "pyproject.toml": "Python",
    "go.mod": "Go",
    "Cargo.toml": "Rust",
    "Package.swift": "Swift",
}

ENHANCE_MSG_SHOW = """PROMPT ENHANCEMENT ACTIVE.

Restructure the user's raw prompt into a structured spec before acting:

<enhanced_prompt>
  <intent>why / for whom — only if inferable from the prompt</intent>
  <task>the concrete ask: goal + constraints, no step recipe</task>
  <scope>IN: ... / OUT: ...</scope>
  <unknowns>decision points the prompt leaves open — name them. While working, log any
  deviation where the territory (real code/constraints) contradicts this spec; ask the
  user only when an unknown would change the architecture, otherwise decide and note
  it.</unknowns>
  <execution>shape, chosen by task size — trivial: single pass; non-trivial: run as a
  loop (gather -> act -> verify -> repeat), verification in fresh context, never
  self-approved; parallelizable discovery: fan-out workflow; long-running: state on
  disk (contract/progress/log), crash-resumable. Re-decide the shape from what each
  result shows, not the pre-plan.</execution>
  <skills>check the installed skills/slash-commands list for ones covering this task;
  name what you will invoke (a matching skill is invoked before acting and replaces
  your default approach). None match → "none".</skills>
  <verification>what observable result proves "done" — drive the real userflow
  end-to-end, not proxies (tests/grep alone insufficient)</verification>
</enhanced_prompt>

Omit sections the prompt does not warrant; keep it brief. Phrase the spec as context,
not constraints — state goals and boundaries, no "do not" lists.

At the TOP of your response, show the spec as a short blockquote, then proceed immediately. Confirmation is not needed; a one-line correction from the user at any time redirects you.

Project context: {project} | Stack: {stack} | Branch: {branch} | Rules: {has_rules}"""

ENHANCE_MSG_WAIT = """PROMPT ENHANCEMENT ACTIVE.

Restructure the user's raw prompt into a structured spec before acting:

<enhanced_prompt>
  <intent>why / for whom — only if inferable from the prompt</intent>
  <task>the concrete ask: goal + constraints, no step recipe</task>
  <scope>IN: ... / OUT: ...</scope>
  <unknowns>decision points the prompt leaves open — name them. While working, log any
  deviation where the territory (real code/constraints) contradicts this spec; ask the
  user only when an unknown would change the architecture, otherwise decide and note
  it.</unknowns>
  <execution>shape, chosen by task size — trivial: single pass; non-trivial: run as a
  loop (gather -> act -> verify -> repeat), verification in fresh context, never
  self-approved; parallelizable discovery: fan-out workflow; long-running: state on
  disk (contract/progress/log), crash-resumable. Re-decide the shape from what each
  result shows, not the pre-plan.</execution>
  <skills>check the installed skills/slash-commands list for ones covering this task;
  name what you will invoke (a matching skill is invoked before acting and replaces
  your default approach). None match → "none".</skills>
  <verification>what observable result proves "done" — drive the real userflow
  end-to-end, not proxies (tests/grep alone insufficient)</verification>
</enhanced_prompt>

Omit sections the prompt does not warrant; keep it brief. Phrase the spec as context,
not constraints — state goals and boundaries, no "do not" lists.

Show the spec to the user and ask one focused question: "Does this capture what you want?" Wait for confirmation before proceeding.

Project context: {project} | Stack: {stack} | Branch: {branch} | Rules: {has_rules}"""


# --- Filter Chain ---

def should_enhance(prompt: str) -> tuple[bool, str]:
    """Determine if prompt should be enhanced. Returns (should_enhance, skip_reason)."""
    words = prompt.split()

    if len(words) < MIN_WORDS:
        return False, f"too_short ({len(words)} words)"

    if prompt.lstrip().startswith("/"):
        return False, "command_prefix"

    lower = prompt.lower()

    # Check informal correction openers
    for opener in INFORMAL_OPENERS:
        if lower.startswith(opener):
            # Only skip if no task verb present
            if not _TASK_VERB_RE.search(lower):
                return False, f"informal_correction ({opener.strip()})"

    # Check correction patterns
    has_correction = any(re.search(p, lower) for p in CORRECTION_PATTERNS)
    has_task_verb = bool(_TASK_VERB_RE.search(lower))

    if has_correction and not has_task_verb:
        return False, "correction_pattern"

    return True, ""


# --- Context Detection ---

def detect_context(cwd: str) -> dict:
    """Detect project context from filesystem."""
    project = os.path.basename(cwd) if cwd else "unknown"

    # Detect stack
    stack = "unknown"
    for filename, stack_name in STACK_FILES.items():
        if os.path.exists(os.path.join(cwd, filename)):
            stack = stack_name
            break

    # Detect git branch
    branch = "none"
    try:
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True, text=True, timeout=3, cwd=cwd,
        )
        if result.returncode == 0 and result.stdout.strip():
            branch = result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass

    # Check for CLAUDE.md
    has_rules = os.path.exists(os.path.join(cwd, "CLAUDE.md"))

    return {
        "project": project,
        "stack": stack,
        "branch": branch,
        "has_rules": "yes" if has_rules else "no",
    }


# --- SQLite Logging ---

def log_to_sqlite(project: str, prompt: str, was_skipped: bool, skip_reason: str,
                  mode: str, enhanced: str | None = None):
    """Log prompt enhancement to SQLite."""
    try:
        conn = sqlite3.connect(DB_PATH, timeout=2)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS prompt_enhancements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT DEFAULT (datetime('now')),
                project TEXT,
                original_prompt TEXT,
                enhanced_prompt TEXT,
                was_skipped BOOLEAN DEFAULT 0,
                skip_reason TEXT,
                mode TEXT DEFAULT 'show'
            )"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_pe_project
               ON prompt_enhancements(project)""",
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_pe_created
               ON prompt_enhancements(created_at)""",
        )
        conn.execute(
            """INSERT INTO prompt_enhancements
               (project, original_prompt, enhanced_prompt, was_skipped, skip_reason, mode)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (project, prompt[:500], enhanced, was_skipped, skip_reason, mode),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass  # Never block on logging failure


# --- Main ---

def main():
    try:
        input_data = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        print("{}")
        sys.exit(0)

    if not isinstance(input_data, dict):
        print("{}")
        sys.exit(0)

    # Official UserPromptSubmit input field is "prompt"; "user_prompt" kept as
    # fallback for older CLI versions (the original bug: only user_prompt was read,
    # so every real prompt arrived empty and was skipped as too_short).
    prompt = input_data.get("prompt") or input_data.get("user_prompt") or ""
    # `or` (not a .get default) so an explicit "cwd": null also falls back
    cwd = input_data.get("cwd") or os.getcwd()

    # Check mode
    if MODE == "off":
        print("{}")
        sys.exit(0)

    # Filter
    enhance, skip_reason = should_enhance(prompt)
    ctx = detect_context(cwd)

    if not enhance:
        log_to_sqlite(ctx["project"], prompt, True, skip_reason, MODE)
        print("{}")
        sys.exit(0)

    # Build enhancement instruction
    template = ENHANCE_MSG_WAIT if MODE == "wait" else ENHANCE_MSG_SHOW
    msg = template.format(**ctx)

    if MODE == "silent":
        msg = msg.replace(
            "At the TOP of your response, show the spec as a short blockquote, "
            "then proceed immediately.",
            "Apply the spec internally; do not display it. Proceed immediately.",
        )

    # additionalContext is the only channel that reaches the model
    # (systemMessage is UI-only). Hard cap under the 10,000-char hook limit.
    msg = msg[:9800]
    log_to_sqlite(ctx["project"], prompt, False, "", MODE, enhanced=TEMPLATE_VERSION)
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": msg,
        }
    }))
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        # A hook must never break the user's prompt: fail open, pass through.
        print("{}")
        sys.exit(0)
