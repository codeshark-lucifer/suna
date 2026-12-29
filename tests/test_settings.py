import json
from pathlib import Path
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from suna import agent, settings


class SettingsTests(TestCase):
    def setUp(self):
        self.stop = Event()
        self.ask = Mock(return_value=True)
        self.client = Mock()
        self.root = Path(__file__).parent.resolve()
        self.path = self.root / (uuid4().hex + ".json")
        self.addCleanup(self.path.unlink, missing_ok=True)

    def run_request(self, mode, goal, **values):
        return "".join(agent.run(mode, goal, [], self.root, self.stop, self.ask,
                                 Mock(), client=self.client, preferences=values))

    def test_roundtrip_and_invalid_preferences(self):
        self.assertFalse(settings.load(self.path)["speak"])
        values = dict(settings.DEFAULTS, apps="Always allow", actions="Block", language="km")
        settings.save(values, self.path)
        self.assertEqual(settings.load(self.path), values)
        self.path.write_text('{"apps":true,"capture":"yes"}')
        self.assertEqual(settings.load(self.path), settings.DEFAULTS)
        self.path.write_text("{")
        self.assertEqual(settings.load(self.path), settings.DEFAULTS)

    @patch("suna.tools.subprocess.Popen")
    def test_launch_policies(self, process):
        process.return_value.wait.return_value = 0
        self.run_request("Agent", "Open Notepad", apps="Always allow")
        self.ask.assert_not_called()
        with self.assertRaises(PermissionError):
            self.run_request("Desktop", "Open Notepad", apps="Block")
        process.assert_called_once()
        self.run_request("Agent", "Open Notepad")
        self.ask.assert_called_once()

    def test_file_boundaries(self):
        with self.assertRaises(PermissionError):
            self.run_request("Files", "List files", workspace="Block")
        self.client.chat.assert_not_called()
        self.client.chat.return_value.message.content = json.dumps(
            dict(action="write", path=self.path.name, content="testing"))
        with self.assertRaises(PermissionError):
            self.run_request("Files", "Write", workspace="Always allow", write="Block")
        self.assertFalse(self.path.exists())
        self.ask.assert_not_called()

    @patch("suna.desktop.screenshot")
    def test_capture_blocked(self, capture):
        with self.assertRaises(PermissionError):
            self.run_request("Desktop", "Click", capture="Block", actions="Always allow")
        capture.assert_not_called()

    def test_stopped(self):
        self.stop.set()
        self.assertFalse(settings.allowed({"apps": "Always allow"}, "apps", "", self.ask, self.stop))
