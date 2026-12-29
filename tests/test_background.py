from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from suna import agent
from suna.background import Pointer


class BackgroundTests(TestCase):
    def setUp(self):
        self.window = {"title": "Test", "pid": 10, "hwnd": 12}
        self.pointer = Pointer(self.window)
        self.field = dict(label="Search", kind="Edit", method="type", id="3")
        self.button = dict(label="Go", kind="Button", method="click", id="4")
        self.stop = Event()
        self.ask = Mock(return_value=True)
        patcher = patch("suna.background.bridge", return_value=[self.field, self.button])
        self.bridge = patcher.start()
        self.addCleanup(patcher.stop)

    def run_command(self, command, policy="Ask every time"):
        return "".join(agent.run("Background", command, [], None, self.stop, self.ask, Mock(),
                                 preferences={"actions": policy}, pointer=self.pointer))

    def test_independent_pointer(self):
        self.run_command("List controls")
        self.run_command("Move to #2")
        self.ask.assert_not_called()
        self.run_command("Click")
        self.bridge.assert_called_with(self.window, self.stop, self.button, "")

    def test_typing(self):
        self.run_command('Type "Hi សួស្តី" into Search')
        self.ask.assert_called_once()
        self.bridge.assert_called_with(self.window, self.stop, self.field, "Hi សួស្តី")

    def test_denied(self):
        self.ask.return_value = False
        self.run_command("Click Go")
        self.bridge.assert_called_once_with(self.window, self.stop)

    def test_block_before_inspection(self):
        with self.assertRaises(PermissionError):
            self.run_command("Click Go", "Block")
        self.bridge.assert_not_called()

    def test_stale_target(self):
        self.run_command("Point to Go")
        self.bridge.return_value = [self.field]
        with self.assertRaises(RuntimeError):
            self.run_command("Click")
        self.ask.assert_not_called()

    def test_ambiguous_control(self):
        self.bridge.return_value = [self.button, dict(self.button, id="5")]
        with self.assertRaises(ValueError):
            self.run_command("Click Go")
        self.ask.assert_not_called()
