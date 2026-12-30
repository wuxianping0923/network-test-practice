import tempfile
import unittest
from pathlib import Path

from review import ROOT, metrics, read_samples


class ReviewTests(unittest.TestCase):
    def test_december_record(self):
        groups = read_samples(ROOT / "wifi-samples.csv")
        self.assertEqual([metrics(v)["p95"] for v in groups.values()], [26, 18, 7, 9, 8, 10])
        samples = [v for values in groups.values() for v in values]
        self.assertEqual(metrics(samples)["avg"], 6.125)
        self.assertEqual(metrics(samples)["p95"], 14)
        self.assertEqual(sum(v > 20 for v in samples), 13)

    def test_all_timeout(self):
        result = metrics([None] * 100)
        self.assertIsNone(result["p95"])
        self.assertEqual(result["loss"], 100)

    def test_zero_and_timeout(self):
        result = metrics([0, 8, None, None])
        self.assertEqual(result["avg"], 4)
        self.assertEqual(result["loss"], 50)

    def test_invalid_capture(self):
        original = (ROOT / "wifi-samples.csv").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "capture.csv"
            for invalid in [original.replace("A1,2,", "A1,1,"), original.replace("Success,11", "TimedOut,11"),
                            original.replace("Success,11", "Success,-1"), original.rsplit("B3,100,", 1)[0]]:
                source.write_text(invalid, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_samples(source)
