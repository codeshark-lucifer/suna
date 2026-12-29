import json
import shutil
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from suna import agent, files
from suna.history import History


class Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).parent.resolve() / uuid4().hex
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.stop = Event()
        self.client = Mock()
        self.approve = Mock(return_value=True)
        self.write = dict(action="write", path="note.txt", content="Hello")

    def run_files(self, *actions):
        self.client.chat.side_effect = [
            SimpleNamespace(message=SimpleNamespace(content=json.dumps(a))) for a in actions]
        return "".join(agent.run("Files", "test", [], self.root, self.stop,
                                 self.approve, lambda msg: None, self.client))

    def test_paths(self):
        for name in ("../outside", "C:/file", r"\\host\file", "file:stream", "/root"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                files.resolve(self.root, name)

    def test_write_and_read(self):
        self.assertIn("Saved", self.run_files(self.write))
        self.assertIn("Hello", self.approve.call_args.args[0])
        answer = self.run_files(dict(action="read", path="/note.txt"),
                                dict(action="done", content="ok"))
        self.assertEqual(answer, "ok")
        self.assertIn("Hello", self.client.chat.call_args.kwargs["messages"][-1]["content"])

    def test_denied(self):
        self.approve.return_value = False
        with self.assertRaises(PermissionError):
            self.run_files(self.write)
        self.assertFalse((self.root / "note.txt").exists())

    def test_cancel_during_review(self):
        self.approve.side_effect = lambda text: self.stop.set() or True
        with self.assertRaises(PermissionError):
            self.run_files(self.write)
        self.assertFalse((self.root / "note.txt").exists())

    def test_changed_file(self):
        path = self.root / "note.txt"
        path.write_text("first")
        self.approve.side_effect = lambda text: path.write_text("second")
        with self.assertRaises(ValueError):
            self.run_files(self.write)
        self.assertEqual(path.read_text(), "second")

    def test_repeat(self):
        self.assertIn("repeated", self.run_files(*[dict(action="list", path=".")] * 2))

    def test_history(self):
        history = History(self.root)
        self.addCleanup(history.db.close)
        for i in range(12):
            history.save("Chat", str(i), "answer")
        self.assertEqual(history.recent("Chat")[0]["content"], "2")
        self.assertEqual(history.recent("Files"), [])
        history.clear("Chat")
        self.assertEqual(history.recent("Chat"), [])

    def test_chat_stream(self):
        self.client.chat.return_value = (SimpleNamespace(message=SimpleNamespace(content=x))
                                         for x in ("Hi", "!"))
        result = agent.run("Chat", "hello", [], self.root, self.stop,
                           self.approve, print, self.client)
        self.assertEqual("".join(result), "Hi!")
        self.approve.assert_not_called()

    def test_desktop_without_permission(self):
        from suna import desktop
        from unittest.mock import patch
        with patch.object(desktop, "screenshot") as capture, self.assertRaises(PermissionError):
            list(desktop.run(self.client, "test", "goal", self.stop, lambda msg: False, print))
        capture.assert_not_called()

    def test_invalid_actions(self):
        from suna import desktop
        for action in (dict(action="click"), dict(action="click", x=1001, y=0),
                       dict(action="scroll", amount=20), dict(action="unknown")):
            with self.assertRaises(ValueError):
                desktop.execute(action)
