import unittest, tempfile
from pathlib import Path
from atlas_query import load,query
from source_atlas import deps
ROOT=Path(__file__).resolve().parent
class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.atlas=load(ROOT/"atlas.json")
    def test_main(self):
        for ed,n in (("grh",803),("grh-compact",794)):
            self.assertEqual(query(self.atlas,ed,"Main")["reachable_local_modules_including_self"],n)
    def test_statement_bytes_match(self):
        self.assertEqual(query(self.atlas,"grh","Statements")["source_sha256"],query(self.atlas,"grh-compact","Statements")["source_sha256"])
    def test_missing(self):
        with self.assertRaises(ValueError):query(self.atlas,"grh","Unknown")
    def test_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"atlas.json";p.write_bytes((ROOT/"atlas.json").read_bytes()+b" ")
            with self.assertRaises(ValueError):load(p)
    def test_lexical_boundary(self):
        self.assertEqual(deps(b"/- nested /- comment -/ import Ignored -/\nimport Mathlib\nimport Local.One -- comment\n-- import Ignored\ntheorem x : True := by trivial\n"),["Local.One","Mathlib"])
if __name__=="__main__":unittest.main()
