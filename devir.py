#!/usr/bin/env python3
"""Save a small local handoff before Codex compacts a long conversation."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

VERSION = "0.1.0"
MAX_NOTE = 500
MAX_ITEMS = 8


class DevirError(Exception):
    """A safe-to-display CLI error."""


def git(repo, *args, required=True):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env=env, timeout=4, check=False,
    )
    if result.returncode != 0:
        if required:
            raise DevirError("Git could not read this checkout. Run inside a trusted Git worktree.")
        return b""
    return result.stdout


def checkout(path):
    root = git(path, "rev-parse", "--show-toplevel").removesuffix(b"\n")
    return Path(os.fsdecode(root)).resolve()


def state_dir(root):
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    key = hashlib.sha256(os.fsencode(root)).hexdigest()[:32]
    return base / "devir" / key


def write_local(path, contents):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, encoding="utf-8", mode="w", delete=False, prefix=".devir-"
    ) as tmp:
        name = tmp.name
        try:
            tmp.write(contents)
            tmp.close()
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)


def format_note(value):
    if not isinstance(value, str) or len(value) > MAX_NOTE:
        raise DevirError(f"Each note must be text of at most {MAX_NOTE} characters.")
    value = " ".join(value.split())
    if not value or not value.isprintable():
        raise DevirError("Notes must be nonempty and cannot contain control characters.")
    return value


def note_list(items):
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise DevirError(f"At most {MAX_ITEMS} entries per note section.")
    return [format_note(item) for item in items]


def saved_notes(path):
    try:
        with path.open(encoding="utf-8") as f:
            contents = f.read(65537)
    except FileNotFoundError:
        return {}
    if len(contents) > 65536:
        raise DevirError("The saved note file is too large.")
    try:
        data = json.loads(contents)
    except ValueError:
        raise DevirError("The local note file is invalid.") from None
    if not isinstance(data, dict) or not {"goal", "next", "done", "passed"} <= data.keys():
        raise DevirError("The local note file is invalid.")
    return {"goal": format_note(data["goal"]), "next": format_note(data["next"]),
            "done": note_list(data["done"]), "passed": note_list(data["passed"])}


def status_counts(raw):
    rows = iter(raw.split(b"\0"))
    counts = dict(staged=0, unstaged=0, untracked=0, conflicts=0)
    for row in rows:
        if not row:
            continue
        state = row[:2]
        if state == b"??":
            counts["untracked"] += 1
        elif state in {b"DD", b"AU", b"UD", b"UA", b"DU", b"AA", b"UU"}:
            counts["conflicts"] += 1
        else:
            counts["staged"] += state[0:1] != b" "
            counts["unstaged"] += state[1:2] != b" "
            if b"R" in state or b"C" in state:
                next(rows, None)  # Porcelain -z appends the old name to rename/copy rows.
    return counts


def literal(text):
    # Single-line list content remains text in a Markdown viewer.
    return re.sub(r"([\\<>*_!#\[\].\x60|&])", r"\\\1", text)


def capture(root, reason):
    target = state_dir(root)
    notes = saved_notes(target / "notes.json")
    head = git(root, "rev-parse", "--verify", "HEAD", required=False).strip()
    sha = head[:12].decode("ascii") if re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", head) else None
    counts = status_counts(git(root, "status", "--porcelain=v1", "-z",
                               "--untracked-files=all", "--ignore-submodules=all"))
    report = [
        "# Devir / Work handoff",
        "",
        f"Captured: {datetime.now(timezone.utc).isoformat(timespec='seconds')} ({reason})",
        "",
        "## Observed Git state",
        f"- HEAD: {sha or 'No commit found'}",
        f"- Staged: {counts['staged']} | Unstaged: {counts['unstaged']} | "
        f"Untracked: {counts['untracked']} | Conflicts: {counts['conflicts']}",
        "",
        "## Working notes (recorded manually; not verified by Devir)",
        f"- Goal: {literal(notes['goal']) if notes else 'Not recorded'}",
        f"- Next: {literal(notes['next']) if notes else 'Not recorded'}",
    ]
    for key, label in (("done", "Done"), ("passed", "Tests marked as passed")):
        report.extend(("", f"### {label}"))
        report.extend(f"- {literal(entry)}" for entry in notes.get(key, []))
        if not notes.get(key):
            report.append("- Not recorded")
    report.extend(("", "Before continuing, recheck the current worktree and stale notes. "
                   "No tests were run by Devir.", ""))
    write_local(target / "handoff.md", "\n".join(report))


def precompact():
    try:
        raw = sys.stdin.read(65537)
        if len(raw) > 65536:
            raise DevirError("Hook input exceeded its size limit.")
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise DevirError("Invalid hook input.")
        if event.get("hook_event_name") == "PreCompact" and event.get("trigger") == "auto":
            cwd = event.get("cwd")
            if not isinstance(cwd, str) or not Path(cwd).is_absolute():
                raise DevirError("Missing absolute project path.")
            # Intentionally never open transcript_path or include fields from the event in the report.
            capture(checkout(cwd), "before automatic compaction")
            print(json.dumps({"continue": True, "systemMessage": "Devir saved a local checkpoint."}))
            return 0
    except (DevirError, ValueError, OSError, subprocess.TimeoutExpired):
        # Do not block compaction or echo filesystem details from an error.
        print(json.dumps({"continue": True, "systemMessage": "Devir skipped the checkpoint."}))
        return 0
    print(json.dumps({"continue": True}))
    return 0


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--repo", default=".", help="Path inside the worktree (default: current folder)")
    commands = cli.add_subparsers(dest="command", required=True)
    note = commands.add_parser("note", help="Replace the notes for this checkout")
    note.add_argument("--goal", required=True)
    note.add_argument("--next", required=True)
    note.add_argument("--done", action="append", default=[])
    note.add_argument("--passed", action="append", default=[], help="A test result you observed; not executed")
    commands.add_parser("capture", help="Save a checkpoint now")
    commands.add_parser("show", help="Print the most recent saved checkpoint")
    commands.add_parser("precompact", help="Handle Codex PreCompact JSON on stdin")
    args = cli.parse_args()
    if args.command == "precompact":
        return precompact()
    try:
        root = checkout(args.repo)
        target = state_dir(root)
        if args.command == "note":
            notes = {"goal": format_note(args.goal), "next": format_note(args.next),
                     "done": note_list(args.done), "passed": note_list(args.passed)}
            write_local(target / "notes.json", json.dumps(notes, ensure_ascii=False) + "\n")
            print("Notes saved locally; run capture or wait for automatic compaction.")
        elif args.command == "capture":
            capture(root, "manual")
            print("Local checkpoint saved. Use devir.py show to read it.")
        else:
            try:
                print((target / "handoff.md").read_text(encoding="utf-8"), end="")
            except FileNotFoundError:
                raise DevirError("No checkpoint yet. Run capture first.") from None
    except (DevirError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        detail = str(exc) if isinstance(exc, DevirError) else "Unable to access local Git state or Devir storage."
        print(f"devir: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
