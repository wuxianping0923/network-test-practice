import unittest

from novelty import analyze, features, score_round
from review import ROOT, read_samples


class NoveltyTests(unittest.TestCase):
    def test_no_crossing_loss(self):
        self.assertEqual(features([0, 2, None, 80, 4]), {2: (2, 2), 5: (4, 0)})

    def test_short_reference(self):
        self.assertIsNone(score_round([3, 90], [(3, 0)] * 99)["cutoff"])

    def test_injected_spike(self):
        result = score_round([4, 4, 50, 4], [(4, 0)] * 100)
        self.assertEqual(result["cutoff"], 0)
        self.assertEqual([e["probe"] for e in result["events"]], [3])

    def test_self_exclusion(self):
        reference = [(0, 0)] * 90 + [(9, 0)] * 10
        self.assertEqual(score_round([4, 4], reference)["cutoff"], 9)

    def test_held_out_round(self):
        groups = {i: [4] * 100 for i in range(6)}
        groups[0] = [40] * 100
        result = analyze(groups)[0]
        self.assertEqual(result["reference"], 495)
        self.assertEqual(len(result["events"]), 99)

    def test_real_data(self):
        result = analyze(read_samples(ROOT / "wifi-samples.csv"))
        self.assertEqual(sum(r["eligible"] for r in result.values()), 594)
        self.assertEqual(sum(len(r["events"]) for r in result.values()), 11)
        self.assertEqual(result["B3"]["events"], [
            {"probe": 60, "rtt": 36, "rise": 27, "score": 26}
        ])
