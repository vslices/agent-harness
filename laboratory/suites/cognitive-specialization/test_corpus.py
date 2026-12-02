import unittest
from corpus import cases,LABELS
from collections import Counter
class TestCorpus(unittest.TestCase):
    def test_counts(self):
        all_cases=cases()
        self.assertEqual(len(all_cases),128)
        self.assertEqual(len({c["id"] for c in all_cases}),128)
        for split,n in (("discovery",64),("development",32),("heldout",32)):
            rows=cases(split)
            self.assertEqual(len(rows),n)
            self.assertEqual(Counter(c["label"] for c in rows),{l:n//2 for l in LABELS})
            self.assertEqual(len({c["sentence"] for c in rows}),n//2)
    def test_partitions(self):
        groups=[{c["domain"] for c in cases(s)} for s in ("discovery","development","heldout")]
        self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])
if __name__=="__main__":unittest.main()
