import copy
import tempfile
import unittest
from pathlib import Path
from engineering_lab import simulation_foundation as s, registry as r

SHA="a"*40
ID="EXP-SIM-001"
FIXTURE=Path(__file__).resolve().parent.parent/"research"/"simulation-foundation.json"
class SimulationFoundationTests(unittest.TestCase):
    def fixture(self):
        return r.read_json(FIXTURE)
    def test_roundtrip_and_no_execution(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";x=s.freeze(root,self.fixture(),ID,SHA)
            self.assertEqual(x,s.check(root,ID,SHA))
            self.assertEqual(x["simulation_status"],"NOT_RUN")
            self.assertEqual(x["ticks_executed"],0)
            self.assertEqual(x["promotion"],"NOT_AUTHORIZED")
            self.assertFalse((root/(ID+".result.json")).exists())
            self.assertEqual(r.read_json(root/(ID+".plan.json"))["kind"],"simulation")
            with self.assertRaises(FileExistsError):s.freeze(root,self.fixture(),ID,SHA)
    def test_canonical_order(self):
        a=self.fixture();b=copy.deepcopy(a)
        b["cars"].reverse();b["commands"].reverse()
        self.assertEqual(s.normalize(a),s.normalize(b))
        self.assertEqual(s.plan(a,ID,SHA),s.plan(b,ID,SHA))
        self.assertEqual(a,self.fixture())
    def test_roster_boundary(self):
        a=self.fixture();a["commands"]=[]
        a["cars"]=[dict(a["cars"][0],car_id=i) for i in range(1,25)]
        self.assertEqual(len(s.normalize(a)["cars"]),24)
        a["cars"].append(dict(a["cars"][0],car_id=25))
        with self.assertRaises(ValueError):s.normalize(a)
    def test_duplicate_car(self):
        a=self.fixture();a["cars"][1]["car_id"]=a["cars"][0]["car_id"]
        with self.assertRaises(ValueError):s.normalize(a)
    def test_workload_boundary(self):
        a=self.fixture();a.update(tick_ms=60,ticks=10000)
        s.normalize(a)
        for k,v in (("ticks",10001),("tick_ms",61),("seed",True),("ticks",0)):
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):s.normalize(dict(a,**{k:v}))
    def test_manual_command_only(self):
        for target in (2,99,True):
            a=self.fixture();a["commands"][0]["car_id"]=target
            with self.assertRaises(ValueError):s.normalize(a)
    def test_command_tick_and_duplicate(self):
        a=self.fixture();a["commands"][0]["tick"]=a["ticks"]
        with self.assertRaises(ValueError):s.normalize(a)
        a=self.fixture();a["commands"].append(dict(a["commands"][0]))
        with self.assertRaises(ValueError):s.normalize(a)
    def test_pedals(self):
        for throttle,brake in ((1001,0),(True,0),(1,1),(-1,0)):
            a=self.fixture();a["commands"][0].update(throttle_permille=throttle,brake_permille=brake)
            with self.assertRaises(ValueError):s.normalize(a)
    def test_invalid_state_and_fields(self):
        a=self.fixture();a["cars"][0]["progress_mm"]=a["track_length_mm"]
        with self.assertRaises(ValueError):s.normalize(a)
        with self.assertRaises(ValueError):s.normalize(dict(self.fixture(),extra=True))
    def test_tamper_and_revision(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";s.freeze(root,self.fixture(),ID,SHA)
            with self.assertRaises(ValueError):s.check(root,ID,"b"*40)
            a=self.fixture();a["cars"][0]["speed_mmps"]+=1
            (root/"scenario.json").write_bytes(r.canonical(a))
            with self.assertRaises(ValueError):s.check(root,ID,SHA)
    def test_reject_executed_result(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)/"registry";s.freeze(root,self.fixture(),ID,SHA)
            (root/(ID+".result.json")).write_text("{}")
            with self.assertRaises(ValueError):s.check(root,ID,SHA)
    def test_plan_hash_and_seed(self):
        a=self.fixture();p=s.plan(a,ID,SHA);b=dict(a,seed=a["seed"]+1)
        self.assertNotEqual(r.validate_plan(p),r.validate_plan(s.plan(b,ID,SHA)))
        self.assertEqual(p["workload"]["command_hash"],r.digest(a["commands"]))
