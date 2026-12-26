import unittest
from unittest.mock import patch

from agent import SupportAgent
from tools import check_refund_eligibility


class RefundWindowTests(unittest.TestCase):
    def fixture(self, days, status="Delivered"):
        return patch("tools._load_orders", return_value={
            "ORD-2001": {"status": status, "days_since_delivery": days}
        })

    def test_inclusive_window(self):
        for days, eligible in [(0, True), (30, True), (31, False)]:
            with self.subTest(days=days), self.fixture(days):
                result = check_refund_eligibility("ORD-2001")
                self.assertTrue(result["ok"])
                self.assertIs(result["eligible"], eligible)

    def test_bad_delivery_age_is_never_eligible(self):
        for days in (-1, 30.1, True, None, "unknown", "10"):
            with self.subTest(days=days), self.fixture(days):
                result = check_refund_eligibility("ORD-2001")
                self.assertFalse(result["ok"])
                self.assertFalse(result.get("eligible"))
                self.assertEqual(result["code"], "invalid_delivery_age")

    def test_invalid_record_requests_review_in_each_language(self):
        with self.fixture(-1):
            for language, term in (("en", "support"), ("ar", "خدمة العملاء")):
                with self.subTest(language=language):
                    result = SupportAgent(language=language).reply("Refund ORD-2001")
                    self.assertIn(term, result["answer"].lower())
                    self.assertNotIn("-1", result["answer"])
                    self.assertIn("ORD-2001", result["answer"])

    def test_undelivered_order_needs_no_age(self):
        with self.fixture(None, "Shipped"):
            result = check_refund_eligibility("ORD-2001")
            self.assertTrue(result["ok"])
            self.assertFalse(result["eligible"])
