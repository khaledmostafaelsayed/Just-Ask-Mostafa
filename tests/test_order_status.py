from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agent import SupportAgent
from tools import check_refund_eligibility, lookup_order


class OrderStatusTests(unittest.TestCase):
    def test_invalid_record_never_establishes_status_or_eligibility(self):
        for record in (None, [], {}, {"days_since_delivery": 5}, {"status": None},
                       {"status": 42}, {"status": "  "}):
            with self.subTest(record=record), patch("tools._load_orders", return_value={"ORD-2001": record}):
                for tool in (lookup_order, check_refund_eligibility):
                    result = tool("ORD-2001")
                    self.assertFalse(result["ok"])
                    self.assertEqual(result.get("code"), "invalid_order_status")
                    self.assertNotIn("status", result)
                    self.assertNotIn("eligible", result)

    def test_tracking_bare_ids_and_refunds_request_review_in_both_languages(self):
        cases = (
            ("en", "support", ("Track ORD-2001", "ORD2001", "Refund ORD-2001")),
            ("ar", "خدمة العملاء", ("تتبع الطلب ORD-2001", "ORD٢٠٠١", "أسترجع ORD-2001؟")),
        )
        with patch("tools._load_orders", return_value={"ORD-2001": {"status": None}}):
            for language, guidance, messages in cases:
                for message in messages:
                    with self.subTest(language=language, message=message):
                        reply = SupportAgent(language=language).reply(message)
                        self.assertIn(guidance, reply["answer"])
                        self.assertIn("ORD-2001", reply["answer"])
                        self.assertEqual(len(reply["tool_calls"]), 1)
                        self.assertEqual(reply["tool_calls"][0]["result"]["code"], "invalid_order_status")

    def test_unavailable_order_data_is_not_reported_as_an_unknown_order(self):
        cases = (
            ("en", "Track ORD1001", "order data is unavailable"),
            ("ar", "أسترجع ORD-١٠٠٢؟", "بيانات الطلبات غير متاحة"),
        )
        for content in (None, b"not-json", b"\xff", b"null", b'["fixture-only"]'):
            with TemporaryDirectory() as directory, patch("tools.DATA_DIR", Path(directory)):
                if content is not None:
                    (Path(directory) / "orders.json").write_bytes(content)
                for language, message, hint in cases:
                    with self.subTest(content=content, language=language):
                        reply = SupportAgent(language=language).reply(message)
                        self.assertIn(hint, reply["answer"])
                        result = reply["tool_calls"][0]["result"]
                        self.assertFalse(result["ok"])
                        self.assertEqual(result["code"], "order_data_unavailable")
                        self.assertNotIn("eligible", result)
                        self.assertNotIn(directory, str(reply))
                        self.assertNotIn("fixture-only", str(reply))

    def test_unknown_order_still_prompts_for_a_corrected_id(self):
        with patch("tools._load_orders", return_value={}):
            for language, hint in (("en", "check the ID"), ("ar", "راجع الرقم")):
                with self.subTest(language=language):
                    reply = SupportAgent(language=language).reply("Refund ORD-2001")
                    self.assertIn(hint, reply["answer"])

    def test_padding_does_not_change_a_delivered_orders_eligibility(self):
        record = {"status": " Delivered ", "days_since_delivery": 5}
        with patch("tools._load_orders", return_value={"ORD-2001": record}):
            self.assertTrue(check_refund_eligibility("ORD-2001")["eligible"])

    def test_invalid_estimate_keeps_status_without_exposing_fixture_data(self):
        cases = (
            ("en", "Track ORD2001", "Shipped", "No estimated delivery"),
            ("ar", "تتبع الطلب ORD-٢٠٠١", "تم شحنه", "لا يوجد موعد تسليم تقديري"),
        )
        for estimate in (None, "", "   ", True, 2, ["fixture-only"], {"note": "fixture-only"}):
            record = {"status": "Shipped", "estimated_delivery": estimate}
            with patch("tools._load_orders", return_value={"ORD-2001": record}):
                for language, message, status, unavailable in cases:
                    with self.subTest(language=language, estimate=estimate):
                        reply = SupportAgent(language=language).reply(message)
                        self.assertIn(status, reply["answer"])
                        self.assertIn(unavailable, reply["answer"])
                        self.assertIsNone(reply["tool_calls"][0]["result"]["estimated_delivery"])
                        self.assertNotIn("fixture-only", str(reply))

    def test_padded_estimate_still_uses_arabic_translation(self):
        record = {"status": "Shipped", "estimated_delivery": "  in 2 business days  "}
        with patch("tools._load_orders", return_value={"ORD-2001": record}):
            reply = SupportAgent(language="ar").reply("فين الطلب ORD2001؟")
            self.assertIn("خلال يومي عمل", reply["answer"])
            self.assertEqual(lookup_order("ORD-2001")["estimated_delivery"], "in 2 business days")
