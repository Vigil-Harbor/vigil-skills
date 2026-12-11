#!/usr/bin/env python3
"""Tests for lifecycle-loop's loop_rules helpers (VHS-116).

Stdlib unittest. The script is loaded by file path. Paths resolve from
__file__, so the suite does not depend on the process working directory.
"""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills" / "lifecycle-loop" / "scripts" / "loop_rules.py"
SKILL_ROOT = REPO_ROOT / "skills" / "lifecycle-loop"

# Decision 23: these sequences are written only in this test file.
# A developer path is a drive letter followed by a colon, or a path
# segment whose name is the account-home directory.
MCP_SEQUENCE = "mcp__"
DRIVE_SEQUENCES = ("C:\\", "D:/")
HOME_SEQUENCES = ("/Users/", "/home/", "\\Users\\", "\\home\\")
_DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:")
_HOME_SEGMENT = re.compile(r"(?:[/\\])(?:Users|home)(?:[/\\])")
_SEP = " \u00b7 "


def load_script(path, module_name):
    sys.modules.pop(module_name, None)
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load script at {}".format(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _fence(inner):
    return "```\n{}\n```\n".format(inner)


class TestClassifyMessage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = load_script(SCRIPT, "lifecycle_loop_rules_vhs116")

    def classify(self, text):
        return self.rules.classify_message(text)

    def test_stop_inside_fence(self):
        # Regression for VHS-116: a closing fence does not hide the stop line above it.
        inner = "UNATTENDED STOP: PROJ-1 {0} spec-cycle {0} verdict marker is red".format(_SEP)
        kind, reason = self.classify(_fence(inner))
        self.assertEqual(kind, "spec-cycle-stop")
        self.assertEqual(reason, "verdict marker is red")

        quoted = "```\n   > UNATTENDED STOP: PROJ-2 {0} spec-cycle {0} halted\n```\n".format(_SEP)
        kind, reason = self.classify(quoted)
        self.assertEqual(kind, "spec-cycle-stop")
        self.assertEqual(reason, "halted")

        hidden = "    LOOP RESULT: STOPPED usage-limit\n"
        self.assertEqual(self.classify(hidden), ("ask", "no result line"))

    def test_later_line_wins(self):
        # Regression for VHS-116: a later result line wins in either direction.
        earlier_stop = "UNATTENDED STOP: PROJ-3 {0} spec-cycle {0} halted".format(_SEP)
        later_pr = "LOOP RESULT: PR https://example.com/pull/1"
        kind, reason = self.classify(earlier_stop + "\n" + later_pr + "\n")
        self.assertEqual(kind, "pr")
        self.assertEqual(reason, "https://example.com/pull/1")

        earlier_pr = "LOOP RESULT: PR https://example.com/pull/2"
        later_stop = "UNATTENDED STOP: PROJ-3 {0} ship-spec {0} tests failed".format(_SEP)
        kind, reason = self.classify(earlier_pr + "\n" + later_stop + "\n")
        self.assertEqual(kind, "skill-stop")
        self.assertEqual(reason, "tests failed")

        kind, reason = self.classify("LOOP RESULT: PR\n")
        self.assertEqual(kind, "ask")

        kind, reason = self.classify(
            "LOOP RESULT: STOPPED spec-red \u2014 the review asked for a reply\n"
        )
        self.assertEqual(kind, "spec-cycle-stop")
        self.assertEqual(reason, "the review asked for a reply")

    def test_usage_limit_ask_and_environment(self):
        # Regression for VHS-116: usage-limit, a missing line, and the environment token.
        kind, reason = self.classify("LOOP RESULT: STOPPED usage-limit\n")
        self.assertEqual(kind, "usage-limit")
        self.assertIn("usage-limit", reason)

        kind, reason = self.classify(
            "LOOP RESULT: STOPPED usage-limit until: 1700000000\n"
        )
        self.assertEqual(kind, "usage-limit")
        self.assertIn("until:", reason)

        kind, reason = self.classify(_fence("LOOP RESULT: STOPPED usage-limit"))
        self.assertEqual(kind, "usage-limit")

        self.assertEqual(self.classify("the builder finished the work\n")[0], "ask")
        self.assertEqual(self.classify("")[0], "ask")

        blocked = "LOOP RESULT: STOPPED blocked \u2014 environment: the shell refused the shim"
        kind, reason = self.classify(blocked + "\n")
        self.assertEqual(kind, "env-retry")
        self.assertIn("environment:", blocked)
        self.assertIn("the shell refused the shim", reason)

        denied = "LOOP RESULT: STOPPED denied \u2014 environment: host file missing launch"
        self.assertEqual(self.classify(denied + "\n")[0], "env-retry")

        same_words = "LOOP RESULT: STOPPED blocked \u2014 the shell refused the shim"
        kind, reason = self.classify(same_words + "\n")
        self.assertEqual(kind, "ask")
        self.assertNotIn("environment:", reason)

        self.assertEqual(
            self.classify("LOOP RESULT: STOPPED other \u2014 environment: disk full\n")[0],
            "ask",
        )
        self.assertEqual(self.classify("LOOP RESULT: STOPPED fork \u2014 no recommendation\n")[0], "ask")
        self.assertEqual(self.classify("LOOP RESULT: STOPPED tests-red \u2014 a test failed\n")[0], "ask")
        # The environment token must stand alone, and STOPPED must be its own word.
        self.assertEqual(
            self.classify("LOOP RESULT: STOPPED denied \u2014 nonenvironment: policy refusal\n")[0],
            "ask",
        )
        self.assertEqual(self.classify("LOOP RESULT: STOPPEDusage-limit\n")[0], "ask")
        self.assertEqual(self.classify("LOOP RESULT: PR\n")[0], "ask")
        self.assertEqual(self.classify("LOOP RESULT: PR https://example.com/pull/1\n"),
                         ("pr", "https://example.com/pull/1"))

    def test_drive_marker_without_slash(self):
        self.assertTrue(_DRIVE_PATH.search("E:private.txt"))
        self.assertFalse(_DRIVE_PATH.search("${CLAUDE_CONFIG_DIR:-$HOME/.claude}"))

    def test_cli_classify(self):
        # Regression for VHS-116: classify-message prints kind, a tab, and the reason.
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "classify-message"],
            input="LOOP RESULT: STOPPED usage-limit\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.split("\t", 1)[0], "usage-limit")


class TestClaimLock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = load_script(SCRIPT, "lifecycle_loop_rules_lock_vhs116")

    def test_exclusive_claim(self):
        # Regression for VHS-116: one claim wins, another owner cannot release, no takeover.
        with tempfile.TemporaryDirectory() as tmp:
            lock = os.path.join(tmp, "lifecycle-loop.lock")
            barrier = threading.Barrier(2)
            results = []

            def run(owner):
                barrier.wait()
                results.append((owner, self.rules.claim_lock(lock, owner)))

            threads = [
                threading.Thread(target=run, args=(owner,))
                for owner in ("tick-a", "tick-b")
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            claimed = [owner for owner, result in results if result == "claimed"]
            held = [owner for owner, result in results if result == "held"]
            self.assertEqual(len(claimed), 1, results)
            self.assertEqual(len(held), 1, results)
            owner_path = os.path.join(lock, "owner")
            self.assertEqual(Path(owner_path).read_text(encoding="utf-8"), claimed[0])
            self.assertEqual(self.rules.release_lock(lock, held[0]), "not-owner")
            self.assertTrue(os.path.isdir(lock))
            self.assertEqual(Path(owner_path).read_text(encoding="utf-8"), claimed[0])
            self.assertEqual(self.rules.release_lock(lock, claimed[0]), "released")
            self.assertFalse(os.path.exists(lock))

    def test_held_when_owner_file_is_absent(self):
        # Regression for VHS-116: an existing directory is held, and the helper does not delete it.
        with tempfile.TemporaryDirectory() as tmp:
            lock = os.path.join(tmp, "lifecycle-loop.lock")
            os.mkdir(lock)
            sentinel = os.path.join(lock, "keep")
            Path(sentinel).write_text("stay", encoding="utf-8")
            self.assertEqual(self.rules.claim_lock(lock, "tick-c"), "held")
            self.assertTrue(os.path.isdir(lock))
            self.assertFalse(os.path.exists(os.path.join(lock, "owner")))
            self.assertEqual(Path(sentinel).read_text(encoding="utf-8"), "stay")
            self.assertEqual(self.rules.release_lock(lock, "tick-c"), "not-owner")
            self.assertTrue(os.path.isdir(lock))
            self.assertTrue(os.path.exists(sentinel))

    def test_cli_claim_and_release(self):
        # Regression for VHS-116: the subcommands print claimed, held, released, or not-owner.
        with tempfile.TemporaryDirectory() as tmp:
            lock = os.path.join(tmp, "lifecycle-loop.lock")
            claimed = subprocess.run(
                [sys.executable, str(SCRIPT), "claim-lock", lock, "tick-d"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(claimed.returncode, 0)
            self.assertEqual(claimed.stdout.strip(), "claimed")
            held = subprocess.run(
                [sys.executable, str(SCRIPT), "claim-lock", lock, "tick-e"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(held.stdout.strip(), "held")
            self.assertTrue(os.path.isdir(lock))
            foreign = subprocess.run(
                [sys.executable, str(SCRIPT), "release-lock", lock, "tick-e"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(foreign.stdout.strip(), "not-owner")
            self.assertTrue(os.path.isdir(lock))
            released = subprocess.run(
                [sys.executable, str(SCRIPT), "release-lock", lock, "tick-d"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(released.stdout.strip(), "released")
            self.assertFalse(os.path.exists(lock))


class TestSkillTree(unittest.TestCase):
    def test_no_host_tool_or_developer_path(self):
        # Regression for VHS-116: host-tool and developer-path sequences stay in this test only.
        self.assertTrue(SCRIPT.is_file(), "loop_rules.py is part of the skill tree")
        source = Path(__file__).read_text(encoding="utf-8")
        for sequence in (MCP_SEQUENCE,) + DRIVE_SEQUENCES + HOME_SEQUENCES:
            self.assertIn(sequence, source)
        offenders = []
        for path in sorted(SKILL_ROOT.rglob("*")):
            if not path.is_file():
                continue
            # Bytecode is not skill text. The sequences live in source files.
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(REPO_ROOT).as_posix()
            if MCP_SEQUENCE in text:
                offenders.append("{} contains {}".format(rel, MCP_SEQUENCE))
            for sequence in DRIVE_SEQUENCES + HOME_SEQUENCES:
                if sequence in text:
                    offenders.append("{} contains {}".format(rel, sequence))
            for match in _DRIVE_PATH.finditer(text):
                offenders.append("{} drive path at {}".format(rel, match.start()))
            for match in _HOME_SEGMENT.finditer(text):
                offenders.append("{} home segment at {}".format(rel, match.start()))
        self.assertEqual(offenders, [])

    def test_lint_and_inventory(self):
        # Regression for VHS-116: lifecycle-loop lints clean and the inventory counts 13 skills.
        sys.path.insert(0, str(REPO_ROOT))
        import lint  # noqa: E402

        skills = sorted((REPO_ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 13)
        findings = lint.lint_path(SKILL_ROOT / "SKILL.md")
        errors = [item for item in findings if item[0] == lint.ERROR]
        warns = [item for item in findings if item[0] == lint.WARN]
        self.assertEqual(errors, [], findings)
        self.assertEqual(warns, [], findings)


class TestSendBack(unittest.TestCase):
    def test_send_back_contract(self):
        # Regression for VHS-130: a send-back reply resumes the builder and the next tick parks the new head.
        queue = (SKILL_ROOT / "operator-queue.md").read_text(encoding="utf-8")
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        gate = (SKILL_ROOT / "gate.md").read_text(encoding="utf-8")
        builder = (SKILL_ROOT / "builder.md").read_text(encoding="utf-8")

        for phrase in (
            "send back:",
            "SEND-BACK:",
            "lifecycle-loop: send-back not delivered",
            "nearest preceding heading",
            "whitespace only, apply nothing",
            "belongs to no ticket",
            "does not resume",
            "still the current head",
            "does not remove the parked label",
            "both merge and send back",
            "never skips a heading",
            "body update",
        ):
            self.assertIn(phrase, queue, phrase)

        for phrase in (
            "SEND-BACK:",
            "does not re-arm",
            "send-back waiting on the builder",
            "differs from the sha",
            "body update",
        ):
            self.assertIn(phrase, skill, phrase)

        for phrase in (
            "SEND-BACK:",
            "No result sends findings.",
            "a round the tick numbered above 3 still runs",
            "three rounds are the stop",
            "GATE RESULT:",
        ):
            self.assertIn(phrase, gate, phrase)

        for phrase in (
            "SEND-BACK:",
            "Do not run a spec cycle.",
            "Change the code to the quoted words",
        ):
            self.assertIn(phrase, builder, phrase)

        # The fix-pass sentence stays, and the send-back paragraph follows it.
        fix_pass = "That message is a fix pass in the same worktree."
        send_back_pass = "A message whose first line is `SEND-BACK:` is that same fix pass."
        self.assertLess(builder.index(fix_pass), builder.index(send_back_pass))

        comment_at = queue.index("Post the `SEND-BACK:` comment")
        resume_at = queue.index(
            "send this message to that builder thread with the resume capability"
        )
        failure_at = queue.index("Post a commit status of `failure`")
        removal_at = queue.index(
            "Remove the parked label only after that failure post has succeeded"
        )
        self.assertLess(comment_at, resume_at)
        self.assertLess(resume_at, failure_at)
        self.assertNotIn("Post a commit status of `failure`", queue[:resume_at])
        failure_clause = queue[failure_at:removal_at]
        self.assertIn(
            "only when the recorded sha is still the current head",
            failure_clause,
        )
        self.assertLess(failure_at, removal_at)
        self.assertLess(removal_at, queue.index("does not remove the parked label"))
        self.assertNotIn("Remove the parked label", queue[:failure_at])


if __name__ == "__main__":
    unittest.main(verbosity=2)
