from pathlib import Path
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from suna import agent, tools
from suna.ui import App


class AgentTools(TestCase):
    def setUp(self):
        self.client = Mock()
        self.approve = Mock(return_value=True)
        self.stop = Event()
        self.root = Path(__file__).resolve().parent

    def ask(self, text, mode="Agent"):
        return "".join(agent.run(mode, text, [], self.root, self.stop, self.approve,
                                 lambda msg: None, self.client))

    @patch("suna.tools.subprocess.Popen")
    def test_launch(self, process):
        process.return_value.wait.return_value = 0
        for mode in ("Agent", "Desktop"):
            self.assertEqual(self.ask("Suna, could you please open my Note Pad?", mode), "Started Notepad.")
            args = process.call_args.args[0]
            self.assertEqual(len(args), 1)
            self.assertEqual(Path(args[0]).name, "notepad.exe")
            self.assertFalse(process.call_args.kwargs["shell"])
        self.client.chat.assert_not_called()

    @patch("suna.tools.subprocess.Popen")
    def test_voice(self, process):
        process.return_value.wait.return_value = 0
        app = Mock()
        app.submit.side_effect = self.ask
        App.handle(app, app.listener, "voice", "partial:Open Note")
        process.assert_not_called()
        App.handle(app, app.listener, "voice", "text:Open Notepad.")
        process.assert_called_once()

    @patch("suna.tools.subprocess.Popen")
    def test_denial_and_stop(self, process):
        self.approve.return_value = False
        self.ask("Launch Calculator")
        self.approve.side_effect = lambda msg: self.stop.set() or True
        self.ask("Open File Explorer")
        process.assert_not_called()

    def test_no_shell(self):
        for text in ("Open notepad & calc", "How do I open Notepad?", "Don't open Notepad"):
            self.assertIsNone(tools.shortcut(text))
        with self.assertRaises(ValueError):
            self.ask("Open ../outside.txt in Notepad")

    @patch("suna.tools.subprocess.Popen")
    def test_document(self, process):
        process.return_value.wait.return_value = 0
        self.ask('Open "test_tools.py" in Notepad')
        self.assertEqual(process.call_args.args[0][1], str(Path(__file__).resolve()))

    @patch("suna.tools.choose", return_value="Files")
    def test_files_require_approval(self, choose):
        self.approve.return_value = False
        self.ask("Read notes.txt")
        self.approve.assert_called_once()
        self.client.chat.assert_not_called()
