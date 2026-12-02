import argparse
import tempfile
import unittest
from pathlib import Path
import run


class SuiteTests(unittest.TestCase):
    def test_all_domains_and_matrix(self):
        names=run.read(run.ROOT/"domains/index.json")
        self.assertEqual(len(names),8)
        args=argparse.Namespace(precision="Both",executor="direct",groups="AF",attempts=5,
                                segments=run.SEGMENTS,model_sizes=["2b","0.8b","0.6b"])
        for name in names:
            _,ref,docs=run.load_domain(name)
            self.assertEqual(len(ref),11)
            self.assertEqual(len(docs),58)
            rows=run.plan(args,name)
            self.assertEqual(len(rows),1740)
            self.assertEqual(len({r["id"] for r in rows}),1740)
            self.assertEqual(len({r["scenario_id"] for r in rows}),360)

    def test_wsp_matrix(self):
        args=argparse.Namespace(precision="Both",executor="direct",groups="AF",attempts=5,
                                segments=run.SEGMENTS,model_sizes=["2b","0.8b","0.6b"])
        domain="community-campaign"
        original=run.plan(args,domain)
        args.model_variant="WSP"
        wsp=run.plan(args,domain)
        self.assertEqual(len(wsp),580)
        self.assertEqual({r["model"] for r in wsp},set(run.WSP_MODELS.values()))
        self.assertEqual(len({r["scenario_id"] for r in wsp}),120)
        args.model_variant="All"
        combined=run.plan(args,domain)
        self.assertEqual(len(combined),2320)
        self.assertEqual(len({r["id"] for r in combined}),2320)
        self.assertEqual([r for r in combined if r["model"] not in run.WSP_MODELS.values()],original)
        args.model_sizes=["0.8b"]
        self.assertEqual(len(run.plan(args,domain)),1160)
        args.executor="harness"
        with self.assertRaises(ValueError):
            run.plan(args,domain)

    def test_contract(self):
        source="A name is mandatory."
        valid,items=run.parse_output('{"contributions":[{"kind":"constraint","claim":"Name is required","evidence":"A name is mandatory."}]}',source)
        self.assertTrue(valid)
        self.assertTrue(items[0]["evidence_valid"])
        self.assertFalse(run.parse_output('{"contributions":[],"contributions":[]}',source)[0])
        self.assertFalse(run.parse_output('{"contributions":[{"kind":"constraint","claim":" ","evidence":"x"}]}',source)[0])

    def test_resume_prefix(self):
        trial={"id":"x"}
        row={"trial":trial,"manifest_sha256":"m","previous_sha256":None}
        row["record_sha256"]=run.digest(row)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"r.jsonl"
            run.append(p,row)
            self.assertEqual(run.read_records(p,[trial],"m"),[row])
            with p.open("a",encoding="utf-8") as f:
                f.write("{")
            with self.assertRaises(ValueError):
                run.read_records(p,[trial],"m")

    def test_model_subset(self):
        a=argparse.Namespace(precision="Q8",executor="harness",groups="AF",attempts=1,
                             segments=[1],model_sizes=["2b"])
        self.assertEqual(len(run.plan(a,"community-campaign")),4)


if __name__=="__main__":
    unittest.main()
