import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from agent import SupportAgent
from tools import search_faq


class FaqDataTests(unittest.TestCase):
    def test_unavailable_faq_is_distinct_from_no_match_in_both_languages(self):
        entry = {"topic": "shipping", "keywords": ["shipping", "الشحن"], "answer": "fixture-only"}
        fixtures = {
            "missing": None,
            "broken JSON": b"[",
            "invalid encoding": b"\xff",
            "wrong root": b"{}",
            "invalid entry": b"[null]",
            "string keywords": json.dumps([dict(entry, keywords="shipping")]).encode(),
            "invalid keyword": json.dumps([dict(entry, keywords=[None])]).encode(),
            "blank answer": json.dumps([dict(entry, answer=" ")]).encode(),
            "invalid translation": json.dumps([dict(entry, answer_ar=["fixture-only"])]).encode(),
        }
        for name, content in fixtures.items():
            with TemporaryDirectory() as directory, patch("tools.DATA_DIR", Path(directory)):
                if content is not None:
                    (Path(directory) / "faq.json").write_bytes(content)
                for language, question, hint in (
                    ("en", "How long does shipping take?", "FAQ is unavailable"),
                    ("ar", "مدة الشحن كام؟", "الأسئلة الشائعة غير متاحة"),
                ):
                    with self.subTest(fixture=name, language=language):
                        reply = SupportAgent(language=language).reply(question)
                        result = reply["tool_calls"][0]["result"]
                        self.assertFalse(result["ok"])
                        self.assertEqual(result.get("code"), "faq_data_unavailable")
                        self.assertIn(hint, reply["answer"])
                        self.assertNotIn("fixture-only", str(reply))
                        self.assertNotIn(directory, str(reply))

    def test_valid_faq_keeps_translation_fallback_and_no_match(self):
        entry = {"topic": "shipping", "keywords": ["shipping"], "answer": "Sample shipping policy"}
        with patch("tools._load_faq", return_value=[entry]):
            self.assertEqual(search_faq("shipping")["answer_ar"], entry["answer"])
            reply = SupportAgent().reply("What payment methods are accepted?")
            self.assertIn("couldn't find", reply["answer"])
            self.assertNotIn("code", reply["tool_calls"][0]["result"])
