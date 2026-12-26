import socket
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from guard import check_tcp, is_quiet_hour, observe, probe, save


class GuardTests(unittest.TestCase):
    def test_one_alert_per_incident(self):
        state = {}
        events = []
        for ok in [False, False, False, True, True]:
            state, event = observe(state, ok)
            events.append(event)
        self.assertEqual(events, [None, "down", None, "recovered", None])

    def test_delayed_alert(self):
        state, event = observe({}, False, 1, quiet=True)
        self.assertIsNone(event)
        self.assertEqual(observe(state, False, 1)[1], "down")

    def test_overnight_window(self):
        for hour, expected in [(22, False), (23, True), (7, True), (8, False)]:
            stamp = datetime(2025, 1, 2, hour).timestamp()
            self.assertEqual(is_quiet_hour(stamp, [23, 8]), expected)

    def test_bounded_repairs(self):
        attempts = []
        self.assertEqual(probe(lambda: (False, "offline"), lambda: attempts.append(1))[2], 2)
        self.assertEqual(len(attempts), 2)

    def test_local_probe(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            self.assertTrue(check_tcp(server.getsockname()[1])[0])

    def test_state_replacement(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            save(path, {"a": 1})
            save(path, {})
            self.assertEqual(path.read_text(), "{}")
