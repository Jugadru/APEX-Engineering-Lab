import unittest
from engineering_lab import strategy_historical as h

class HistoricalStrategyTests(unittest.TestCase):
    def row(self,d="a",team="x",stop=1,lap=12,t=24000):
        return d,team,stop,lap,t

    def test_parse(self):
        raw='- position: 1\n  driverId: a\n  constructorId: x\n  stop: 1\n  lap: 12\n  time: "1:02.345"\n'
        self.assertEqual(h.parse(raw),(self.row(t=62345),))
        with self.assertRaises(ValueError):h.parse(raw+raw)
        self.assertIsNone(h.time_ms(""))

    def test_intervals(self):
        rows=(self.row(stop=2,lap=20),self.row(stop=1,lap=8),self.row(stop=4,lap=40))
        x,n=h.intervals(rows)
        self.assertEqual(x,[("a","x",1,0,8),("a","x",2,8,12)])
        self.assertEqual(n,1)

    def test_no_same_lap_invented_stint(self):
        rows=(self.row(),self.row(stop=2))
        self.assertEqual(h.intervals(rows)[1],1)

    def test_past_only(self):
        rounds={i:(self.row(lap=i),) for i in range(1,21)}
        model=h.fit(rounds,8)
        self.assertEqual(model[0],(1,2,3,5,6,7))
        changed=dict(rounds)
        for i in (4,8,9,20):changed[i]=(self.row(lap=99),)
        self.assertEqual(model,h.fit(changed,8))

    def test_fallback_and_half_lap(self):
        model=h.fit({1:(self.row(lap=10),),2:(self.row(lap=11),)},4)
        self.assertEqual(h.predict(model,"unknown",1),(21,21))
        self.assertEqual(h.predict(model,"unknown",5),(21,21))

    def test_same_lap_proxy(self):
        rows=(self.row(),self.row(d="b"),self.row(d="c",team="y"))
        self.assertEqual(h.describe(rows)["same_lap_team_groups"],1)

    def test_benchmark_and_replay(self):
        rounds={i:(self.row(lap=10),self.row(d="b",team="y",lap=20)) for i in range(1,21)}
        x=h.benchmark(rounds)
        self.assertEqual(x["observations"],10)
        self.assertEqual(x["baseline_mae_laps"],5)
        self.assertEqual(x["team_mae_laps"],0)
        self.assertEqual(x,h.benchmark(rounds))
        with self.assertRaises(ValueError):h.benchmark({1:rounds[1]})

    def test_source_pins(self):
        self.assertEqual(len(h.PINS),20)
        self.assertEqual(tuple(int(r[:2]) for r in h.PINS),tuple(range(1,21)))
