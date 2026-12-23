#!/usr/bin/env python
"""claim-replay 的自测。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import claim_replay  # noqa: E402


def run(*args):
    return subprocess.run(
        [sys.executable, os.path.join(HERE, "claim_replay.py"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=HERE,
    )


def codes(name, **kw):
    res = claim_replay.audit(os.path.join(HERE, "fixtures", name), **kw)
    return [f["code"] for f in res["findings"]], res


class CleanTest(unittest.TestCase):
    def test_clean_report_passes(self):
        cs, res = codes("good.md")
        self.assertEqual(cs, [])
        self.assertEqual(res["verdict"], "pass")
        self.assertEqual((res["claims"], res["evidence"], res["backed"]), (3, 3, 3))
        self.assertEqual(res["coverage"], 1.0)

    def test_cli_exit_zero(self):
        self.assertEqual(run("audit", "fixtures/good.md").returncode, 0)

    def test_json_shape_is_stable(self):
        r = run("audit", "fixtures/good.md", "--json")
        data = json.loads(r.stdout)
        self.assertEqual(
            sorted(data),
            [
                "backed",
                "claims",
                "coverage",
                "evidence",
                "findings",
                "ran",
                "report",
                "verdict",
            ],
        )


class FindingTest(unittest.TestCase):
    def test_exit_mismatch(self):
        cs, res = codes("exit-lie.md")
        self.assertIn("C101", cs)
        self.assertEqual(res["backed"], 0)
        self.assertIn(
            "exit=0", [f for f in res["findings"] if f["code"] == "C101"][0]["detail"]
        )

    def test_expect_missing(self):
        self.assertIn("C102", codes("expect-miss.md")[0])

    def test_claim_without_evidence(self):
        cs, res = codes("no-evidence.md")
        self.assertIn("C103", cs)
        self.assertEqual(res["evidence"], 0)

    def test_missing_artifact_drops_backed(self):
        cs, res = codes("artifact-missing.md")
        self.assertIn("C104", cs)
        self.assertEqual(res["backed"], 0)

    def test_prose_only_section(self):
        self.assertIn("C105", codes("prose-only.md")[0])

    def test_thin_claim(self):
        self.assertIn("C106", codes("thin.md")[0])

    def test_timeout(self):
        self.assertIn("C107", codes("slow.md", timeout=0.4)[0])

    def test_command_outside_allowlist(self):
        self.assertIn("C108", codes("disallowed.md")[0])

    def test_duplicate_id(self):
        self.assertIn("C109", codes("dup.md")[0])

    def test_broken_evidence_line(self):
        self.assertIn("C110", codes("bad-evidence.md")[0])

    def test_orphan_evidence(self):
        self.assertIn("C111", codes("orphan.md")[0])

    def test_all_bad_exit_one(self):
        for name in (
            "exit-lie.md",
            "expect-miss.md",
            "no-evidence.md",
            "prose-only.md",
        ):
            self.assertEqual(
                run("audit", f"fixtures/{name}", "--timeout", "0.5").returncode, 1
            )

    def test_missing_report_exits_two(self):
        self.assertEqual(run("audit", "fixtures/nope.md").returncode, 2)


class ModeTest(unittest.TestCase):
    def test_no_run_skips_execution(self):
        cs, res = codes("exit-lie.md", run=False)
        self.assertNotIn("C101", cs)
        self.assertFalse(res["ran"])

    def test_no_run_keeps_static_findings(self):
        self.assertIn("C103", codes("no-evidence.md", run=False)[0])

    def test_allow_extends_allowlist(self):
        cs, _ = codes("disallowed.md", allow={"true"})
        self.assertNotIn("C108", cs)

    def test_coverage_math_on_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(
                    '- [claim C1] 第一结论真的成立\n  evidence: `python -c "pass"` exit=0\n\n'
                    "- [claim C2] 第二条结论没人管\n"
                )
            res = claim_replay.audit(p)
            self.assertEqual(res["coverage"], 0.5)
            self.assertEqual(res["verdict"], "fail")

    def test_parse_evidence_quoted_expect(self):
        self.assertEqual(
            claim_replay.parse_evidence('`x` exit=0 expect="a b"'), ("x", 0, "a b")
        )

    def test_parse_evidence_bad(self):
        self.assertIsNone(claim_replay.parse_evidence("x exit=0"))
        self.assertIsNone(claim_replay.parse_evidence("`x`"))


if __name__ == "__main__":
    unittest.main()
