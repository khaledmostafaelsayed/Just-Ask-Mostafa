import unittest

from agent import SupportAgent, _normalise_order_id


class OrderIdFormatTests(unittest.TestCase):
    def test_supported_formats_produce_the_same_fixture_key(self):
        for value in ("ORD-1001", "ORD 1001", "ORD1001", "ord-1001", "ORD١٠٠١", "ord ۱۰۰۱"):
            with self.subTest(value=value):
                self.assertEqual(_normalise_order_id(value), "ORD-1001")

    def test_incomplete_or_embedded_ids_are_rejected(self):
        for value in ("ORD-123", "ORD10010", "XORD-1001", "ORD1001A", "ORD--1001", "ORD-１００１"):
            with self.subTest(value=value):
                self.assertIsNone(_normalise_order_id(value))

    def test_numeric_suffix_is_not_part_of_a_valid_order_reference(self):
        for value in ("ORD-1002-1", "ORD1001/02", "ord ١٠٠٢-٣", "ORD-۱۰۰۱/۲"):
            with self.subTest(value=value):
                self.assertIsNone(_normalise_order_id(value))

    def test_punctuation_and_explicit_order_lists_still_work(self):
        self.assertEqual(_normalise_order_id("ORD-1001 - where is it?"), "ORD-1001")
        result = SupportAgent().reply("Track ORD-1001/ORD-1002")
        self.assertEqual(result["tool_calls"], [])
        self.assertIn("one order ID", result["answer"])

    def test_compact_id_finds_the_shipped_order_locally(self):
        result = SupportAgent(use_openai=False).reply("Where is order ORD1001?")
        self.assertIn("shipped", result["answer"].lower())
        call = result["tool_calls"][0]
        self.assertEqual(call["tool"], "lookup_order")
        self.assertEqual(call["arguments"]["order_id"], "ORD-1001")

    def test_distinct_ids_require_clarification_before_any_tool_call(self):
        cases = (
            ("en", "Track ORD1001 and ORD-1002", "one order ID"),
            ("ar", "هل أقدر أسترجع الطلب ORD ١٠٠٢ أو ord-۱۰۰۳؟", "رقم طلب واحد"),
            ("en", "ORD-9999, ORD-1001", "one order ID"),
        )
        for language, message, prompt in cases:
            with self.subTest(message=message):
                result = SupportAgent(language=language).reply(message)
                self.assertEqual(result["tool_calls"], [])
                self.assertIn(prompt, result["answer"])

    def test_repeated_formats_of_one_id_still_use_one_lookup(self):
        result = SupportAgent().reply("Track ORD1001 (ord-١٠٠١) or ORD ۱۰۰۱")
        self.assertIn("shipped", result["answer"].lower())
        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["arguments"]["order_id"], "ORD-1001")

    def test_attached_arabic_conjunction_does_not_hide_a_second_order(self):
        for message in (
            "تتبع ORD-1001 وORD-١٠٠٢",
            "هل أقدر أرجع ORD-١٠٠٢ أوord۱۰۰۳؟",
            "أسترجع ORD1002 اوORD 1003؟",
        ):
            with self.subTest(message=message):
                result = SupportAgent(language="ar").reply(message)
                self.assertEqual([call["tool"] for call in result["tool_calls"]], [])
                self.assertIn("رقم طلب واحد", result["answer"])

    def test_arabic_conjunction_requires_a_word_boundary(self):
        self.assertEqual(_normalise_order_id("وORD١٠٠١"), "ORD-1001")
        self.assertEqual(_normalise_order_id("ORD1001 وORD-۱۰۰۱"), "ORD-1001")
        for value in ("هوORD1001", "XوORD1001", "وORD10010", "وORD-1001A"):
            with self.subTest(value=value):
                self.assertIsNone(_normalise_order_id(value))

    def test_malformed_ids_prompt_for_correction_before_any_tool_call(self):
        cases = (
            ("en", "Refund ORD-1002 or ORD-?", "order ID"),
            ("ar", "تتبع ORD-١٠٠١ وORD؟", "رقم الطلب"),
            ("en", "When will ORD- ship?", "order ID"),
            ("ar", "موعد الشحن للطلب ORD-؟", "رقم الطلب"),
            ("en", "Refund ORD1002 or ORD–1003?", "order ID"),
            ("ar", "تتبع ORD-١٠٠١ أو ORD\u202f١٠٠٢", "رقم الطلب"),
            ("en", "Track ORD1001 or ORD_1002", "order ID"),
            ("en", "Refund ORD-1002-1", "order ID"),
            ("ar", "تتبع ORD-١٠٠١/٢", "رقم الطلب"),
            ("en", "Track ORD-1001 or ORD-1001/02", "order ID"),
            ("en", "When will ORD--1001 ship?", "order ID"),
            ("en", "Shipping for ord10010?", "order ID"),
            ("en", "What is the delivery time for ORD-123?", "order ID"),
            ("ar", "موعد شحن ORD/١٠٠١؟", "رقم الطلب"),
            ("ar", "توصيل ORD-۱۰۰۱X؟", "رقم الطلب"),
            ("en", "Refund ORD-1002 or ORD-100?", "order ID"),
            ("ar", "تتبع ORD-١٠٠١ وORD--١٠٠٢", "رقم الطلب"),
        )
        for language, message, prompt in cases:
            with self.subTest(message=message):
                result = SupportAgent(language=language).reply(message)
                self.assertEqual([call["tool"] for call in result["tool_calls"]], [])
                self.assertIn(prompt, result["answer"])
                self.assertIn("ORD-1001", result["answer"])
