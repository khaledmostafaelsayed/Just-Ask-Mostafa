import unittest

from agent import SupportAgent
from tools import search_faq


class PolicyQuestions(unittest.TestCase):
    def test_general_questions_use_published_policy_without_an_id(self):
        cases = [
            ("en", "What is the refund policy?", "returns", "30 days"),
            ("en", "What is the return window?", "returns", "30 days"),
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

    def test_card_and_payment_questions_reach_the_bilingual_faq(self):
        for language, message in (
            ("en", "Can I use a credit card?"),
            ("en", "Do you take debit cards?"),
            ("ar", "ما هي طرق السداد؟"),
            ("ar", "بتدفعوا ازاي؟"),
            ("ar", "بتدفعوا إزاي؟"),
        ):
            with self.subTest(message=message):
                reply = SupportAgent(language=language).reply(message)
                self.assertEqual([c["tool"] for c in reply["tool_calls"]], ["search_faq"])
                result = reply["tool_calls"][0]["result"]
                self.assertEqual(result["topic"], "payments")
                self.assertEqual(reply["answer"], result["answer_ar" if language == "ar" else "answer"])

    def test_card_inside_an_unrelated_word_does_not_trigger_the_faq(self):
        for message in ("discard", "postcards"):
            with self.subTest(message=message):
                self.assertEqual(SupportAgent().reply(message)["tool_calls"], [])

    def test_personal_requests_still_need_an_id(self):
        for message in ("I want a refund", "Where is my delivery?", "عاوز أسترجع طلبي"):
            with self.subTest(message=message):
                self.assertEqual(SupportAgent().reply(message)["tool_calls"], [])

    def test_personal_orders_need_an_id_even_when_policy_phrases_match(self):
        cases = (
            ("en", "What is the delivery time for my order?", "order ID"),
            ("en", "Is my order within the return window?", "order ID"),
            ("ar", "هل طلبي ضمن فترة الاسترجاع؟", "رقم الطلب"),
            ("ar", "هل طَلَبي لسه في فترة الاسترجاع؟", "رقم الطلب"),
            ("ar", "إيه سياسة الاسترجاع لطلبي؟", "رقم الطلب"),
        )
        for language, message, prompt in cases:
            with self.subTest(message=message):
                reply = SupportAgent(language=language).reply(message)
                self.assertEqual([call["tool"] for call in reply["tool_calls"]], [])
                self.assertIn(prompt, reply["answer"])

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

    def test_shipping_with_an_id_uses_the_order_estimate(self):
        cases = (
            ("en", "When will ORD1001 ship?", "in 2 business days"),
            ("en", "Has ORD-1001 shipped?", "Shipped"),
            ("ar", "إمتى هيتم شحن ORD-١٠٠١؟", "خلال يومي عمل"),
            ("ar", "امتى التوصيل لـ ORD-1001؟", "خلال يومي عمل"),
        )
        for language, message, expected in cases:
            with self.subTest(message=message):
                reply = SupportAgent(language=language).reply(message)
                self.assertEqual([c["tool"] for c in reply["tool_calls"]], ["lookup_order"])
                self.assertIn("ORD-1001", reply["answer"])
                self.assertIn(expected, reply["answer"])

    def test_unknown_order_does_not_receive_a_generic_shipping_estimate(self):
        for language, message, expected in (
            ("en", "When will ORD-9999 ship?", "couldn't find"),
            ("ar", "موعد شحن ORD-٩٩٩٩؟", "لم أتمكن من العثور"),
        ):
            with self.subTest(message=message):
                reply = SupportAgent(language=language).reply(message)
                self.assertIn(expected, reply["answer"])
                self.assertIn("ORD-9999", reply["answer"])
                self.assertEqual([c["tool"] for c in reply["tool_calls"]], ["lookup_order"])

    def test_shipping_terms_preserve_policy_and_return_routing(self):
        for message, tool in (
            ("How long does shipping take?", "search_faq"),
            ("مدة الشحن كام؟", "search_faq"),
            ("What is the membership payment policy for ORD-1001?", "search_faq"),
            ("Can I return the shipment ORD-1002?", "check_refund_eligibility"),
        ):
            with self.subTest(message=message):
                reply = SupportAgent().reply(message)
                self.assertEqual([c["tool"] for c in reply["tool_calls"]], [tool])

    def test_policy_routing_handles_diacritics_spacing_and_punctuation(self):
        cases = (
            ("ar", "ما مُدّة ردّ الأموال؟", "refund_timing", "5 إلى 7"),
            ("ar", "ما سِيَاسَة الاسترجاع؟", "returns", "30 يومًا"),
            ("ar", "ما هي طُرُق الدَّفع؟", "payments", "Apple Pay"),
            ("en", "What is the refund   policy?", "returns", "30 days"),
            ("en", "What is the return-window?", "returns", "30 days"),
        )
        for language, message, topic, fact in cases:
            with self.subTest(message=message):
                reply = SupportAgent(language=language).reply(message)
                self.assertEqual([c["tool"] for c in reply["tool_calls"]], ["search_faq"])
                call = reply["tool_calls"][0]
                self.assertEqual(call["arguments"]["question"], message)
                self.assertEqual(call["result"]["topic"], topic)
                self.assertIn(fact, reply["answer"])

    def test_normalising_intent_preserves_order_id_rules(self):
        agent = SupportAgent(language="ar")
        reply = agent.reply("ممكن أسْتَرْجِع ORD-١٠٠٢؟")
        self.assertEqual([c["tool"] for c in reply["tool_calls"]], ["check_refund_eligibility"])
        self.assertIn("ORD-1002", reply["answer"])
        for message in ("ممكن أسْتَرْجِع ORD--١٠٠٢؟", "ممكن أسْتَرْجِع ORD/1002؟"):
            with self.subTest(message=message):
                reply = agent.reply(message)
                self.assertEqual(reply["tool_calls"], [])
                self.assertIn("رقم الطلب", reply["answer"])
