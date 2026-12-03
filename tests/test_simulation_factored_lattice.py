"""A2.1 domain, cap anticipation, joint assignment and negative controls."""
import unittest
from engineering_lab import simulation_factored_lattice as f
from engineering_lab import simulation_joint_trajectory_oracle as a1
from engineering_lab import simulation_adverse_suite as suite

def problem(gap=100000,speed=20000,weather="dry",ticks=2):
    c=suite.case("factored-lattice",weather,2,5000,
        {1:(100000,speed),2:(100000+gap,20000)},manual=(2,))
    p=a1.problem(c["row"],c["width"],c["offsets"])
    p["ticks"]=ticks;p["calendar"]=p["calendar"][:ticks]
    return p

class FactoredLatticeTests(unittest.TestCase):
    def test_backward_cap_and_unguided_domain(self):
        for weather,speed in (("dry",20800),("wet",20500)):
            p=problem(speed=speed,weather=weather)
            p["calendar"]=((weather,"green"),(weather,"safety_car"))
            steps=f.lateral_schedule(p,1,(0,0,0))
            self.assertEqual(steps,(0,0,0))
            path=f.lattice_path(p,1,steps,40000)
            self.assertIsNotNone(path)
            self.assertLess(path[1][2],speed)
            self.assertLessEqual(path[2][2],20000)
            self.assertTrue(f.lattice_member(p,1,path))
            p["calendar"]=((weather,"safety_car"),(weather,"safety_car"))
            self.assertIsNone(f.lattice_path(p,1,steps,40000))

    def test_joint_and_negative(self):
        p=problem()
        r=f.solve(p)
        self.assertEqual(r["status"],"WITNESS")
        self.assertTrue(r["domain_membership"] and r["solver_replay"])
        p=problem(gap=5000)
        r=f.solve(p)
        self.assertEqual(r["status"],"LIBRARY_EXHAUSTED")
        self.assertEqual(r["scope_status"],"INCONCLUSIVE")
        self.assertNotIn("witness_paths",r)

    def test_two_automatic_and_permuted_roster(self):
        c=suite.case("factored-two-auto","dry",4,5000,
            {1:(100000,20000),2:(105301,20000),3:(900000,20000),
             4:(1500000,20000)},manual=(3,4))
        p=a1.problem(c["row"],c["width"],c["offsets"])
        p["ticks"]=2;p["calendar"]=p["calendar"][:2]
        a=f.solve(p)
        self.assertEqual(a["status"],"WITNESS")
        self.assertTrue(a["solver_replay"])
        p["ids"]=tuple(reversed(p["ids"]))
        self.assertEqual(f.solve(p)["witness_sha256"],a["witness_sha256"])
