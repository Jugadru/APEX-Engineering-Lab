"""Narrow corridor: preserve stress failures and prove scoped upper bound."""
import copy
import json
import unittest
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_narrow_corridor as narrow
from engineering_lab import simulation_return_guard as guard
from engineering_lab import simulation_runner as runner
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import racecraft_core as core
from test_simulation_adverse_suite import observe

class NarrowCorridorTests(unittest.TestCase):
    def test_exact_fixed_boundary_certificate(self):
        for c in suite.manifest():
            if not c["name"].startswith("narrow-closing-"):
                continue
            row=c["row"]
            cert=narrow.fixed_corridor_certificate(row,c["width"],1,2,3)
            self.assertEqual(cert["initial_gap_mm"],49000)
            self.assertEqual(cert["required_gap_mm"],10602)
            self.assertEqual(cert["max_collision_free_ticks"],109)
            self.assertEqual(cert["first_impossible_boundary_tick"],110)
            self.assertEqual(cert["gap_before_mm"],10850)
            self.assertEqual(cert["gap_at_impossibility_mm"],10500)
            # Independent manual trajectory verifies exact endpoints.
            frames=list(runner.frames(row["scenario"]))
            for tick,gap in ((109,10850),(110,10500)):
                rows={v[0]:v for v in frames[tick-1][1]}
                self.assertEqual((rows[2][1]-rows[3][1])%row["scenario"]["track_length_mm"],gap)
            self.assertIsNone(narrow.fixed_corridor_certificate(row,5000,1,2,3))
            changed=copy.deepcopy(row)
            changed["scenario"]["commands"]=[dict(tick=10,car_id=3,throttle_permille=0,brake_permille=500)]
            self.assertIsNone(narrow.fixed_corridor_certificate(changed,c["width"],1,2,3))

    def test_narrow_stress_comparison(self):
        report=[]
        for c in suite.manifest():
            if not c["name"].startswith("narrow-closing-"):
                continue
            digest=suite.binding(c)
            old=observe(c,guard.requests)
            new=observe(c,narrow.requests)
            cert=narrow.fixed_corridor_certificate(c["row"],c["width"],1,2,3)
            self.assertEqual(suite.binding(c),digest)
            self.assertTrue(new["reference_equal"])
            self.assertFalse(any(new["metrics"].values()))
            self.assertEqual(new["independent_manual_mismatches"],0)
            self.assertLessEqual(new["nodes"],4096)
            self.assertLessEqual(new["ticks"],cert["max_collision_free_ticks"])
            report.append(dict(name=c["name"],old=old,new=new,certificate=cert,
                upper_bound_attained=new["ticks"]==cert["max_collision_free_ticks"],
                original_stress_gate="PASS" if new["ticks"]==suite.TICKS else "FAIL"))
        self.assertEqual(len(report),2)
        print("NARROW_CORRIDOR_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        # Target the maximum safe prefix, not a modified release criterion.
        for r in report:
            self.assertTrue(r["upper_bound_attained"],r)

    def test_feasible_independent_corridor(self):
        for c in suite.manifest():
            if not c["name"].startswith("narrow-closing-"):
                continue
            # New independent control, never replaces original case.
            fresh=copy.deepcopy(c)
            fresh["name"]="feasible-"+c["name"]
            fresh["row"]["scenario"]["scenario_id"]="SCN-ADVERSE-FEASIBLE-"+c["weather"].upper()
            for car in fresh["row"]["scenario"]["cars"]:
                if car["car_id"]==3:
                    car["speed_mmps"]=24000
            self.assertIsNone(narrow.fixed_corridor_certificate(fresh["row"],fresh["width"],1,2,3))
            a=observe(fresh,narrow.requests)
            self.assertEqual(a["status"],"COMPLETE",a)
            self.assertEqual(a["ticks"],120)
            self.assertFalse(any(a["metrics"].values()))
            self.assertEqual(a["independent_manual_mismatches"],0)
            self.assertTrue(a["reference_equal"])

    def test_wide_passthrough_and_manual_authority(self):
        rows=[core.row(1,100000,0,22000),core.row(2,114000,0,20000),
              core.row(3,65000,0,27000)]
        p={1:(22150,0),2:(20000,0),3:(27000,0)};steps={i:0 for i in p}
        manual=frozenset((2,3))
        for weather in ("dry","wet"):
            wide=core.Snapshot.from_rows(0,1000000,5000,rows)
            self.assertEqual(narrow.requests(wide,steps,weather,"green",p,manual),
                             guard.requests(wide,steps,weather,"green",p,manual))
            s=core.Snapshot.from_rows(0,1000000,3000,rows)
            a=narrow.requests(s,steps,weather,"green",p,manual)
            self.assertEqual(a[1],(13000,0))
            self.assertEqual(a[2],p[2]);self.assertEqual(a[3],p[3])
            self.assertEqual(narrow.requests(s,steps,weather,"yellow",p,manual),
                             guard.requests(s,steps,weather,"yellow",p,manual))
