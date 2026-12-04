"""A1 scoped exact search, independent validation, wrap and negative controls."""
import unittest
from engineering_lab import simulation_joint_trajectory_oracle as o
from engineering_lab import simulation_adverse_suite as suite

def fixture(x=200000,offset=0,weather="dry"):
    c=suite.case("oracle-tiny",weather,2,5000,
        {1:(100000,20000),2:(x,20000)},manual=(2,),offsets={1:offset})
    p=o.problem(c["row"],c["width"],c["offsets"])
    p["ticks"]=2
    p["calendar"]=p["calendar"][:2]
    return p

def tiny(p):
    return {1:tuple(path for d in (-1000,0,1000)
              if (path:=o.auto_path(p,1,0,0,d,(20000,20000))) is not None),
            2:(o.manual_path(p,2),)}

class JointTrajectoryOracleTests(unittest.TestCase):
    def test_exact_assignment_matches_product(self):
        for weather in ("dry","wet"):
            for x,expected in ((200000,"WITNESS"),(105000,"LIBRARY_EXHAUSTED")):
                p=fixture(x,weather=weather);library=tiny(p)
                a=o.select(p,library);b=o.select(p,library,method="product")
                self.assertEqual(a["status"],expected)
                self.assertEqual(a["status"],b["status"])
                self.assertEqual(a["independent_verified"],b["independent_verified"])
                if expected=="WITNESS":
                    self.assertTrue(o.verify(p,a["paths"]))
                else:
                    self.assertEqual(o.select(p,library,budget=1)["status"],"BUDGET_EXHAUSTED")

    def test_tamper_and_periodic_collision(self):
        p=fixture();result=o.select(p,tiny(p))
        paths=dict(result["paths"])
        bad=list(paths[1]);a=list(bad[1]);a[4]=(a[4]+1)%1000;bad[1]=tuple(a)
        paths[1]=tuple(bad)
        self.assertFalse(o.verify(p,paths))
        p=fixture()
        p["initial"][1]=(p["length"]-1000,0,20000,0,0)
        p["initial"][2]=(1000,0,20000,0,0)
        a=o.auto_path(p,1,0,0,0,(20000,20000));b=o.manual_path(p,2)
        self.assertEqual(o.pair_conflict(p,1,a,2,b),
                         o.pair_conflict(p,1,a,2,b,reference=True))
        self.assertEqual(o.pair_conflict(p,1,a,2,b)["kind"],"CONTACT")

    def test_mirrored_reachable_paths_and_manual_authority(self):
        for weather in ("dry","wet"):
            paths=[]
            for sign in (-1,1):
                c=suite.case("oracle-mirror",weather,2,5000,
                    {1:(100000,20000),2:(900000,20000)},manual=(2,),offsets={1:sign*3000})
                p=o.problem(c["row"],c["width"],c["offsets"])
                path=o.auto_path(p,1,sign,20,0,(20000,)*p["ticks"])
                self.assertIsNotNone(path)
                self.assertTrue(o.verify(p,{1:path,2:o.manual_path(p,2)}))
                paths.append(path)
            self.assertEqual([x[1] for x in paths[0]],[-x[1] for x in paths[1]])
            self.assertEqual([x[0] for x in paths[0]],[x[0] for x in paths[1]])

    def test_two_automatic_joint_assignment_independent_enumeration(self):
        from itertools import product
        for weather in ("dry","wet"):
            c=suite.case("oracle-two-auto",weather,4,5000,
                {1:(100000,20000),2:(105301,20000),
                 3:(900000,20000),4:(1500000,20000)},manual=(3,4))
            p=o.problem(c["row"],c["width"],c["offsets"])
            p["ticks"]=2
            p["calendar"]=p["calendar"][:2]
            library={i:tuple(o.auto_path(p,i,0,0,d,(20000,20000))
                         for d in (1000,-1000)) for i in (1,2)}
            library.update({i:(o.manual_path(p,i),) for i in (3,4)})
            self.assertTrue(all(o.validate_path(p,i,path)
                                for i,paths in library.items() for path in paths))
            self.assertIsNotNone(o.pair_conflict(p,1,library[1][0],2,library[2][1],reference=True))
            expected=[dict(zip(p["ids"],paths)) for paths in
                      product(*(library[i] for i in p["ids"]))]
            valid=[paths for paths in expected if o.verify(p,paths)]
            self.assertGreater(len(valid),0)
            self.assertLess(len(valid),len(expected))
            for method in ("backtrack","product"):
                result=o.select(p,library,method=method)
                self.assertEqual(result["status"],"WITNESS")
                self.assertIn(result["paths"],valid)
