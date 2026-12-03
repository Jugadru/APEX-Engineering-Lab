"""B1 current-observation, nominal plan and persistent suffix contracts."""
import unittest
from itertools import islice
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_cooperative_gap as baseline

def fixture():
    return core.Snapshot.from_rows(0,1000000,5000,
        [core.row(1,100000,3000,20000),core.row(2,700000,0,20000)])

class NominalJointTests(unittest.TestCase):
    def test_plan_and_manual_authority(self):
        s=fixture();steps={1:0,2:0};rem={1:17,2:999};manual=frozenset((2,))
        p=b.problem(s,steps,rem,"dry","green",manual)
        proposals={1:(20150,0),2:(20300,0)}
        paths,detail=b.build_plan(p,proposals,None)
        self.assertIsNotNone(paths)
        self.assertEqual(detail["reason"],"WITNESS")
        self.assertTrue(b.verify(p,paths,proposals))
        self.assertEqual(paths[2][1][2],20300)
        self.assertEqual(paths[2][2][2],20600)
        self.assertEqual(paths[1][-1][1:2],(0,))

    def test_suffix_invalidates_on_changed_manual_and_environment(self):
        s=fixture();steps={1:0,2:0};rem={1:17,2:999};manual=frozenset((2,))
        p=b.problem(s,steps,rem,"dry","green",manual)
        q={1:(20150,0),2:(20000,0)}
        paths,_=b.build_plan(p,q,None)
        c=b.Controller();c.observe_remainders(0,rem)
        c.paths=paths;c.environment=("dry","green",manual)
        self.assertTrue(c.suffix_valid(s,steps,"dry","green",q,manual))
        self.assertFalse(c.suffix_valid(s,steps,"wet","green",q,manual))
        self.assertFalse(c.suffix_valid(s,steps,"dry","green",dict(q) | {2:(20300,0)},manual))
        c.observe_remainders(0,{1:18,2:999})
        self.assertFalse(c.suffix_valid(s,steps,"dry","green",q,manual))

    def test_prefix_independence_future_calendar(self):
        states={1:(100000,20000),2:(700000,20000)}
        a=suite.case("causal-prefix-a","dry",2,5000,states,manual=(2,),offsets={1:3000})
        c=suite.case("causal-prefix-b","dry",2,5000,states,manual=(2,),offsets={1:3000},
            events=(dict(tick=30,kind="weather",value="wet"),),
            commands=(dict(tick=31,car_id=2,throttle_permille=1000,brake_permille=0),))
        aa=list(islice(b.stream(a["row"],a["width"],a["offsets"]),5))
        bb=list(islice(b.stream(c["row"],c["width"],c["offsets"]),5))
        self.assertEqual(len(aa),5)
        self.assertEqual(aa,bb)

    def test_large_grid_reference(self):
        c=next(c for c in suite.manifest() if c["name"]=="clear-return-dry")
        a=next(b.stream(c["row"],c["width"],c["offsets"]))
        ref=next(baseline.stream(c["row"],c["width"],c["offsets"]))
        for key in ("snapshot","steps","remainders","status","metrics"):
            self.assertEqual(a[key],ref[key])
