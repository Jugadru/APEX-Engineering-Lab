import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_events as e, simulation_agents as a, simulation_runner as r, simulation_foundation as f, simulation_builder as b, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():
    return reg.read_json(ROOT/"simulation-foundation.json")
def calendar():
    return reg.read_json(ROOT/"simulation-events-dry.json")
class EventTests(unittest.TestCase):
    def test_timeline_boundaries(self):
        s=fixture();c=e.normalize(calendar(),s);t=list(e.timeline(s,c))
        self.assertEqual(t[19],("dry","green",[]))
        self.assertEqual(t[20],("wet","green",[["weather","wet"]]))
        self.assertEqual(t[30][1],"yellow");self.assertEqual(t[50][1],"safety_car")
        self.assertEqual(t[80][0],"dry");self.assertEqual(t[90][1],"green")
        self.assertEqual(t,list(e.reference_timeline(s,c)))
    def test_dry_metrics(self):
        x=e.Profile(fixture(),calendar()).evaluate(fixture())
        self.assertEqual(x["metrics"]["ticks_executed"],120)
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k!="ticks_executed"))
        self.assertEqual(x["trace_sha256"],x["reference_trace_sha256"])
        d=x["diagnostics"];self.assertEqual((d["events_applied"],d["wet_ticks"],d["yellow_ticks"],d["safety_car_ticks"],d["green_ticks"]),(5,60,20,40,60))
    def test_wet_full_grid(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        c=reg.read_json(ROOT/"simulation-events-wet.json");x=e.Profile(s,c).evaluate(s)
        self.assertEqual(x["diagnostics"]["events_applied"],5)
        self.assertEqual(x["diagnostics"]["wet_ticks"],60)
        self.assertEqual(x["metrics"]["replay_mismatches"],0)
        self.assertEqual(len(x["final_state"]),24)
    def test_permuted_calendar_and_roster(self):
        s=fixture();c=calendar();t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        d=copy.deepcopy(c);d["events"].reverse()
        self.assertEqual(e.Profile(s,c).evaluate(s),e.Profile(t,d).evaluate(t))
        self.assertEqual(c,calendar())
    def test_future_events_causal(self):
        s=fixture();c=calendar();d=dict(schema=1,events=c["events"][:3])
        x=e.Profile(s,c).evaluate(s);y=e.Profile(s,d).evaluate(s)
        self.assertEqual(x["trace"][:80],y["trace"][:80])
        self.assertNotEqual(x["trace"][80],y["trace"][80])
    def test_empty_calendar_legacy_states(self):
        s=fixture();x=e.Profile(s,dict(schema=1,events=[])).evaluate(s)
        self.assertEqual(x["final_state"],a.evaluate(s)["final_state"])
        self.assertEqual(x["diagnostics"]["green_ticks"],120)
    def test_simultaneous_and_tick_zero(self):
        s=fixture();c=dict(schema=1,events=[dict(tick=0,kind="weather",value="wet"),dict(tick=0,kind="flag",value="yellow")])
        p=e.Profile(s,c);t=next(e.timeline(s,p.configuration))
        self.assertEqual(t,("wet","yellow",[["flag","yellow"],["weather","wet"]]))
        self.assertEqual(p.evaluate(s)["diagnostics"]["events_applied"],2)
    def test_invalid_calendar(self):
        s=fixture()
        for event in [dict(tick=120,kind="flag",value="yellow"),dict(tick=True,kind="flag",value="yellow"),dict(tick=0,kind="flag",value="green"),dict(tick=0,kind="flag",value="red"),dict(tick=0,kind="vsc",value="on")]:
            with self.subTest(event=event),self.assertRaises(ValueError):e.Profile(s,dict(schema=1,events=[event]))
        c=calendar();c["events"].append(dict(c["events"][0]))
        with self.assertRaises(ValueError):e.Profile(s,c)
    def test_flag_cap_and_manual(self):
        s=fixture();s["cars"]=[dict(s["cars"][0],speed_mmps=100000),dict(s["cars"][1],speed_mmps=100000)]
        s["commands"]=[];s["ticks"]=1
        c=dict(schema=1,events=[dict(tick=0,kind="flag",value="safety_car")])
        x=e.Profile(s,c).evaluate(s)
        self.assertEqual(x["final_state"][0]["speed_mmps"],100000)
        self.assertEqual(x["final_state"][1]["speed_mmps"],20000)
        self.assertEqual(x["metrics"]["manual_override_violations"],0)
        self.assertEqual(x["metrics"]["flag_cap_violations"],0)
    def test_oracle_disagreement(self):
        s=fixture()
        def wrong(s,c):
            for weather,flag,events in e.timeline(s,c):
                yield weather,"green",events
        with patch.object(e,"reference_timeline",wrong):
            x=e.Profile(s,calendar()).evaluate(s)
        self.assertGreater(x["metrics"]["event_state_mismatches"],0)
        self.assertGreater(x["metrics"]["replay_mismatches"],0)
    def test_missing_event_detected(self):
        s=fixture();real=e.timeline
        def dropped(s,c):
            for weather,flag,events in real(s,c):yield weather,flag,[]
        with patch.object(e,"timeline",dropped):x=e.Profile(s,calendar()).evaluate(s)
        self.assertEqual(x["metrics"]["event_count_mismatches"],5)
    def test_registry_calendar_binding(self):
        s=fixture();p=e.Profile(s,calendar())
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"events"
            f.freeze(source,s,"EXP-SOURCE",SHA)
            x=r.execute(source,"EXP-SOURCE",out,"EXP-EVENTS",SHA,p)
            self.assertEqual(x,r.check(out,"EXP-EVENTS",SHA,p))
            self.assertEqual(x["reported_status"],"PASS")
            with self.assertRaises(ValueError):r.check(out,"EXP-EVENTS",SHA,e.Profile(s,dict(schema=1,events=[])))
            with self.assertRaises(ValueError):r.check(out,"EXP-EVENTS",SHA,a)
    def test_failure_preserved(self):
        s=fixture();p=e.Profile(s,calendar());real=e.timeline
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"events"
            f.freeze(source,s,"EXP-SOURCE",SHA)
            with patch.object(e,"timeline",lambda s,c:((w,g,[]) for w,g,_ in real(s,c))):
                x=r.execute(source,"EXP-SOURCE",out,"EXP-EVENTS",SHA,p)
                self.assertEqual(x["reported_status"],"FAIL")
                self.assertEqual(r.check(out,"EXP-EVENTS",SHA,p)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,"EXP-EVENTS")["reported_status"],"FAIL")
