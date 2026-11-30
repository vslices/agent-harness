import unittest
import run
class Test(unittest.TestCase):
    def test_plan(self):
        import json
        cases=json.loads((run.ROOT/"cases.json").read_text())
        self.assertEqual(len(run.plan(cases,list(run.PAIRS),run.CAPS,3)),2016)
    def test_diff(self):
        self.assertEqual(run.first_diff([1,2],[1,3]),2)
        self.assertEqual(run.first_diff([1],[1,2]),2)
        self.assertIsNone(run.first_diff("a","a"))
    def test_no_fake_tokens(self):
        r=run.compare({"text":"a"},{"text":"a"})
        self.assertTrue(r["text_equal"])
        self.assertIsNone(r["token_equal"])
if __name__=="__main__":unittest.main()
