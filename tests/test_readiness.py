import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class ReadinessTests(unittest.TestCase):
    def test_portable_command_produces_bilingual_summary_without_transcripts(self):
        script = Path(__file__).resolve().parents[1] / "check_demo.py"
        with tempfile.TemporaryDirectory() as cwd:
            process = subprocess.run(
                [sys.executable, "-E", "-S", str(script)], cwd=cwd, capture_output=True, text=True
            )
        self.assertEqual(process.returncode, 0)
        report = json.loads(process.stdout)
        self.assertTrue(report["passed"])
        self.assertEqual(set(report["languages"]), {"ar", "en"})
        for summary in report["languages"].values():
            self.assertGreaterEqual(summary["total"], 6)
            self.assertEqual(summary["passed"], summary["total"])
            self.assertEqual(summary["failed_cases"], [])
        self.assertNotIn("ORD-", process.stdout)

    def test_failed_case_is_identifiable_without_user_content(self):
        import check_demo

        rows = [{"test": "Sample", "passed": False, "answer": "private-test-marker"}]
        with patch.object(check_demo, "run_evaluations", return_value=rows) as run:
            report = check_demo.build_report()
        self.assertFalse(report["passed"])
        self.assertEqual(report["languages"]["ar"]["failed_cases"], ["Sample"])
        self.assertNotIn("private-test-marker", json.dumps(report))
        self.assertTrue(all(c.kwargs["use_openai"] is False for c in run.call_args_list))

    def test_empty_suite_does_not_pass(self):
        import check_demo

        with patch.object(check_demo, "run_evaluations", return_value=[]):
            self.assertFalse(check_demo.build_report()["passed"])
