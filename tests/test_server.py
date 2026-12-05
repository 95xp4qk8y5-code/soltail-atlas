import json
import threading
import unittest
import urllib.request

from soltail_atlas.config import AtlasConfig
from soltail_atlas.server import create_atlas_server


class TestAtlasServer(unittest.TestCase):
    def setUp(self):
        self.srv = create_atlas_server(AtlasConfig(host="127.0.0.1", port=0, offline=True))
        self.port = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(timeout=3)

    def test_studio_api_and_svg_embed_routes(self):
        with urllib.request.urlopen(f"{self.base}/api/health") as r:
            self.assertEqual(r.status, 200)
            h = json.loads(r.read().decode())
            self.assertTrue(h["ok"])
            self.assertIn("CoinGecko API", h["attribution"])

        with urllib.request.urlopen(f"{self.base}/") as r:
            html = r.read().decode()
            self.assertIn("SolTail Atlas", html)
            self.assertIn("Data by CoinGecko API", html)

        for ep in (
            "/embed/sector-rotation.svg",
            "/embed/dex-liquidity.svg",
            "/embed/survival-funnel.svg",
            "/embed/token-card.svg?token=JUP",
        ):
            with urllib.request.urlopen(f"{self.base}{ep}") as r:
                self.assertEqual(r.status, 200)
                self.assertIn("image/svg+xml", r.headers.get("Content-Type", ""))
                body = r.read().decode()
                self.assertIn("<svg", body)
                self.assertIn("Data by CoinGecko API", body)

        with urllib.request.urlopen(f"{self.base}/api/study") as r:
            data = json.loads(r.read().decode())
            self.assertEqual(len(data["sectors"]), 4)
            self.assertGreater(data["summary_kpis"]["tracked_pools"], 0)


if __name__ == "__main__":
    unittest.main()
