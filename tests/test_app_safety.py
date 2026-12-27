"""Exercise Streamlit callbacks without the UI package, a browser or an API."""
import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import MagicMock, patch


class State(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


class AppSafetyTests(unittest.TestCase):
    def render(self, language, state, prompt=None):
        ui = MagicMock()
        ui.session_state = state
        ui.selectbox.return_value = language
        ui.radio.side_effect = lambda _, choices, **kw: choices[0]
        ui.button.return_value = False
        ui.checkbox.return_value = False
        ui.chat_input.return_value = prompt
        ui.columns.return_value = (MagicMock(), MagicMock())
        with patch.dict(sys.modules, {"streamlit": ui, "dotenv": MagicMock()}), \
                patch.dict(os.environ, {}, clear=True):
            runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))
        return ui

    def test_technical_errors_do_not_enter_chat_history(self):
        for language in ("English", "العربية"):
            with self.subTest(language=language):
                state = State()
                with patch("agent.SupportAgent.reply", side_effect=RuntimeError("private-test-marker")):
                    self.render(language, state, "track")
                self.assertEqual(len(state.messages), 3)
                self.assertNotIn("private-test-marker", state.messages[-1]["content"])

    def test_switching_language_does_not_relabel_or_export_old_scores(self):
        state = State(eval_language="en", eval_results=[{
            "test": "test", "passed": True, "query": "query", "answer": "answer",
            "tools": "none", "failures": [],
        }])
        self.render("العربية", state).download_button.assert_not_called()
        self.render("English", state).download_button.assert_called_once()

    def test_bilingual_title_and_bundled_logo(self):
        for language, name in (("English", "Just Ask Mustafa"), ("العربية", "اسأل مصطفى")):
            with self.subTest(language=language):
                ui = self.render(language, State())
                ui.title.assert_called_once_with(name)
                logo = Path(ui.image.call_args.args[0])
                self.assertTrue(logo.is_file())
                self.assertEqual(logo.name, "mustafa.png")
                self.assertEqual(ui.set_page_config.call_args.kwargs["page_icon"], str(logo))
