"""B1.9.2 offline causal planner instrumentation; never used by controllers.

Count each actual build_plan invocation and advance invocation once, including
hypothetical branches. Retain legacy published counters for comparison;
these are operation counts, not wall-clock measurements or all CPU work.
Observe root decisions without mutating them. Verify exact frame equality.
"""
import argparse
import json
from collections import Counter
from contextlib import ExitStack, contextmanager
from functools import wraps
from pathlib import Path
from unittest.mock import patch
from . import registry as reg
from . import planner_evidence_chunks as chunks
from . import simulation_nominal_joint_planner as b
from . import simulation_nominal_joint_neutralization as old
from . import simulation_nominal_joint_early_settle as early
from . import simulation_nominal_joint_recourse as recourse
from . import simulation_nominal_joint_delayed as delayed
from . import simulation_contingency_branch_audit as contingency
from . import simulation_cooperative_gap as ordinary
from . import simulation_multiagent_episode as ep
from . import simulation_temporal_bottleneck as temporal
from . import simulation_rear_forecast_holdout as holdout
from . import simulation_visited_recovery_audit as visited
from . import simulation_joint_trajectory_oracle as a1

MODEL="offline-planner-interaction-audit-v1"
VARIANTS=(("B1.4",old),("B1.5",early),("B1.7",recourse),("B1.8",delayed))
COUNTS=("build_calls","generated","prefilter","pair_checks","advance_calls",
        "advance_nodes","advance_pair_checks","forecast_calls","forecast_ticks",
        "branch_rollouts","repair_calls")
SEARCH=("generated","prefilter","pair_checks")
STATE_FIELDS=("progress","lateral","speed","lateral_step","carry")

def suffix_mismatches(c,snapshot,steps,weather,flag,proposals,manual):
    """Explain simultaneous mismatches without changing suffix_valid."""
    if c.paths is None:
        return dict(present=False,reasons=[],state_fields={},manual_ids=[])
    reasons=[];fields={};requests=[]
    env=(weather,flag,frozenset(manual))
    if c.environment!=env:
        for k,v,w in zip(("WEATHER","FLAG","MANUAL_ROSTER"),
                         c.environment or (None,None,None),env):
            if v!=w:
                reasons.append(k)
    if c.index>=c.plan_length():
        reasons.append("EXPIRED")
    else:
        current=b.observed(snapshot,steps,c.rem)
        if set(current)!=set(c.paths):
            reasons.append("STATE_ROSTER")
        for i in sorted(set(current)&set(c.paths)):
            differences=[k for k,x,y in zip(STATE_FIELDS,current[i],c.paths[i][c.index]) if x!=y]
            if differences:
                fields[i]=differences
        if fields:
            reasons.append("STATE_MISMATCH")
        requests=[i for i in sorted(set(manual)&set(c.paths))
                  if proposals[i]!=c.paths[i][c.index+1][2:4]]
        if requests:
            reasons.append("MANUAL_REQUEST")
    return dict(present=True,reasons=reasons,state_fields=fields,manual_ids=requests)

def trigger_state(c,snapshot,steps,weather,flag,manual,request,invalid):
    autos=[x for x in snapshot.cars if x.id not in manual]
    triggers={x.id:[k for k,v in (("OFFSET",x.lateral_mm),("STEP",steps[x.id]),
                                  ("ORDINARY_REQUEST",request[x.id][1])) if v] for x in autos}
    # The base controller resets retry and clears suffix on invalidation.
    active=c.paths is not None and not invalid
    remaining=c.plan_length()-c.index if active else None
    renewing=active and remaining<=b.RENEW_REMAINING
    eligible=c.eligible(snapshot,flag)
    wanted=(not active and (any(triggers.values()) or invalid)) or renewing
    retry=snapshot.tick if invalid else c.next_retry
    return dict(triggers=triggers,eligible=eligible,renewing=renewing,
                remaining_suffix=remaining,next_retry=retry,
                attempt_expected=bool(eligible and wanted and snapshot.tick>=retry),
                retry_blocked=bool(eligible and wanted and snapshot.tick<retry))

class Observer:
    def __init__(self):
        self.phases=["episode"]
        self.counts={}
        self.rows=[]
        self.root=None

    @contextmanager
    def phase(self,name):
        self.phases.append(name)
        try:
            yield
        finally:
            self.phases.pop()

    def add(self,**values):
        key="/".join(self.phases)
        c=self.counts.setdefault(key,Counter())
        c.update(values)

    def totals(self):
        return {k:sum(c[k] for c in self.counts.values()) for k in COUNTS}

    @contextmanager
    def installed(self):
        # Capture originals before patching; functions still receive their
        # unchanged arguments and return the exact original result objects.
        call=b.Controller.__call__; normal=ordinary.Controller.__call__
        build=b.build_plan; advance=ep.advance; forecast=b.nominal_reference

        @wraps(call)
        def observe_call(c,snapshot,steps,weather,flag,proposals,manual):
            if self.phases!=["episode"]:
                return call(c,snapshot,steps,weather,flag,proposals,manual)
            mismatch=suffix_mismatches(c,snapshot,steps,weather,flag,proposals,manual)
            invalid=mismatch["present"] and not c.suffix_valid(snapshot,steps,weather,flag,proposals,manual)
            reg.require(invalid==bool(mismatch["reasons"]),"invalidation classification")
            before=self.totals()
            root=dict(tick=snapshot.tick,weather=weather,flag=flag,
                      mismatch=mismatch,invalidated=invalid,controller=c)
            self.root=root
            try:
                with self.phase("decision"):
                    result=call(c,snapshot,steps,weather,flag,proposals,manual)
                d=next(m["nominal_joint"] for m in c.records if m.get("nominal_joint") is not None)
                reg.require(d["invalidated"]==invalid,"invalidation parity")
                reg.require("trigger" in root,"ordinary policy observation missing")
                reg.require(root["trigger"]["attempt_expected"]==("reference_forecast_ticks" in d),
                            "attempt parity")
                root.update(decision=d["reason"],status=d["status"],
                    attempted="reference_forecast_ticks" in d,
                    ordinary_requests=root["ordinary_requests"],
                    chosen_requests=dict(result),
                    legacy={k:d[k] for k in SEARCH},
                    measured={k:v-before[k] for k,v in self.totals().items()})
                del root["controller"]
                self.rows.append(root)
                return result
            finally:
                self.root=None

        @wraps(normal)
        def observe_ordinary(c,snapshot,steps,weather,flag,proposals,manual):
            result=normal(c,snapshot,steps,weather,flag,proposals,manual)
            if self.root is not None and self.phases==["episode","decision"] and c is self.root["controller"].ordinary:
                root=self.root
                root["trigger"]=trigger_state(root["controller"],snapshot,steps,weather,flag,manual,result,root["invalidated"])
                root["ordinary_requests"]=dict(result)
            return result

        @wraps(build)
        def observe_build(*args,**kwargs):
            result=build(*args,**kwargs)
            self.add(build_calls=1,**{k:result[1][k] for k in SEARCH})
            return result

        @wraps(advance)
        def observe_advance(*args,**kwargs):
            result=advance(*args,**kwargs)
            self.add(advance_calls=1,advance_nodes=result["nodes"],
                     advance_pair_checks=result.get("pair_checks",0))
            return result

        @wraps(forecast)
        def observe_forecast(*args,**kwargs):
            with self.phase("nominal_forecast"):
                result=forecast(*args,**kwargs)
                self.add(forecast_calls=1,forecast_ticks=result[1])
                return result

        def scoped(original,name,key):
            @wraps(original)
            def wrapper(*args,**kwargs):
                with self.phase(name):
                    self.add(**{key:1})
                    return original(*args,**kwargs)
            return wrapper

        with ExitStack() as stack:
            for obj,key,value in (
                (b.Controller,"__call__",observe_call),
                (ordinary.Controller,"__call__",observe_ordinary),
                (b,"build_plan",observe_build),(ep,"advance",observe_advance),
                (b,"nominal_reference",observe_forecast),
                (delayed,"rollout",scoped(delayed.rollout,"delayed_branch","branch_rollouts")),
                (contingency,"rollout",scoped(contingency.rollout,"conditional_branch","branch_rollouts")),
                (recourse,"repair",scoped(recourse.repair,"recourse_repair","repair_calls"))):
                stack.enter_context(patch.object(obj,key,value))
            yield self

def observed_case(name,row,width,offsets,mode,planner,focal):
    digest=reg.digest(row)
    plain=list(planner.stream(row,width,offsets,mode))
    observer=Observer()
    with observer.installed():
        frames=list(planner.stream(row,width,offsets,mode))
    reg.require(frames==plain and reg.digest(row)==digest,"observer changed trace or fixture")
    p=a1.problem(row,width,offsets)
    reg.require(len(frames)==p["ticks"] and all(f["status"]=="FEASIBLE" for f in frames),
                "expected complete trace")
    reg.require(len(observer.rows)==len(frames),"one root observation per tick")
    reg.require(observer.counts["episode"]["advance_calls"]==len(frames),"actual advance binding")
    refs=a1.reference_paths(p,frames)
    dense=visited.dense_bounds(p,refs,focal)
    legacy={k:sum(x["legacy"][k] for x in observer.rows) for k in SEARCH}
    total=observer.totals()
    # Count only operations of the measured stream. Do not add legacy
    # aggregate counters to instrumented calls; those overlap.
    summary=dict(root_ticks=len(frames),attempts=sum(x["attempted"] for x in observer.rows),
        retry_blocked_ticks=[x["tick"] for x in observer.rows if x["trigger"]["retry_blocked"]],
        invalidations=[dict(tick=x["tick"],**x["mismatch"]) for x in observer.rows if x["invalidated"]],
        first_bound_fail=dense["first_bound_fail"],first_lateral_motion=dense["first_lateral_motion"],
        final={i:refs[i][-1][1:4:2] for i in p["ids"] if i not in p["manual"]},
        legacy=legacy,measured=total,
        measured_minus_legacy={k:total[k]-legacy[k] for k in SEARCH},
        scopes={k:dict(v) for k,v in sorted(observer.counts.items())})
    return dict(name=name,model=planner.MODEL,input_sha256=digest,
        trace_sha256=reg.digest([reg.digest(f) for f in frames]),
        observer_equal=True,summary=summary,timeline=observer.rows,dense=dense)

def collect(research):
    fixtures=[(name,row,width,offsets,mode,2)
              for name,row,width,offsets,mode in temporal.critical_cases(research) if name=="dry-2"]
    fixtures.extend((c["name"],c["row"],c["width"],c["offsets"],"strict",1)
        for c in holdout.holdout_cases() if "-wet-" in c["name"] and
        ("rear-surge" in c["name"] or "two-auto-transition" in c["name"]))
    reg.require(len(fixtures)==5 and len({f[0] for f in fixtures})==5,"fixture coverage")
    cases={}
    for label,planner in VARIANTS:
        cases[label]={}
        for fixture in fixtures:
            evidence=observed_case(*fixture[:-1],planner,fixture[-1])
            name=fixture[0];cases[label][name]=evidence
            print("B192_CASE "+json.dumps(dict(variant=label,name=name,**evidence["summary"]),sort_keys=True),flush=True)
    totals={label:{k:sum(c["summary"]["measured"][k] for c in group.values())
                   for k in COUNTS} for label,group in cases.items()}
    print("B192_TOTAL "+json.dumps(totals,sort_keys=True),flush=True)
    return dict(schema=1,model=MODEL,scope="OFFLINE_OBSERVATION_ONLY",
                cases=cases,totals=totals,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    outputs=p.add_mutually_exclusive_group(required=True)
    outputs.add_argument("--output",type=Path)
    outputs.add_argument("--chunked-output",type=Path)
    a=p.parse_args()
    report=collect(a.research)
    if a.output is not None:
        reg.publish_once(a.output,report)
    else:
        manifest=chunks.write(a.chunked_output,report)
        reg.require(chunks.restore(a.chunked_output)==reg.canonical(report)+b"\n",
                    "chunked report roundtrip")
        print("B192_CHUNKED_EVIDENCE "+json.dumps(manifest,sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
