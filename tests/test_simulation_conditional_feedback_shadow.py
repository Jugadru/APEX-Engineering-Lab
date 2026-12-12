import unittest
from engineering_lab import simulation_conditional_feedback_shadow as d
from engineering_lab import simulation_nominal_joint_planner as b

class FeedbackContracts(unittest.TestCase):
    def test_classification(self):
        hits=[dict(tick=4,pair=[2,3],kind="CONTACT")]
        self.assertEqual(d.classify_failure("FIXED_MANUAL_CONTACT",4,[[2,3]],hits),"EXOGENOUS_MANUAL_CONTACT")
        self.assertEqual(d.classify_failure("FIXED_MANUAL_CONTACT",3,[[2,3]],hits),"UNRESOLVED_FAILURE")
        self.assertEqual(d.classify_failure("EMPTY_DOMAIN",4,[[2,3]],hits),"UNRESOLVED_FAILURE")
        self.assertEqual(d.classify_failure("FIXED_MANUAL_CONTACT",4,[],hits),"UNRESOLVED_FAILURE")
    def test_exogenous_never_certified(self):
        a=dict(classification="EXOGENOUS_MANUAL_CONTACT",ticks=4,status="FIXED_MANUAL_CONTACT",first_reproduced=True)
        self.assertEqual(d.verdict(a,a),"EXOGENOUS_NOT_CERTIFIED")
    def test_terminal_and_nonregression(self):
        a=dict(status="COMPLETE",classification="COMPLETE",first_reproduced=True,terminal_reserve=True,costs={1:(0,0,3)})
        self.assertEqual(d.verdict(a,a),"COMPLETE_NONREGRESSING")
        self.assertEqual(d.verdict(a,dict(a,terminal_reserve=False)),"RETURN_NOT_CERTIFIED")
        self.assertEqual(d.verdict(a,dict(a,costs={1:(0,0,4)})),"COST_REGRESSION")
        self.assertEqual(d.verdict(a,dict(a,first_reproduced=False)),"FIRST_EDGE_NOT_REPRODUCED")
    def test_exact_edge(self):
        p=dict(ids=(1,2),manual=frozenset((2,)),length=2000000,width=5000)
        a={1:(100000,0,10000,0,0),2:(700000,0,10000,0,0)}
        z={i:b.geometry.move(v,10000,0,p["length"]) for i,v in a.items()}
        d.verify_edge(p,a,z,{2:(10000,0)},"dry","green")
        with self.assertRaisesRegex(ValueError,"manual edge"):d.verify_edge(p,a,z,{2:(10300,0)},"dry","green")
    def test_fixed_contact_oracle(self):
        p=dict(ids=(1,2),manual=frozenset((1,2)),length=2000000,width=5000,ticks=1,calendar=(("dry","green"),))
        a=(100000,0,10000,0,0);z=(100100,0,10000,0,0)
        self.assertEqual(d.fixed_contacts(p,{1:(a,b.geometry.move(a,10000,0,p["length"])),2:(z,b.geometry.move(z,10000,0,p["length"]))})[0]["tick"],0)
    def test_nominal_return(self):
        p=dict(ids=(1,2),manual=frozenset((2,)),initial={1:(100000,0,10000,0,0),2:(700000,0,10000,0,0)},length=2000000,width=5000,ticks=40,calendar=(("dry","green"),)*40)
        q={1:(10000,0),2:(10000,0)}
        path,_=d.return_path(p,q);self.assertIsNotNone(path);self.assertTrue(b.verify(p,path,q))
if __name__=="__main__":unittest.main()
