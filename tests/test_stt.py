import os
import unittest
from unittest.mock import Mock, patch

from suna import voice
from suna.ui import App


class SpeechTests(unittest.TestCase):
    def test_protocol(self):
        events = [
            {"type": "partial", "open": [{"text": "hello"}], "tail": [{"text": "world"}]},
            {"type": "eou", "p": 0.9},
            {"type": "commit", "words": [{"text": "សួស្តី\ntext:again"}]},
        ]
        self.assertEqual(list(voice.messages(events)), ["partial:hello world", "text:សួស្តី text:again"])

    def test_partial_never_submits(self):
        app = Mock()
        App.handle(app, app.listener, "voice", "ready:TinyASR km")
        App.handle(app, app.listener, "voice", "partial:សួស្តី")
        app.submit.assert_not_called()
        App.handle(app, app.listener, "voice", "text:សួស្តី")
        app.submit.assert_called_once_with("សួស្តី")

    @patch.dict(os.environ, SUNA_STT="auto", SUNA_LANGUAGE="en")
    def test_preference(self):
        with patch.object(voice, "TinyASR") as lib, patch.object(voice, "stream") as stream:
            voice.main()
            stream.assert_called_once_with(lib.return_value, "en")
            lib.return_value.close.assert_called_once()

    @patch.dict(os.environ, SUNA_STT="auto", SUNA_LANGUAGE="en")
    def test_fallback(self):
        with patch.object(voice, "TinyASR", side_effect=OSError), patch.object(voice, "whisper") as fallback:
            voice.main()
            fallback.assert_called_once()
            os.environ["SUNA_LANGUAGE"] = "km"
            with self.assertRaises(RuntimeError):
                voice.main()
            fallback.assert_called_once()

    @patch.dict(os.environ, SUNA_STT="tinyasr", SUNA_LANGUAGE="en")
    def test_strict(self):
        with patch.object(voice, "TinyASR", side_effect=OSError), self.assertRaises(RuntimeError):
            voice.main()
