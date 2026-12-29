from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image
from suna import agent, screen, tools


class ScreenTests(TestCase):
    def test_clock_without_model(self):
        client = Mock()
        for question in ("What time is it?", "Current time", "What day is it?",
                         "What's the date today?", "Suna, tell me the time.", "ម៉ោងប៉ុន្មាន"):
            answer = "".join(agent.run("Agent", question, [], None, Event(), None, print, client))
            self.assertRegex(answer, r"\d\d:\d\d:\d\d .M \(UTC[+-]")
        client.chat.assert_not_called()
        self.assertFalse(tools.clock_request("What time is it in Paris?"))
        self.assertFalse(tools.clock_request("What is time complexity?"))

    def test_changes_and_close(self):
        red = Image.new("RGB", (120, 60), "red")
        blue = Image.new("RGB", red.size, "blue")
        feed = screen.Feed(Mock(side_effect=[red, red.copy(), blue, blue])).start()
        self.addCleanup(feed.close)
        frames = feed.fresh(Event(), True)
        if len(frames) == 1:
            frames = feed.fresh(Event(), True)
        self.assertEqual(frames, [red, blue])
        feed.close()
        self.assertIsNone(feed.latest)
        self.assertIsNone(feed.previous)
        with self.assertRaises(RuntimeError):
            feed.fresh(Event())

    def test_screen_only_never_executes(self):
        client = Mock()
        client.chat.return_value = (SimpleNamespace(message=SimpleNamespace(content=x)) for x in ["OK"])
        feed = screen.Feed(lambda: Image.new("RGB", (120, 60))).start()
        self.addCleanup(feed.close)
        approve = Mock()
        text = "".join(agent.run("Agent", "Open Notepad", [], None, Event(), approve,
                                 Mock(), client, feed=feed, screen_only=True))
        self.assertEqual(text, "OK")
        approve.assert_not_called()
        images = client.chat.call_args.kwargs["messages"][-1]["images"]
        self.assertTrue(images[0].startswith(b"\x89PNG"))

    def test_no_sharing(self):
        client = Mock()
        text = "".join(agent.run("Agent", "What's on my screen?", [], None, Event(),
                                 None, Mock(), client))
        self.assertIn("Share screen", text)
        client.chat.assert_not_called()

    def test_focus_and_stale_target(self):
        before = Image.new("RGB", (800, 600), "black")
        after = before.copy()
        after.paste("white", (400, 300, 800, 600))
        self.assertTrue(screen.click_changed(before, after, {"x": 800, "y": 800}))
        self.assertFalse(screen.click_changed(before, after, {"x": 100, "y": 100}))
        self.assertEqual(screen.region(after, (1, 1)).getextrema(), ((255, 255),) * 3)
        self.assertEqual(screen.region(after, None).size, (800, 600))
