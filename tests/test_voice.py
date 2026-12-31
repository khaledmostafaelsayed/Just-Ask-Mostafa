import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import MagicMock, patch


class VoiceTests(unittest.TestCase):
    def render(self, language, spoken=None, typed=None, available=True):
        ui = MagicMock()
        ui.selectbox.return_value = language
        ui.radio.side_effect = lambda _, choices, **kw: choices[0]
        ui.button.return_value = ui.checkbox.return_value = False
        ui.chat_input.return_value = typed
        ui.columns.return_value = (MagicMock(), MagicMock())
        ui.session_state = MagicMock()
        ui.session_state.get.return_value = None
        if not available:
            ui.components.v2 = None
        else:
            ui.components.v2.component.return_value.return_value.question = spoken
        with patch.dict(sys.modules, {"streamlit": ui, "dotenv": MagicMock()}), \
                patch.dict(os.environ, {}, clear=True):
            runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))
        return ui

    def test_reviewed_voice_prompt_uses_local_agent(self):
        for language, prompt, expected in (("العربية", "فين الطلب ORD١٠٠١؟", "تم شحنه"),
                                           ("English", "Track ORD1001", "Shipped")):
            with self.subTest(language=language):
                ui = self.render(language, spoken=prompt)
                messages = ui.session_state.messages
                self.assertEqual(len(messages), 3)
                self.assertEqual(messages[1]["content"], prompt)
                self.assertIn(expected, messages[2]["content"])

    def test_text_still_works_without_voice_component(self):
        ui = self.render("English", typed="Track ORD1001", available=False)
        self.assertIn("Shipped", ui.session_state.messages[-1]["content"])

    def test_ignore_invalid_component_input(self):
        for value in ({"invalid": True}, " ", "a" * 351):
            self.assertEqual(len(self.render("English", spoken=value).session_state.messages), 1)
