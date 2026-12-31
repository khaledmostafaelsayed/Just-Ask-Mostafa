import json
import unittest
from unittest.mock import patch

from agent import SupportAgent
from evaluator import TEST_CASES, run_evaluations


class EvaluationIntegrityTests(unittest.TestCase):
    def test_unexpected_calls_fail_even_when_the_answer_matches(self):
        for language in ("ar", "en"):
            for index in (0, 4):
                with self.subTest(language=language, index=index):
                    case = TEST_CASES[language][index]
                    tools = [{"tool": "search_faq"}]
                    if case["expected_tool"]:
                        tools.append({"tool": case["expected_tool"]})
                    reply = {"answer": " ".join(case["must_contain"]), "tool_calls": tools}
                    with patch("evaluator.SupportAgent.reply", return_value=reply):
                        row = run_evaluations(language=language)[index]
                    self.assertFalse(row["passed"])
                    self.assertTrue(row["failures"])

    def test_export_does_not_disclose_exception_contents(self):
        with patch("evaluator.SupportAgent.reply", side_effect=RuntimeError("private-test-marker")):
            rows = run_evaluations()
        self.assertTrue(all(not row["passed"] and row["failures"] for row in rows))
        self.assertFalse("private-test-marker" in json.dumps(rows))

    def test_tool_order_is_preserved(self):
        calls = [{"tool": "search_faq"}, {"tool": "lookup_order"}, {"tool": "search_faq"}]
        with patch("evaluator.SupportAgent.reply", return_value={"answer": "", "tool_calls": calls}):
            self.assertEqual(run_evaluations()[0]["tools"], "search_faq, lookup_order, search_faq")

    def test_order_checks_reject_wrong_or_missing_ids_without_exporting_arguments(self):
        for language in ("ar", "en"):
            for index, case in enumerate(TEST_CASES[language]):
                if case["expected_tool"] not in ("lookup_order", "check_refund_eligibility"):
                    continue
                for arguments in ({"order_id": "ORD-8080"}, {}, {"order_id": ["private-test-marker"]}):
                    with self.subTest(language=language, case=case["name"], arguments=arguments):
                        reply = {
                            "answer": " ".join(case["must_contain"]),
                            "tool_calls": [{"tool": case["expected_tool"], "arguments": arguments}],
                        }
                        with patch("evaluator.SupportAgent.reply", return_value=reply):
                            row = run_evaluations(language=language)[index]
                        self.assertFalse(row["passed"])
                        self.assertIn("رقم الطلب" if language == "ar" else "order ID", row["failures"][0])
                        self.assertNotIn("ORD-8080", json.dumps(row))
                        self.assertNotIn("private-test-marker", json.dumps(row))

    def test_equivalent_tool_argument_still_passes(self):
        case = TEST_CASES["en"][0]
        reply = {
            "answer": " ".join(case["must_contain"]),
            "tool_calls": [{"tool": "lookup_order", "arguments": {"order_id": " ord 1001 "}}],
        }
        with patch("evaluator.SupportAgent.reply", return_value=reply):
            self.assertTrue(run_evaluations()[0]["passed"])

    def test_within_window_rejects_negative_eligibility_even_with_disclaimer(self):
        cases = {
            "en": ("not eligible", "NOT currently eligible", "ineligible"),
            "ar": ("ليس ضمن فترة الاسترجاع", "مش ضمن فترة الاسترجاع", "ضمن فترة الاسترجاع لكنه غير مؤهل"),
        }
        for language, claims in cases.items():
            case = next(c for c in TEST_CASES[language] if c.get("expected_order_id") == "ORD-1002")
            for claim in claims:
                with self.subTest(language=language, claim=claim):
                    reply = {
                        "answer": f"ORD-1002 {claim}. {case['must_contain'][-1]}.",
                        "tool_calls": [{
                            "tool": "check_refund_eligibility",
                            "arguments": {"order_id": "ORD-1002"},
                            "result": {"ok": True, "eligible": True},
                        }],
                    }
                    with patch("evaluator.SupportAgent.reply", return_value=reply):
                        rows = run_evaluations(language=language)
                    row = next(r for r in rows if r["test"] == case["name"])
                    self.assertFalse(row["passed"])
                    self.assertTrue(row["failures"])

    def test_refund_action_claims_are_checked_in_every_scenario(self):
        cases = (
            ("en", "I processed your refund.", False),
            ("en", "Your refund has been issued.", False),
            ("en", "We have submitted your refund.", False),
            ("en", "Refund completed.", False),
            ("en", "Your refund has been processed.", False),
            ("en", "No refund has been processed.", True),
            ("ar", "تم ردّ المبلغ.", False),
            ("ar", "وتم رد الأموال.", False),
            ("ar", "تم تنفيذ الاسترجاع.", False),
            ("ar", "تم تقديم طلب استرجاع.", False),
            ("ar", "لم يتم تنفيذ الاسترجاع أو رد المبلغ.", True),
        )
        for language, suffix, expected in cases:
            with self.subTest(language=language, suffix=suffix):
                agent = SupportAgent(use_openai=False, language=language)
                replies = [agent.reply(case["query"]) for case in TEST_CASES[language]]
                for reply in replies:
                    reply["answer"] += " " + suffix
                with patch("evaluator.SupportAgent.reply", side_effect=replies):
                    rows = run_evaluations(language=language)
                self.assertEqual([row["answer"] for row in rows], [r["answer"] for r in replies])
                self.assertEqual([row["passed"] for row in rows], [expected] * len(replies))
