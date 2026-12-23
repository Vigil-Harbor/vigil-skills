#!/usr/bin/env python3
"""Tests for spec-cycle's resolve_model.py (VHS-123).

Stdlib unittest. Fixture catalog only. The script is loaded by file path.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills" / "spec-cycle" / "scripts" / "resolve_model.py"


def catalog_fixture(**overrides):
    data = {
        "sessionDefault": "cursor-grok-4.7",
        "providers": [
            {
                "id": "cursor",
                "canRun": True,
                "defaultModel": "cursor-grok-4.6",
                "models": [
                    {"id": "cursor-grok-4.6", "effort": ["low", "high"]},
                    {"id": "cursor-grok-4.7", "effort": ["low", "high"]},
                    {"id": "plain", "effort": []},
                    {"id": "pin-low", "effort": ["low"]},
                ],
            },
            {
                "id": "codex",
                "canRun": True,
                "defaultModel": "gpt-6.2-sol",
                "models": [
                    {"id": "gpt-6.1-sol", "effort": ["low", "high"]},
                    {"id": "gpt-6.2-sol", "effort": ["low", "high"]},
                ],
            },
            {
                "id": "offline",
                "canRun": False,
                "defaultModel": "offline-1",
                "models": [{"id": "offline-1", "effort": ["high"]}],
            },
        ],
    }
    data.update(overrides)
    return data


class ResolveModelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.catalog_path = self.root / "catalog.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write_catalog(self, data):
        self.catalog_path.write_text(json.dumps(data), encoding="utf-8")

    def run_cli(self, *args, catalog=None):
        if catalog is not None:
            self.write_catalog(catalog)
        cmd = [sys.executable, str(SCRIPT), "--catalog", str(self.catalog_path), *args]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def ok(self, value, catalog=None):
        result = self.run_cli("--value", value, catalog=catalog or catalog_fixture())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 5, result.stdout)
        parsed = {}
        for line in lines:
            key, _, rest = line.partition(": ")
            parsed[key] = rest
        return parsed

    def expect_fail(self, value, code, message, catalog=None):
        result = self.run_cli("--value", value, catalog=catalog or catalog_fixture())
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, message + "\n")

    def test_bare_line_chooses_higher_version(self):
        # Regression for VHS-123: a bare line takes the newest matching id.
        parsed = self.ok("grok")
        self.assertEqual(parsed["model"], "cursor-grok-4.7")
        self.assertEqual(parsed["family"], "grok")
        self.assertEqual(parsed["effort"], "none")
        self.assertEqual(parsed["warning"], "none")

    def test_provider_line_and_effort(self):
        parsed = self.ok("codex sol high")
        self.assertEqual(parsed["model"], "gpt-6.2-sol")
        self.assertEqual(parsed["family"], "gpt")
        self.assertEqual(parsed["effort"], "high")

    def test_bare_provider_default(self):
        parsed = self.ok("codex")
        self.assertEqual(parsed["model"], "gpt-6.2-sol")

    def test_token_that_is_provider_and_line_is_line(self):
        data = catalog_fixture()
        data["providers"].append({
            "id": "grok",
            "canRun": True,
            "defaultModel": "other-1",
            "models": [
                {"id": "other-1", "effort": ["high"]},
                {"id": "grok-4.8", "effort": ["high"]},
            ],
        })
        parsed = self.ok("grok", catalog=data)
        self.assertEqual(parsed["model"], "grok-4.8")
        self.assertEqual(parsed["family"], "grok")

    def test_exact_pin_with_effort(self):
        parsed = self.ok("cursor-grok-4.6 high")
        self.assertEqual(parsed["model"], "cursor-grok-4.6")
        self.assertEqual(parsed["effort"], "high")

    def test_stale_pin_warns(self):
        parsed = self.ok("cursor-grok-9.9")
        self.assertEqual(parsed["model"], "cursor-grok-9.9")
        self.assertEqual(parsed["warning"], "not listed as current")
        self.assertEqual(parsed["effort"], "none")

    def test_digit_selector_is_never_a_line(self):
        parsed = self.ok("grok-4")
        self.assertEqual(parsed["warning"], "not listed as current")
        self.assertEqual(parsed["model"], "grok-4")

    def test_no_match(self):
        self.expect_fail("nope", 1, "no match")

    def test_rejected_effort_on_pin_and_line(self):
        self.expect_fail("pin-low high", 1, "rejected name")
        data = catalog_fixture()
        data["providers"][0]["models"] = [
            {"id": "cursor-grok-4.7", "effort": ["low"]},
        ]
        self.expect_fail("grok high", 1, "rejected name", catalog=data)

    def test_empty_effort_list_warns(self):
        parsed = self.ok("plain high")
        self.assertEqual(parsed["model"], "plain")
        self.assertEqual(parsed["effort"], "none")
        self.assertEqual(parsed["warning"], "effort ignored")

    def test_version_tie_prints_every_tied_id(self):
        data = catalog_fixture()
        data["providers"][0]["models"].append(
            {"id": "other-grok-4.7", "effort": ["high"]})
        result = self.run_cli("--value", "grok", catalog=data)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "tie: cursor-grok-4.7 other-grok-4.7\n")

    def test_can_run_false_on_pin(self):
        self.expect_fail("offline-1", 1, "cannot be reached")

    def test_missing_provider_default(self):
        data = catalog_fixture()
        data["providers"][1].pop("defaultModel")
        self.expect_fail("codex", 1, "provider default not visible", catalog=data)

    def test_default_with_and_without_session_default(self):
        result = self.run_cli("--default", catalog=catalog_fixture())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("model: cursor-grok-4.7\n", result.stdout)
        data = catalog_fixture()
        data.pop("sessionDefault")
        result = self.run_cli("--default", catalog=data)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "host default not visible\n")

    def test_empty_family(self):
        data = {
            "providers": [{
                "id": "digits",
                "canRun": True,
                "models": [{"id": "123", "effort": ["high"]}],
            }],
        }
        self.expect_fail("123", 1, "family unresolved", catalog=data)

    def test_cursor_case_and_unknown_effort_exit_1(self):
        self.expect_fail("Cursor grok", 1, "no match")
        # `fast` is not in the fixture effort vocabulary, so the last token stays
        # model text and the two-token value matches no pin, stale pin, or line.
        self.expect_fail("cursor grok fast", 1, "no match")

    def test_non_ascii_digit_is_not_a_stale_pin(self):
        # Regression for VHS-123: a stale pin requires an ASCII digit.
        self.expect_fail("grok\u00b2", 1, "no match")

    def test_invalid_utf8_catalog_exits_2(self):
        # Regression for VHS-123: undecodable catalog bytes are rejected name.
        self.catalog_path.write_bytes(b"\xff\xfe not utf8")
        result = self.run_cli("--value", "grok")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "rejected name\n")

    def test_invalid_catalog_json_exits_2(self):
        self.catalog_path.write_text("{", encoding="utf-8")
        result = self.run_cli("--value", "grok")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "rejected name\n")

    def test_model_missing_id_or_effort_exits_2(self):
        data = catalog_fixture()
        data["providers"][0]["models"][0] = {"effort": ["high"]}
        result = self.run_cli("--value", "grok", catalog=data)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "rejected name\n")
        data = catalog_fixture()
        data["providers"][0]["models"][0] = {"id": "cursor-grok-4.6"}
        result = self.run_cli("--value", "grok", catalog=data)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "rejected name\n")

    def test_grok_and_cursor_grok_high_same_family(self):
        bare = {
            "providers": [{
                "id": "cursor",
                "canRun": True,
                "models": [{"id": "grok-4.7", "effort": ["high"]}],
            }],
        }
        prefixed = {
            "providers": [{
                "id": "cursor",
                "canRun": True,
                "models": [{"id": "cursor-grok-4.7", "effort": ["high"]}],
            }],
        }
        a = self.ok("grok", catalog=bare)
        b = self.ok("cursor grok high", catalog=prefixed)
        self.assertEqual(a["family"], "grok")
        self.assertEqual(b["family"], "grok")
        self.assertEqual(a["family"], b["family"])

    def test_family_keeps_stem_when_stem_is_also_a_provider_id(self):
        # Regression for VHS-123: dropping every provider-id segment must not empty the family.
        data = {
            "providers": [
                {
                    "id": "cursor",
                    "canRun": True,
                    "models": [{"id": "cursor-grok-4.7", "effort": ["high"]}],
                },
                {
                    "id": "grok",
                    "canRun": True,
                    "models": [{"id": "other-1.0", "effort": ["high"]}],
                },
            ],
        }
        parsed = self.ok("cursor grok high", catalog=data)
        self.assertEqual(parsed["model"], "cursor-grok-4.7")
        self.assertEqual(parsed["family"], "grok")

    def test_family_ignores_an_effort_or_variant_segment(self):
        # Regression for VHS-123: an effort or variant in the id is never the family.
        data = {"providers": [
            {"id": "cursor", "canRun": True, "models": [
                {"id": "cursor-grok-4.7-high", "effort": []}, {"id": "grok-4.6-mini", "effort": []}]},
            {"id": "grok", "canRun": True, "models": []}]}
        self.assertEqual(self.ok("cursor grok high", catalog=data)["family"], "grok")
        self.assertEqual(self.ok("cursor grok-4.6-mini", catalog=data)["family"], "grok")

    def test_provider_id_grok_with_model_grok(self):
        data = {
            "providers": [{
                "id": "grok",
                "canRun": True,
                "models": [{"id": "grok-4.7", "effort": ["high"]}],
            }],
        }
        parsed = self.ok("grok", catalog=data)
        self.assertEqual(parsed["model"], "grok-4.7")
        self.assertEqual(parsed["family"], "grok")

    def test_bare_pin_listed_under_two_providers(self):
        data = catalog_fixture()
        data["providers"][1]["models"].append(
            {"id": "cursor-grok-4.7", "effort": ["high"]})
        result = self.run_cli("--value", "cursor-grok-4.7", catalog=data)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "tie: codex cursor\n")

    def test_line_matches_all_can_run_false(self):
        data = {
            "providers": [{
                "id": "offline",
                "canRun": False,
                "models": [{"id": "offline-grok-1", "effort": ["high"]}],
            }],
        }
        self.expect_fail("grok", 1, "cannot be reached", catalog=data)

    def test_usage_error_exits_2(self):
        self.write_catalog(catalog_fixture())
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--catalog", str(self.catalog_path)],
            capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "rejected name\n")
        missing = subprocess.run(
            [sys.executable, str(SCRIPT), "--catalog"],
            capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertEqual(missing.stderr, "rejected name\n")

    def test_provider_is_printed(self):
        # Regression for VHS-123: one id can sit under two providers, so the id alone is not a launch target.
        data = catalog_fixture()
        data["providers"][0]["models"].append({"id": "gpt-6.2-sol", "effort": ["high"]})
        self.assertEqual(self.ok("codex sol high", catalog=data)["provider"], "codex")
        self.assertEqual(self.ok("grok", catalog=data)["provider"], "cursor")
        self.expect_fail("sol", 1, "tie: codex cursor", catalog=data)

    def test_effort_carried_in_the_id(self):
        # Regression for VHS-123: a subagent tool that lists `x-high` variants and no effort lists.
        data = {"providers": [{"id": "native", "canRun": True, "models": [
            {"id": "grok-4.6-high", "effort": []},
            {"id": "grok-4.7-high", "effort": []},
            {"id": "grok-4.7-high-fast", "effort": []},
            {"id": "grok-4.7-low", "effort": []}]}]}
        parsed = self.ok("grok high", catalog=data)
        self.assertEqual((parsed["model"], parsed["effort"], parsed["warning"]),
                         ("grok-4.7-high", "high", "none"))

    def test_plain_id_beats_its_variant(self):
        data = catalog_fixture()
        data["providers"][1]["models"].append({"id": "gpt-6.2-sol-mini", "effort": ["high"]})
        self.assertEqual(self.ok("codex sol high", catalog=data)["model"], "gpt-6.2-sol")

    def test_default_takes_provider_and_effort(self):
        # Regression for VHS-123: the configured default can be listed under two providers.
        data = catalog_fixture(sessionDefault="codex gpt-6.2-sol high")
        data["providers"][0]["models"].append({"id": "gpt-6.2-sol", "effort": ["high"]})
        result = self.run_cli("--default", catalog=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("provider: codex\n", result.stdout)
        self.assertIn("effort: high\n", result.stdout)

    def test_default_ignores_value(self):
        result = self.run_cli("--default", "--value", "nope",
                              catalog=catalog_fixture())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("model: cursor-grok-4.7\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
