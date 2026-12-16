import unittest
from analyze_run import evaluate


def make_log(values):
    lines = [f"t INFO start target=127.0.0.1 count={len(values)}"]
    received = 0
    for index, value in enumerate(values, 1):
        if value is None:
            lines.append(f"t WARNING probe={index} status=TimedOut")
        else:
            received += 1
            lines.append(f"t INFO probe={index} status=Success rtt_ms={value}")
    lines.append(f"t INFO summary received={received}/{len(values)} loss=test avg_rtt=test")
    return "\n".join(lines)


class RunTests(unittest.TestCase):
    def test_zero_latency(self):
        self.assertTrue(evaluate(make_log([0, 0]), 0, 0)[-1])

    def test_equal_limits(self):
        self.assertTrue(evaluate(make_log([10, None]), 50, 10)[-1])

    def test_latency_failure(self):
        self.assertFalse(evaluate(make_log([10, 11]), 0, 10)[-1])

    def test_loss_failure(self):
        self.assertFalse(evaluate(make_log([1, None]), 49, 10)[-1])

    def test_all_lost(self):
        self.assertEqual(evaluate(make_log([None]), 100, 20)[-2:], (None, False))

    def test_nearest_rank(self):
        self.assertEqual(evaluate(make_log(range(1, 21)), 0, 20)[-2], 19)

    def test_newest_run_incomplete(self):
        with self.assertRaises(ValueError):
            evaluate(make_log([0]) + "\nt INFO start target=127.0.0.1 count=2", 1, 20)
