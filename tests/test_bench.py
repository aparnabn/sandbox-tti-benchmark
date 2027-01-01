import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples"))

from tti_bench.stats import compute_stats, composite_score, metric_score, percentile


class StatsTests(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 50), 3)
        self.assertAlmostEqual(percentile([0, 10], 95), 9.5)
        self.assertTrue(math.isnan(percentile([], 50)))

    def test_stats_trim(self):
        stats = compute_stats([1, 2, 3, 4, 100], trim_percent=20)
        self.assertEqual(stats["max"], 4)

    def test_score_bounds(self):
        self.assertEqual(metric_score(100), 100.0)
        self.assertEqual(metric_score(60000), 0.0)
        self.assertEqual(composite_score({"n": 0}, 1.0), 0.0)


class EndToEndAgainstMock(unittest.TestCase):
    def test_burst_against_mock(self):
        import mock_server

        server = mock_server.serve(0)
        port = server.server_address[1]
        os.environ.update({"TARGET_BASE_URL": f"http://127.0.0.1:{port}", "TARGET_API_KEY": "dummy-key-1234", "BENCH_FIRST_COMMAND": "node -v"})
        from tti_bench import bench
        from tti_bench.config import load_config

        cfg = load_config()
        cfg.results_dir = os.path.join("/tmp", "tti-test-results")
        report = bench.run(cfg, sequential=2, bursts=[5])
        server.shutdown()
        self.assertEqual(report["runs"][0]["success_rate"], 1.0)
        self.assertEqual(report["runs"][1]["success_rate"], 1.0)
        self.assertEqual(report["cleanup"]["owned"], report["cleanup"]["removed"])


if __name__ == "__main__":
    unittest.main()
