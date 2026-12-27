import unittest
from unittest.mock import patch
import monitor


class MonitorTest(unittest.TestCase):
    def test_only_private_jellyfin(self):
        host = "sample.example.ts.net"
        key = host + ":443"
        config = {"TCP": {"443": {"HTTPS": True}},
                  "Web": {key: {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8096"}}}}}
        self.assertEqual(monitor.remote_url(host, config), "https://" + host)
        self.assertFalse(monitor.remote_url("different.ts.net", config))
        config["AllowFunnel"] = {key: True}
        self.assertFalse(monitor.remote_url(host, config))
        self.assertFalse(monitor.remote_url(host, {}))

    def test_no_disk_fallback(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(monitor.volume(), (0, 0))


if __name__ == "__main__":
    unittest.main()
