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
