import unittest

from agent import SupportAgent
from tools import search_faq


class PolicyQuestions(unittest.TestCase):
    def test_general_questions_use_published_policy_without_an_id(self):
        cases = [
            ("en", "What is the refund policy?", "returns", "30 days"),
            ("en", "How long does a refund take?", "refund_timing", "5–7"),
            ("en", "What is the delivery time?", "shipping", "3–5"),
            ("ar", "ما سياسة الاسترجاع؟", "returns", "30 يومًا"),
            ("ar", "ما مدة رد الأموال؟", "refund_timing", "5 إلى 7"),
            ("ar", "ما مُدّة التوصيل؟", "shipping", "3 إلى 5"),
        ]
        for language, message, topic, fact in cases:
            with self.subTest(message=message):
                result = SupportAgent(language=language).reply(message)
                self.assertIn(fact, result["answer"])
                self.assertEqual([c["tool"] for c in result["tool_calls"]], ["search_faq"])
                self.assertEqual(result["tool_calls"][0]["result"]["topic"], topic)

    def test_personal_requests_still_need_an_id(self):
        for message in ("I want a refund", "Where is my delivery?", "عاوز أسترجع طلبي"):
            with self.subTest(message=message):
                self.assertEqual(SupportAgent().reply(message)["tool_calls"], [])

    def test_keywords_do_not_match_inside_unrelated_words(self):
        for message in ("membership", "discard", "payroll", "معلومات عن المشحنات"):
            with self.subTest(message=message):
                self.assertFalse(search_faq(message)["ok"])

    def test_undecidable_topic_does_not_default_to_first_entry(self):
        self.assertFalse(search_faq("shipping or payment")["ok"])

    def test_single_order_still_uses_order_data(self):
        reply = SupportAgent().reply("Check the refund policy for ORD-1003")
        self.assertIn("45 days", reply["answer"])
        self.assertEqual(reply["tool_calls"][0]["tool"], "check_refund_eligibility")
