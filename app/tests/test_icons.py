import http.client
import json
import re
import struct
import threading
import unittest

from app.server import make_server


class HomeScreenIconTests(unittest.TestCase):
    def setUp(self):
        self.server = make_server(port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def fetch(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            self.assertEqual(response.status, 200, path)
            return response.getheader("Content-Type"), response.read()
        finally:
            conn.close()

    def assert_png(self, path, sizes):
        content_type, body = self.fetch(path)
        self.assertEqual(content_type, "image/png")
        self.assertEqual("{}x{}".format(*struct.unpack(">II", body[16:24])), sizes)

    def test_page_links_reach_icons_of_the_declared_size(self):
        page = self.fetch("/")[1].decode("utf-8")
        apple = re.search(r'rel="apple-touch-icon" sizes="(\w+)" href="([^"]+)"', page)
        self.assert_png("/" + apple[2], apple[1])
        content_type, body = self.fetch("/" + re.search(r'rel="manifest" href="([^"]+)"', page)[1])
        self.assertEqual(content_type, "application/manifest+json")
        icons = json.loads(body)["icons"]
        self.assertEqual({icon["purpose"] for icon in icons}, {"any", "maskable"})
        for icon in icons:
            self.assert_png("/" + icon["src"], icon["sizes"])


if __name__ == "__main__":
    unittest.main()
