import unittest
from engineering_lab import strategy_historical_data as d

class DataTests(unittest.TestCase):
    track=("test-1","RACE",5000,12)
    def test_parse_results(self):
        raw="- driverId: a\n  constructorId: x\n  laps: 4\n- driverId: b\n  constructorId: y\n  laps:\n"
        self.assertEqual(d.parse_results(raw),{"a":("x",4),"b":("y",None)})
        with self.assertRaises(ValueError):d.parse_results(raw+raw)
    def test_parse_track(self):
        raw="round: 1\ncircuitLayoutId: test-1\ncircuitType: RACE\ncourseLength: 5.125\nturns: 12\nlaps: 50\n"
        self.assertEqual(d.parse_track(raw,1),("test-1","RACE",5125,12))
        self.assertEqual(d.parse_track(raw.replace("50","49"),1),d.parse_track(raw,1))
        with self.assertRaises(ValueError):d.parse_track(raw,2)
    def test_no_stop_and_terminal(self):
        rows,m,issues=d.risk_set({"a":("x",3)},(),self.track)
        self.assertEqual(len(rows),3)
        self.assertEqual(m["no_pit_laps"],3)
        self.assertEqual(m["drivers_without_recorded_pit"],1)
        self.assertEqual(m["censored_terminal_intervals"],1)
        self.assertFalse(issues)
    def test_causal_features(self):
        rows,m,_=d.risk_set({"a":("x",5)},(("a","x",1,2,20000),),self.track)
        self.assertEqual([r[4:] for r in rows],[(1,1,0),(2,1,1),(1,2,0),(2,2,0),(3,2,0)])
        self.assertEqual(m["pit_events"],1)
        other=d.risk_set({"a":("x",7)},(("a","x",1,2,20000),("a","x",2,6,20000)),self.track)[0]
        self.assertEqual(rows,other[:5])
    def test_endpoint_quarantine(self):
        rows,m,issues=d.risk_set({"a":("x",2)},(("a","x",1,3,20000),),self.track)
        self.assertFalse(rows);self.assertEqual(m["excluded_pits"],1)
        self.assertEqual(issues[0]["reason"],"pit_beyond_observed_endpoint")
    def test_missing_and_team(self):
        pits=(("a","y",1,1,20000),("b","x",1,1,20000))
        _,m,issues=d.risk_set({"a":("x",2)},pits,self.track)
        self.assertEqual(m["excluded_pits"],2);self.assertEqual(len(issues),2)
    def test_bad_order(self):
        for pits in ((("a","x",2,2,20000),),(("a","x",1,2,20000),("a","x",2,2,20000))):
            rows,m,issues=d.risk_set({"a":("x",3)},pits,self.track)
            self.assertFalse(rows);self.assertEqual(m["excluded_pits"],len(pits));self.assertTrue(issues)
    def test_audit_replay(self):
        data={i:({"a":("x",3)},(("a","x",1,2,20000),),self.track) for i in range(1,21)}
        x=d.audit(data)
        self.assertEqual(x,d.audit(dict(reversed(list(data.items())))))
        self.assertEqual(x["counts"]["observed_laps"],60)
        self.assertEqual(x["counts"]["pit_events"],20)
        self.assertEqual(x["reserved_2013"],"METADATA_ONLY_NOT_READ")
