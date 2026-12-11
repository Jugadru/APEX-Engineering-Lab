import unittest
from engineering_lab import simulation_precommit_shadow as s
from engineering_lab import simulation_nominal_joint_planner as b

def fixture(speed=10000):
    p=dict(ids=(1,2),manual=frozenset((2,)),initial={1:(100000,0,speed,0,0),2:(700000,0,speed,0,0)},
           length=2000000,width=5000,ticks=40,calendar=(("dry","green"),)*40)
    q={1:(speed,0),2:(speed,0)}
    paths={}
    for i in p["ids"]:
        a=p["initial"][i];path=[a]
        for _ in range(p["ticks"]):
            a=b.geometry.move(a,speed,0,p["length"]);path.append(a)
        paths[i]=tuple(path)
    return p,q,paths

class PrecommitTests(unittest.TestCase):
    def test_clear_certificate(self):
        p,q,paths=fixture();r=s.screen(p,q,paths)
        self.assertEqual(r["status"],"FINITE_LIBRARY_PASS")
        self.assertEqual(len(r["branches"]),6)
    def test_cap_negative(self):
        p,q,paths=fixture(40000);r=s.screen(p,q,paths)
        self.assertEqual(r["status"],"FINITE_LIBRARY_FAIL")
        self.assertEqual(next(x for x in r["branches"] if x["name"]=="flag:safety_car")["invalid_auto"],[1])
    def test_invalid_nominal(self):
        p,q,paths=fixture();paths[1]=paths[1][:-1]
        self.assertEqual(s.screen(p,q,paths)["status"],"INVALID_NOMINAL")
    def test_manual_first_action(self):
        p,q,paths=fixture();q[2]=(10300,0)
        self.assertEqual(s.screen(p,q,paths)["status"],"INVALID_NOMINAL")
        for _,w,f,dv in s.hypotheses(p,q):
            self.assertEqual(s.fixed_manual(p,q,dv)[2][1][2:4],q[2])
    def test_future_calendar_rejected(self):
        p,q,paths=fixture();p["calendar"]=(("dry","green"),)+(("wet","green"),)*39
        with self.assertRaisesRegex(ValueError,"constant observed"):s.screen(p,q,paths)
    def test_collision_rejected(self):
        p,q,paths=fixture();a=(100000,0,10000,0,0);p["initial"][2]=a;paths[2]=paths[1]
        self.assertEqual(s.screen(p,q,paths)["status"],"INVALID_NOMINAL")
    def test_return_only_real_search(self):
        p,q,_=fixture();r=s.return_only(p,q)
        self.assertEqual(r["status"],"FINITE_LIBRARY_PASS")
        self.assertEqual(r["first_requests"][1][1],0)
        self.assertEqual(r["settled_ticks"][1],0)
    def test_deterministic(self):
        p,q,paths=fixture();self.assertEqual(s.screen(p,q,paths),s.screen(p,q,paths))

if __name__=="__main__":unittest.main()
