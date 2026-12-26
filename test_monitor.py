import os
import unittest
from unittest.mock import patch
from monitor import notify

class Notify(unittest.TestCase):
    @patch.dict(os.environ, {"CHECK_TAG":"dummy-test-only"})
    def test_alert(self):
        saved = []
        def api(path, data=None):
            if data is None:
                return saved
            saved.append(data)
            return {"number": len(saved)}
        notify("test", (0, 0), api)
        self.assertFalse(saved)
        for amount in (123456789, 123456789, 123456790):
            notify("test", (0, amount), api)
        self.assertEqual(len(saved), 2)
        self.assertNotIn("123456789", str(saved))
        self.assertIn("@hopthucuahelen-code", saved[0]["body"])

    @patch.dict(os.environ, {"CHECK_TAG": "unit", "DISCORD_WEBHOOK": "https://discord.com/api/webhooks/123/test"})
    @patch("monitor.github_update")
    @patch("monitor.request")
    def test_discord(self, send, update):
        rows = []
        def api(path, data=None):
            if data is None:
                return rows
            rows.append(dict(data, number=1))
            return rows[0]
        send.return_value = {"id": "example"}
        send.side_effect = [TimeoutError(), {"id": "example"}]
        with self.assertRaises(TimeoutError):
            notify("sample", (1,0), api)
        notify("sample", (1,0), api)
        rows[0]["body"] = update.call_args.args[1]
        notify("sample", (1,0), api)
        self.assertEqual(len(rows), 1)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args.args[1]["allowed_mentions"]["parse"], [])
