import unittest
from itertools import product
from research import compare, run_tail, holm, episodes


class ResearchTests(unittest.TestCase):
    def test_exact_counts(self):
        for n in range(1, 10):
            for k in range(n+1):
                lengths = [max(map(len, ''.join(bits).split('0')))
                           for bits in product('01', repeat=n) if bits.count('1') == k]
                for threshold in range(n+2):
                    expected = sum(x >= threshold for x in lengths)/len(lengths)
                    self.assertAlmostEqual(run_tail(n,k,threshold), expected)

    def test_edges(self):
        self.assertEqual(episodes([21,21,20,21],20), [[1,2],[4,4]])
        self.assertEqual(episodes([20,20],20), [])

    def test_holm(self):
        self.assertEqual(holm([.02,.01,.015,.9]), [.045,.04,.045,.9])

    def test_gaps(self):
        with self.assertRaises(ValueError):
            compare({'a':[20,None,40]})

    def test_order(self):
        rows = compare({'a':[10,30]*5, 'b':[10]*5+[30]*5})
        self.assertEqual(rows[0]['p95'],rows[1]['p95'])
        self.assertEqual([r['longest'] for r in rows],[1,5])
        self.assertAlmostEqual(rows[1]['p'],6/252)

class FieldStudyTests(unittest.TestCase):
    def test_field_snapshot(self):
        from research import study
        d = study()
        rows = d['results'][20][-3:]
        self.assertEqual([r['p95'] for r in rows],[179,198,233])
        self.assertEqual([r['longest'] for r in rows],[5,7,7])
        self.assertEqual(sum(r['hits'] for r in rows),138)
        self.assertEqual(d['radio']['R3'][8],[3233,-55,565])
        self.assertTrue(all(r['adjusted']>.05 for rows in d['results'].values() for r in rows))

    def test_frozen_model(self):
        from research import study
        d = study()
        self.assertEqual(sum(sum(v>20 for v in d['groups'][k][1:]) for k in d['radio']),136)
        self.assertEqual(sum(len(m['events']) for m in d['model'].values()),109)
        for m in d['model'].values():
            self.assertEqual((m['reference'],m['eligible'],m['cutoff']),(594,99,16))
            self.assertTrue(all(e['rtt']>20 for e in m['events']))
