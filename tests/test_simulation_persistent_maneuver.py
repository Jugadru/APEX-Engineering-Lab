"""Persistent controller: real return gate and preserved original evidence."""
import copy
import json
import unittest
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_return_opening as old
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT

def isolated(weather,sign=1):
    return suite.case("persistent-"+weather,weather,4,5000,
        {1:(100000,20000),2:(100000,20000),3:(800000,20000),4:(1300000,20000)},
        manual=(2,),offsets={1:sign*3000},return_ids=(1,))

def held(result):
    return [[c["id"],c["lateral_mm"],result["last"]["steps"][c["id"]]]
            for c in result["last"]["snapshot"]["cars"]
            if c["lateral_mm"] or result["last"]["steps"][c["id"]]]

class PersistentManeuverTests(unittest.TestCase):
    def test_isolated_real_return(self):
        reports=[]
        for weather in ("dry","wet"):
            for sign in (-1,1):
                c=isolated(weather,sign)
                row=c["row"];offsets=c["offsets"]
                frames=list(pm.stream(row,5000,offsets))
                a=pm.evaluate(row,5000,offsets)
                self.assertEqual(a["status"],"COMPLETE",a["last"])
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertEqual(a["trace_sha256"],a["reference_sha256"])
                self.assertEqual(held(a),[],a["last"])
                history=[next(x for x in f["maneuver_requests"] if x["id"]==1) for f in frames]
                phases=[x["phase"] for x in history]
                self.assertIn("CREATE_GAP",phases)
                self.assertIn("RETURN",phases)
                active=[x for x in history if x["phase"] in ("CREATE_GAP","RETURN")]
                self.assertEqual(len({x["target_speed"] for x in active}),1)
                self.assertNotIn("RECOVERY",phases)
                reports.append(dict(weather=weather,sign=sign,return_tick=phases.index("RETURN"),
                    target=active[0]["target_speed"],final=held(a),ticks=a["ticks"]))
        print("PERSISTENT_ISOLATED "+json.dumps(reports,sort_keys=True),flush=True)

    def test_factory_replay_and_causality(self):
        c=isolated("dry")
        row=c["row"];offsets=c["offsets"]
        other=copy.deepcopy(row)
        other["config"]["calendar"]["events"]=[dict(tick=80,kind="flag",value="yellow")]
        a=list(pm.stream(row,5000,offsets))
        b=list(pm.stream(other,5000,offsets))
        self.assertEqual(a,list(pm.stream(row,5000,offsets)))
        self.assertEqual(a,list(pm.stream(row,5000,offsets,reference=True)))
        self.assertGreaterEqual(len(b),80)
        self.assertEqual(a[:80],b[:80])
        self.assertNotEqual(a[80]["maneuver_requests"],b[80]["maneuver_requests"])

    def test_frozen_and_adverse_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                digest=reg.digest(row)
                a=old.evaluate(row,manual_contact_mode="record")
                b=pm.evaluate(row,manual_contact_mode="record")
                self.assertEqual(reg.digest(row),digest)
                self.assertEqual(b["trace_sha256"],b["reference_sha256"])
                self.assertFalse(any(v for k,v in b["metrics"].items()
                                    if k not in ("contacts","fixed_manual_contacts")))
                report.append(dict(name=group+"-"+str(row["index"]),old_ticks=a["ticks"],
                    new_ticks=b["ticks"],old_status=a["status"],new_status=b["status"],
                    old_contacts=a["metrics"]["contacts"],new_contacts=b["metrics"]["contacts"],
                    old_held=held(a),new_held=held(b),failure=b["last"].get("failure")))
        print("PERSISTENT_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
        for a in report:
            self.assertEqual(a["new_ticks"],a["old_ticks"],a)
            self.assertEqual(a["new_contacts"],a["old_contacts"],a)
            self.assertEqual(a["new_status"],a["old_status"],a)
        report=[]
        for c in suite.manifest():
            digest=suite.binding(c)
            a=old.evaluate(c["row"],c["width"],c["offsets"])
            b=pm.evaluate(c["row"],c["width"],c["offsets"])
            self.assertEqual(suite.binding(c),digest)
            self.assertEqual(b["trace_sha256"],b["reference_sha256"])
            self.assertFalse(any(b["metrics"].values()),b)
            report.append(dict(name=c["name"],old_ticks=a["ticks"],new_ticks=b["ticks"],
                old_status=a["status"],new_status=b["status"],old_held=held(a),new_held=held(b),
                failure=b["last"].get("failure")))
        print("PERSISTENT_ADVERSE "+json.dumps(report,sort_keys=True),flush=True)
        for a in report:
            self.assertEqual(a["new_ticks"],a["old_ticks"],a)
            self.assertEqual(a["new_status"],a["old_status"],a)
            if a["name"].startswith("clear-return-"):
                self.assertEqual(a["new_held"],[],a)
