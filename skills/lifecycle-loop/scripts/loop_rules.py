#!/usr/bin/env python3
"""Stop-line classifier and exclusive claim lock for lifecycle-loop.

Stdlib only. Python 3.8. No network.

    loop_rules.py classify-message
    loop_rules.py claim-lock <dir> <owner>
    loop_rules.py release-lock <dir> <owner>

classify-message reads stdin and prints kind, a tab, and the reason.
claim-lock prints claimed or held. It creates the directory with os.mkdir
and writes the owner file only after that succeeds. FileExistsError prints
held. claim-lock never removes a directory.
release-lock prints released or not-owner. It removes the directory only
when the owner file matches this owner.
"""

from __future__ import annotations

import os
import sys

# Regression for VHS-116: a later result line wins, fences included.

_STOP = "UNATTENDED STOP:"
_LOOP = "LOOP RESULT:"
_SEP = " \u00b7 "


def _prepare(raw):
    """Drop up to three leading spaces, then one leading quote marker."""
    index = 0
    while index < 3 and index < len(raw) and raw[index] == " ":
        index += 1
    line = raw[index:]
    if line.startswith("> "):
        line = line[2:]
    return line.rstrip()


def _result_line(text):
    """The last line that starts with a result prefix. Fences are ordinary lines."""
    if not text:
        return None
    chosen = None
    for raw in reversed(text.splitlines()):
        line = _prepare(raw)
        if line.startswith(_STOP) or line.startswith(_LOOP):
            chosen = line
            break
    return chosen


def _why(body):
    if " \u2014 " in body:
        return body.split(" \u2014 ", 1)[1].strip()
    return body.strip()


def _classify_unattended(rest):
    parts = rest.split(_SEP)
    skill = parts[1].strip() if len(parts) > 1 else ""
    if len(parts) > 2:
        reason = _SEP.join(parts[2:]).strip()
    else:
        reason = rest
    if skill == "spec-cycle":
        return ("spec-cycle-stop", reason)
    return ("skill-stop", reason)


def _stopped_class(body):
    """The word after STOPPED, before a space or a dash."""
    head = body.split(" \u2014 ", 1)[0].strip()
    if not head:
        return ""
    return head.split(None, 1)[0]


def _classify_stopped(rest):
    body = rest[len("STOPPED"):].strip()
    klass = _stopped_class(body)
    if klass == "usage-limit":
        return ("usage-limit", body)
    if klass == "spec-red":
        return ("spec-cycle-stop", _why(body))
    if klass in ("denied", "blocked"):
        if "environment:" in rest:
            return ("env-retry", _why(body))
        return ("ask", _why(body))
    return ("ask", _why(body) if body else rest)


def _classify_loop(rest):
    if rest.startswith("PR ") or rest == "PR":
        url = rest[2:].strip() if rest.startswith("PR") else ""
        if rest.startswith("PR "):
            url = rest[3:].strip()
        elif rest == "PR":
            url = ""
        if url:
            return ("pr", url)
        return ("ask", rest)
    if rest.startswith("STOPPED"):
        return _classify_stopped(rest)
    return ("ask", rest)


def classify_message(text):
    """Return (kind, reason) for one thread message.

    kind is spec-cycle-stop, skill-stop, pr, usage-limit, env-retry, or ask.
    A missing result line is ask. A later result line wins.
    """
    if text is None:
        text = ""
    if not isinstance(text, str):
        text = str(text)
    line = _result_line(text)
    if line is None:
        return ("ask", "no result line")
    if line.startswith(_STOP):
        return _classify_unattended(line[len(_STOP):].strip())
    return _classify_loop(line[len(_LOOP):].strip())


def claim_lock(directory, owner):
    """Create directory as this owner. Return claimed or held.

    FileExistsError is held, including when the owner file is absent.
    The owner file is written only after mkdir succeeds. This function
    never removes a directory.
    """
    directory = os.fspath(directory)
    try:
        os.mkdir(directory)
    except FileExistsError:
        return "held"
    owner_path = os.path.join(directory, "owner")
    with open(owner_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(owner)
    return "claimed"


def release_lock(directory, owner):
    """Remove directory only when its owner file matches. Else not-owner."""
    directory = os.fspath(directory)
    owner_path = os.path.join(directory, "owner")
    try:
        with open(owner_path, "r", encoding="utf-8", newline="\n") as handle:
            current = handle.read()
    except OSError:
        return "not-owner"
    if current != owner:
        return "not-owner"
    try:
        os.remove(owner_path)
        os.rmdir(directory)
    except OSError:
        try:
            with open(owner_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(owner)
        except OSError:
            pass
        return "not-owner"
    return "released"


def _usage():
    sys.stderr.write(
        "usage: loop_rules.py classify-message | "
        "claim-lock <dir> <owner> | release-lock <dir> <owner>\n"
    )


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        _usage()
        return 2
    command = argv[0]
    if command == "classify-message":
        if len(argv) != 1:
            _usage()
            return 2
        kind, reason = classify_message(sys.stdin.read())
        sys.stdout.write("{}\t{}\n".format(kind, reason))
        return 0
    if command in ("claim-lock", "release-lock"):
        if len(argv) != 3:
            _usage()
            return 2
        if command == "claim-lock":
            result = claim_lock(argv[1], argv[2])
        else:
            result = release_lock(argv[1], argv[2])
        sys.stdout.write(result + "\n")
        return 0
    _usage()
    return 2


if __name__ == "__main__":
    sys.exit(main())
