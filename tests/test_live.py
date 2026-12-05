import os
import unittest

from soltail_atlas.analytics import build_research_study
from soltail_atlas.charts import (
    render_dex_liquidity_svg,
    render_sector_rotation_svg,
    render_survival_funnel_svg,
    render_token_ohlcv_card_svg,
)
from soltail_atlas.config import load_config
from soltail_atlas.providers import AtlasDataProvider


@unittest.skipUnless(os.environ.get("SOLTAIL_ATLAS_LIVE") == "1", "Set SOLTAIL_ATLAS_LIVE=1 to run live network tests")
class TestAtlasLive(unittest.TestCase):
    def test_live_coingecko_and_solana_rpc_study(self):
        cfg = load_config(offline=False)
        inputs = AtlasDataProvider(cfg).fetch_study_inputs(featured_symbol="JUP")
        study = build_research_study(inputs)

        self.assertGreater(study["solana_slot"], 400_000_000)
        self.assertGreater(study["benchmark_sol"]["price_usd"], 0)
        self.assertGreaterEqual(study["summary_kpis"]["tracked_pools"], 15)
        self.assertGreaterEqual(study["hygiene"]["audited_mints"], 8)
        self.assertEqual(len(study["sectors"]), 4)
        self.assertGreaterEqual(len(study["insights"]), 4)
        for fn in (render_sector_rotation_svg, render_dex_liquidity_svg, render_survival_funnel_svg, render_token_ohlcv_card_svg):
            self.assertIn("Data by CoinGecko API", fn(study))


if __name__ == "__main__":
    unittest.main()
