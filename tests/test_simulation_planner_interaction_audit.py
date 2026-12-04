"""Observer contracts: attribution, exact replay, nested work accounting."""
import unittest
from engineering_lab import simulation_planner_interaction_audit as d
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import simulation_nominal_joint_neutralization as old
from engineering_lab import simulation_nominal_joint_delayed as delayed
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import racecraft_core as core

class PlannerInteractionTests(unittest.TestCase):
    def test_simultaneous_suffix_mismatch(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
        z={1:0,2:0};q={1:(20150,0),2:(20000,0)}
        manual=frozenset((2,));c=old.Controller();c.observe_remainders(0,z)
        p=b.problem(s,z,z,"dry","green",manual)
        initial=p["initial"]
        c.paths={i:(a,b.geometry.move(a,a[2],0,p["length"])) for i,a in initial.items()}
        c.environment=("dry","green",manual)
        self.assertEqual(d.suffix_mismatches(c,s,z,"dry","green",q,manual)["reasons"],[])
        changed={1:q[1],2:(20300,0)}
        out=d.suffix_mismatches(c,s,z,"wet","yellow",changed,manual)
        self.assertEqual(out["reasons"],["WEATHER","FLAG","MANUAL_REQUEST"])
        self.assertEqual(out["manual_ids"],[2])
        c.index=1
        self.assertEqual(d.suffix_mismatches(c,s,z,"dry","green",q,manual)["reasons"],["EXPIRED"])

    def test_observer_preserves_trace(self):
        c=suite.case("interaction-contract","dry",2,5000,
            {1:(100000,20000),2:(900000,20000)},manual=(2,),offsets={1:1000})
        out=d.observed_case(c["name"],c["row"],c["width"],c["offsets"],"strict",old,1)
        self.assertTrue(out["observer_equal"])
        self.assertEqual(out["summary"]["root_ticks"],c["row"]["scenario"]["ticks"])
        self.assertGreater(out["summary"]["measured"]["build_calls"],0)

    def test_nested_branch_count_and_restore(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
        z={1:0,2:0};q={1:(20150,0),2:(20000,0)}
        manual=frozenset((2,));p=b.problem(s,z,z,"dry","green",manual)
        c=delayed.Controller();c.observe_remainders(0,z);c.last_tick=0
        first=c.ordinary(s,z,"dry","green",q,manual)
        h=dict(dwell=1,dv={2:300})
        args=(p,q,h,s,z,z,first,5)
        def run():
            return delayed.rollout(delayed.seed(c,None,s,"dry","green",manual),*args)
        plain=run();observer=d.Observer();original=delayed.rollout
        with observer.installed():
            self.assertEqual(run(),plain)
        self.assertIs(delayed.rollout,original)
        self.assertEqual(observer.totals()["branch_rollouts"],1)
        self.assertEqual(observer.totals()["advance_calls"],5)
        self.assertEqual(observer.counts["episode/delayed_branch"]["advance_calls"],5)
