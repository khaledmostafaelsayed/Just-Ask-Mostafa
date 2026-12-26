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

    def test_compact_id_finds_the_shipped_order_locally(self):
        result = SupportAgent(use_openai=False).reply("Where is order ORD1001?")
        self.assertIn("shipped", result["answer"].lower())
        call = result["tool_calls"][0]
        self.assertEqual(call["tool"], "lookup_order")
        self.assertEqual(call["arguments"]["order_id"], "ORD-1001")
