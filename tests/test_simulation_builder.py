import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from engineering_lab import simulation_builder as b, simulation_foundation as f, registry as r

SHA="a"*40
ID="EXP-BUILDER-001"
FIXTURE=Path(__file__).resolve().parent.parent/"research"/"simulation-builder.json"
class BuilderTests(unittest.TestCase):
    def fixture(self):
        return r.read_json(FIXTURE)
    def test_full_grid(self):
        s,slots=b.build(self.fixture())
        self.assertEqual(len(s["cars"]),24)
        self.assertEqual(len({x["team_id"] for x in slots}),12)
        self.assertEqual(len({x["driver_id"] for x in slots}),24)
        self.assertEqual(s,f.normalize(s))
        self.assertEqual(s["initial_weather"],"wet")
    def test_seed_reference(self):
        a=self.fixture()
        def key(c):
            raw=json.dumps(["sha256-grid-order-v1",a["seed"],c["car_id"]],separators=(",",":")).encode()
            return hashlib.sha256(raw).hexdigest(),c["car_id"]
        want=[c["car_id"] for c in sorted(a["roster"],key=key)]
        self.assertEqual([x["car_id"] for x in b.build(a)[1]],want)
        self.assertEqual(b.build(a),b.build(a))
        self.assertNotEqual(b.build(a)[1],b.build(dict(a,seed=a["seed"]+1))[1])
    def test_input_permutation(self):
        a=self.fixture();c=copy.deepcopy(a)
        c["roster"].reverse();c["commands"].reverse()
        self.assertEqual(b.build(a),b.build(c))
        self.assertEqual(b.receipt(a,ID,SHA),b.receipt(c,ID,SHA))
        self.assertEqual(a,self.fixture())
    def test_ordered_wrap(self):
        a=self.fixture();a["grid"]["order"]="car_id"
        s,slots=b.build(a)
        self.assertEqual([x["car_id"] for x in slots],list(range(1,25)))
        self.assertEqual([x["progress_mm"] for x in slots],[(-10000*i)%5303000 for i in range(24)])
        self.assertEqual(s["cars"][1]["progress_mm"],5293000)
    def test_grid_invalid(self):
        for k,v in (("spacing_mm",0),("spacing_mm",5303000),("spacing_mm",300000),("lead_progress_mm",-1),("order","random"),("spacing_mm",True)):
            a=self.fixture();a["grid"][k]=v
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):b.build(a)
    def test_duplicate_driver_and_car(self):
        for k in ("driver_id","car_id"):
            a=self.fixture();a["roster"][1][k]=a["roster"][0][k]
            with self.assertRaises(ValueError):b.build(a)
    def test_bad_roster(self):
        a=self.fixture()
        for rows in ([],a["roster"]+[dict(a["roster"][0],car_id=25,driver_id="D25")]):
            with self.assertRaises(ValueError):b.build(dict(a,roster=rows))
        a["roster"][0]["driver_id"]="bad id"
        with self.assertRaises(ValueError):b.build(a)
    def test_shared_contract(self):
        a=self.fixture()
        for k,v in (("initial_weather","snow"),("ticks",0),("tick_ms",True),("seed",-1),("rules","2026")):
            with self.assertRaises(ValueError):b.build(dict(a,**{k:v}))
        a["commands"][0]["car_id"]=2
        with self.assertRaises(ValueError):b.build(a)
    def test_one_car_dry(self):
        a=self.fixture();a["roster"]=a["roster"][:1];a["commands"]=[]
        a["initial_weather"]="dry";a["grid"]["lead_progress_mm"]=999
        s,slots=b.build(a)
        self.assertEqual(s["cars"][0]["progress_mm"],999)
        self.assertEqual(len(slots),1)
        self.assertEqual(s["initial_weather"],"dry")
    def test_freeze_and_legacy_check(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";x=b.freeze(root,self.fixture(),ID,SHA)
            self.assertEqual(x,b.check(root,ID,SHA))
            self.assertEqual(x["simulation_status"],"NOT_RUN")
            self.assertEqual(x["ticks_executed"],0)
            self.assertEqual(f.check(root,ID,SHA)["reported_status"],"PASS")
            self.assertFalse((root/(ID+".result.json")).exists())
            with self.assertRaises(FileExistsError):b.freeze(root,self.fixture(),ID,SHA)
    def test_recipe_and_receipt_tamper(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";a=self.fixture();b.freeze(root,a,ID,SHA)
            a["roster"][0]["driver_id"]="OTHER"
            (root/"recipe.json").write_bytes(r.canonical(a))
            with self.assertRaises(ValueError):b.check(root,ID,SHA)
            (root/"recipe.json").write_bytes(r.canonical(b.normalize_recipe(self.fixture())))
            e=r.read_json(root/"builder.json");e["recipe_sha256"]="0"*64
            (root/"builder.json").write_bytes(r.canonical(e))
            with self.assertRaises(ValueError):b.check(root,ID,SHA)
    def test_scenario_and_revision_tamper(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";b.freeze(root,self.fixture(),ID,SHA)
            with self.assertRaises(ValueError):b.check(root,ID,"b"*40)
            s=r.read_json(root/"scenario.json");s["cars"][0]["speed_mmps"]=1
            (root/"scenario.json").write_bytes(r.canonical(s))
            with self.assertRaises(ValueError):b.check(root,ID,SHA)
    def test_driver_labels_not_runtime_features(self):
        a=self.fixture();c=copy.deepcopy(a);c["roster"][0]["driver_id"]="OTHER"
        self.assertEqual(b.build(a)[0],b.build(c)[0])
        self.assertNotEqual(b.receipt(a,ID,SHA)["recipe_sha256"],b.receipt(c,ID,SHA)["recipe_sha256"])
