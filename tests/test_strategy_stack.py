import unittest
from dataclasses import replace
from engineering_lab import strategy_stack as s, strategy_window as w

class StackTests(unittest.TestCase):
    def test_queue_boundaries(self):
        for gap,want in ((0,3000),(1000,2000),(2999,1),(3000,0),(4000,0)):
            waits,events=s.queue((0,gap),(3000,4000),0)
            self.assertEqual(waits,(0,want))
            self.assertLessEqual(events[0]["end"],events[1]["start"])
            self.assertEqual(waits,s.reference_queue((0,gap),(3000,4000),0))

    def test_priority_only_tie(self):
        self.assertEqual(s.queue((0,0),(3000,4000),1)[0],(4000,0))
        self.assertEqual(s.queue((0,1),(3000,4000),1)[0],(0,2999))

    def test_no_service(self):
        self.assertEqual(s.queue((None,0),(3000,3000),0)[0],(0,0))
        self.assertEqual(s.queue((None,None),(3000,3000),0),( (0,0), [] ))

    def test_invalid_inputs(self):
        for a,b,p in (((True,0),(3000,3000),0),((0,0),(0,3000),0),((0,0),(3000,3000),True)):
            with self.assertRaises(ValueError):s.queue(a,b,p)
        state=s.fixture(0,(4,4),False,0)
        with self.assertRaises(ValueError):s.result(state,((True,"soft"),(0,"soft")),(False,)*4)

    def test_manual_double_stack(self):
        state=s.fixture(0,(4,4),False,0,manual=(1,1))
        c=s.choose(state)
        self.assertEqual(tuple(p[0] for p in c["plans"]),(1,1))
        x=s.result(state,c["plans"],(False,)*4)
        self.assertTrue(x["same_lap"])
        self.assertEqual(x["waits"],(0,3000))

    def test_same_lap_without_queue(self):
        state=s.fixture(4000,(4,4),False,0)
        p=((0,"soft"),(0,"soft"))
        x=s.result(state,p,(False,)*4)
        self.assertTrue(x["same_lap"])
        self.assertFalse(x["queued"])
        self.assertEqual(s.reference_score(state,p,(False,)*4),(x["waits"],x["finishes"],x["score"]))

    def test_optional_and_joint_optimum(self):
        state=s.fixture(0,(18,18),False,0,required=(True,False),weight=2)
        c=s.choose(state)
        self.assertIn(w.NONE,s.validate(state)[1])
        self.assertGreaterEqual(c["predicted_gain_ms"],0)
        self.assertEqual(c,s.choose(state))

    def test_fixture(self):
        cfg=dict(s.spec(lambda op,v:dict(op=op,threshold=v))["config"],cases=3)
        x=s.evaluate(cfg)
        self.assertTrue(all(v==0 for v in x["metrics"].values()))
        self.assertEqual(x,s.evaluate(cfg))
