import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from soltail_atlas.analytics import build_research_study
from soltail_atlas.charts import (
    render_dex_liquidity_svg,
    render_sector_rotation_svg,
    render_survival_funnel_svg,
    render_token_ohlcv_card_svg,
)
from soltail_atlas.providers import build_offline_inputs
from soltail_atlas.publisher import compose_markdown_story, compose_x_thread, publish_edition


class TestChartsAndPublisher(unittest.TestCase):
    def setUp(self):
        self.study = build_research_study(build_offline_inputs("JUP"))

    def test_all_four_svgs_are_valid_xml_with_coingecko_attribution(self):
        for fn in (
            render_sector_rotation_svg,
            render_dex_liquidity_svg,
            render_survival_funnel_svg,
            render_token_ohlcv_card_svg,
        ):
            svg = fn(self.study)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn("Data by CoinGecko API", svg)
            self.assertIn("Solana Slot", svg)

    def test_x_thread_posts_respect_280_char_limit(self):
        posts = compose_x_thread(self.study)
        self.assertEqual(len(posts), 6)
        for p in posts:
            self.assertLessEqual(len(p), 280)
        self.assertTrue(any("CoinGecko API" in p or "@coingecko_api" in p for p in posts))

    def test_publish_edition_creates_complete_static_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            written = publish_edition(self.study, Path(tmp))
            self.assertEqual(len(written), 8)
            for p_str in written.values():
                p = Path(p_str)
                self.assertTrue(p.exists())
                self.assertGreater(p.stat().st_size, 200)
            html = Path(written["newsletter_html"]).read_text(encoding="utf-8")
            self.assertIn("Data by CoinGecko API", html)
            md = compose_markdown_story(self.study)
            self.assertIn("## 1. Sector Narrative Rotation", md)
            parsed = json.loads(Path(written["data_json"]).read_text(encoding="utf-8"))
            self.assertEqual(parsed["dataset_sha256"], self.study["dataset_sha256"])


if __name__ == "__main__":
    unittest.main()
