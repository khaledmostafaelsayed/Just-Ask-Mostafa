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
