import unittest
from soltail_atlas.analytics import build_research_study, classify_hhi, compute_hhi, fmt_pct, fmt_usd
from soltail_atlas.providers import build_offline_inputs


class TestAtlasAnalytics(unittest.TestCase):
    def test_hhi_math_and_classification(self):
        self.assertEqual(compute_hhi([100.0]), 10000.0)
        self.assertEqual(compute_hhi([50.0, 50.0]), 5000.0)
        self.assertEqual(compute_hhi([25.0, 25.0, 25.0, 25.0]), 2500.0)
        self.assertEqual(classify_hhi(5200.0)[1], "[HIGH]")
        self.assertEqual(classify_hhi(3100.0)[1], "[WARN]")
        self.assertEqual(classify_hhi(1800.0)[1], "[OK]")

    def test_research_study_outputs_complete_insights_and_cohorts(self):
        inputs = build_offline_inputs("JUP")
        study = build_research_study(inputs)

        self.assertEqual(study["mode"], "offline-fixture")
        self.assertEqual(study["solana_slot"], 477_850_102)
        self.assertEqual(len(study["sectors"]), 4)
        self.assertEqual(study["sectors"][0]["sector"], "DePIN & AI")
        self.assertGreater(study["sectors"][0]["alpha_vs_sol_7d_pct"], 0)
        self.assertGreater(study["summary_kpis"]["dex_hhi"], 2000)
        self.assertEqual(len(study["survival_cohorts"]), 4)
        self.assertEqual(study["hygiene"]["audited_mints"], 8)
        self.assertEqual(study["hygiene"]["fully_clean_count"], 6)
        self.assertEqual(len(study["insights"]), 4)
        self.assertEqual(len(study["dataset_sha256"]), 64)
        self.assertIn("Data by CoinGecko API", study["attribution"])

    def test_formatters(self):
        self.assertEqual(fmt_usd(4_820_000), "$4.82M")
        self.assertEqual(fmt_usd(0.1736), "$0.1736")
        self.assertEqual(fmt_pct(5.5), "+5.50%")
        self.assertEqual(fmt_pct(-12.4), "-12.40%")


if __name__ == "__main__":
    unittest.main()
