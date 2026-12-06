#!/usr/bin/env python3
"""Phrase pins for grilling's Open-frontier bound (VHS-38).

Stdlib unittest. The skill has no script of its own to test; these pin the
replacement paragraph, the same way tests/test_ship_spec_skill.py pins its skill.
"""

from __future__ import annotations

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL = REPO_ROOT / "skills" / "grilling" / "SKILL.md"

OLD_SENTENCE = (
    "The Open frontier is bounded by construction at "
    "`(round_cap + 1) × question_cap` named items plus one rolled-up item "
    "per deferred subtree."
)


class TestGrillingBound(unittest.TestCase):

    # Regression for VHS-38: the Open-frontier bound must say why pending F-items do not count, and name the fences it supersedes.
    def test_bound_names_pending_items_and_the_fences(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("Pending F-items do not count against that bound", text)
        self.assertIn("still listed as its own Open frontier item", text)
        self.assertIn(
            "A fact request already rendered still counts against that product, "
            "including when a later dispatch does not run or none is scheduled",
            text,
        )
        self.assertIn("VHS-33 checklist row 9", text)
        self.assertIn("VHS-36 re-assertion", text)
        self.assertIn("for this line only", text)
        self.assertNotIn(OLD_SENTENCE, text)


if __name__ == "__main__":
    unittest.main()
