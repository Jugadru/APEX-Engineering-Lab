"""Historical pit-stop evidence, not a counterfactual strategy replay.

Frozen 2012 round split and chronology; predict next recorded pit interval
conditional on a subsequent recorded stop. No imputed weather or compounds.
"""
import argparse
import json
import re
from pathlib import Path
from statistics import median
from fractions import Fraction
from . import registry as reg, racecraft_historical_reference as hist
from .racecraft_outline_evidence import git, check

HOLDOUT=(4,8,12,16,20)
PINS={
    "01-australia":"adffb52609ac9a963a6182a2b85e30bd578acd08",
    "02-malaysia":"3ee9e5bf13a2f329bdcedccc3357c7d0f5e93570",
    "03-china":"6cb650efe51b124ab4cc486bd65c26ce8c6724f7",
    "04-bahrain":"1c9501478dd19a16384c5bf63d0a2d9c7ae2a4af",
    "05-spain":"83451c029821e1ad990153313bc5b8d5e13f7e8b",
    "06-monaco":"2594a14036137cfa93c28fda393bd84c8f739ce0",
    "07-canada":"e152b8df3f0cadcc6b4d875e7e47f04329218c22",
    "08-europe":"e6ee3d3f37f005a41b914eca0dbac7ab3347349a",
    "09-great-britain":"747d0e4e3716758e8a670ce661c5e763d9234442",
    "10-germany":"c39e77f18bd6762bd44d861a6d16664467cfd35d",
    "11-hungary":"7bf479e2b7934ec889673a0c9f83069aaaf3359b",
    "12-belgium":"7be47c9bb43a75dc176f90a45688450b5997f8b8",
    "13-italy":"8665bb44d57742595b53101bbbb70d5456c786b7",
    "14-singapore":"cf6a5027366a1eaff09da345a96ace4f627cd815",
    "15-japan":"0f69769a1258168b49b9cae7468ddf23f0a3a0d2",
    "16-korea":"c90c2936dd7852560049d20ed1a3333996f5fde3",
    "17-india":"650ba64c3770caba09683b023aa6e132d7f61834",
    "18-abu-dhabi":"f2003956f7b74ed61620b8459829aea7810ea634",
    "19-united-states":"ecca4113d684554180eedb812da22840d017eb72",
    "20-brazil":"701749fb5e1a8b514decc6204a135f7e0575bd8b",
}
ID=re.compile(r"[a-z0-9][a-z0-9-]*")
NUM=re.compile(r"[0-9]+")
TIME=re.compile(r'"([0-9]+(?::[0-5][0-9]){0,2})\.([0-9]{3})"')

def time_ms(s):
    if s in ("","null","~"):
        return None
    match=TIME.fullmatch(s)
    reg.require(match is not None,"unrecognized pit time")
    seconds=0
    for part in match[1].split(":"):
        seconds=seconds*60+int(part)
    return seconds*1000+int(match[2])

def parse(raw):
    rows=[];current=None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if line.startswith("- "):
            if current is not None:
                rows.append(current)
            current={};line=line[2:]
        else:
            reg.require(current is not None and line.startswith("  "),"flat pit row")
            line=line[2:]
        k,sep,val=line.partition(":")
        reg.require(bool(sep) and k not in current,"duplicate or invalid field")
        current[k]=val.strip()
    if current is not None:
        rows.append(current)
    out=[];seen=set()
    for row in rows:
        d=row.get("driverId","");team=row.get("constructorId","")
        stop=row.get("stop","");lap=row.get("lap","")
        reg.require(ID.fullmatch(d) is not None and ID.fullmatch(team) is not None,"identity")
        reg.require(NUM.fullmatch(stop) is not None and NUM.fullmatch(lap) is not None,"stop and lap")
        stop,lap=int(stop),int(lap)
        reg.require(1<=stop<=30 and 1<=lap<=100 and (d,stop) not in seen,"pit domain or duplicate")
        seen.add((d,stop))
        out.append((d,team,stop,lap,time_ms(row.get("time",""))))
    reg.require(bool(out),"empty pit file")
    return tuple(sorted(out))

def intervals(rows):
    """Use only the recorded preceding stop, not the race's final stop count."""
    prior={};out=[];excluded=0
    for driver,team,stop,lap,_ in sorted(rows):
        old=prior.get(driver)
        if stop==1:
            out.append((driver,team,stop,0,lap))
        elif old is not None and old[0]==stop-1 and old[1]<lap and old[2]==team:
            out.append((driver,team,stop,old[1],lap-old[1]))
        else:
            excluded+=1
        prior[driver]=(stop,lap,team)
    return out,excluded

def fit(rounds,target):
    # Permanent held-out rounds are never training data, including earlier ones.
    training=tuple(r for r in sorted(rounds) if r<target and r not in HOLDOUT)
    reg.require(bool(training),"no past training rounds")
    ordinal={};team={};all_values=[]
    for r in training:
        for _,c,k,_,gap in intervals(rounds[r])[0]:
            ordinal.setdefault(k,[]).append(gap)
            team.setdefault((c,k),[]).append(gap)
            all_values.append(gap)
    reg.require(bool(all_values),"empty training")
    # Twice the median preserves half-lap precision exactly.
    return training,{k:int(2*median(v)) for k,v in ordinal.items()},{
        k:int(2*median(v)) for k,v in team.items()},int(2*median(all_values))

def predict(model,constructor,ordinal):
    _,global_by_stop,by_team,global_all=model
    baseline=global_by_stop.get(ordinal,global_all)
    return baseline,by_team.get((constructor,ordinal),baseline)

def describe(rows):
    groups={}
    for d,c,k,lap,t in rows:
        groups.setdefault((c,lap),set()).add(d)
    return dict(stops=len(rows),drivers=len({r[0] for r in rows}),
        missing_duration=sum(r[4] is None for r in rows),
        same_lap_team_groups=sum(len(v)>=2 for v in groups.values()),
        excluded_intervals=intervals(rows)[1],
        duration_median_ms=median([r[4] for r in rows if r[4] is not None]) if any(r[4] is not None for r in rows) else None)

def benchmark(rounds):
    reg.require(set(rounds)==set(range(1,21)),"complete 2012 calendar")
    results=[];errors=[0,0];counts=0;fallback=0
    detail=[]
    for target in HOLDOUT:
        model=fit(rounds,target);training=model[0]
        reg.require(all(r<target and r not in HOLDOUT for r in training),"chronology")
        # Predictions are generated from identity and stop ordinal only.
        e=[0,0];n=0
        for d,c,k,previous,gap in intervals(rounds[target])[0]:
            a,b=predict(model,c,k)
            fallback+=int((c,k) not in model[2])
            n+=1
            for i,p in enumerate((a,b)):
                e[i]+=abs(p-2*gap)
            detail.append(dict(round=target,driver=d,team=c,stop=k,previous_lap=previous,
                target_lap=previous+gap,baseline_lap_x2=2*previous+a,team_lap_x2=2*previous+b))
        reg.require(n>0,"empty held-out interval set")
        counts+=n;errors=[a+b for a,b in zip(errors,e)]
        results.append(dict(round=target,training_rounds=training,observations=n,
            baseline_mae_laps=e[0]/(2*n),team_mae_laps=e[1]/(2*n)))
    return dict(kind="OBSERVATIONAL_PIT_INTERVAL_HOLDOUT",status="PASS",held_out_rounds=HOLDOUT,
        observations=counts,baseline_mae_laps=errors[0]/(2*counts),team_mae_laps=errors[1]/(2*counts),
        team_beats_baseline=errors[1]<errors[0],fallback_observations=fallback,round_results=results,
        descriptive_rounds=[dict(round=r,**describe(rows)) for r,rows in sorted(rounds.items())],
        predictions=detail,physical_calibration="NOT_ESTABLISHED",promotion="NOT_AUTHORIZED",
        limitations="Conditional on a recorded next stop, not a hazard model; no predictions for non-stoppers or censored final stints. Prior rounds only, no held-out round fits. Team median may be worse. Same-lap groups are candidates, not verified double stacks. Recorded pit duration is not relative time loss or stationary service. No compound, weather, SC timeline, track gaps, telemetry, causal undercut or counterfactual validation. PASS means source/contract, not strategy superiority.")

def run(root):
    reg.require(git(root,"rev-parse","HEAD")==hist.F1DB_SHA,"pinned source revision")
    reg.require(not git(root,"status","--porcelain","--untracked-files=all"),"clean source")
    check(root,"LICENSE","4ea99c213c5c0c005ae4e80df8e52169d06896ec")
    rounds={}
    for race,blob in PINS.items():
        path=f"src/data/seasons/2012/races/{race}/pit-stops.yml"
        check(root,path,blob)
        rounds[int(race[:2])]=parse((root/path).read_text(encoding="utf-8"))
    return dict(source_repo="https://github.com/f1db/f1db",source_sha=hist.F1DB_SHA,source_blobs=PINS,
        attribution="F1DB contributors, CC BY 4.0 repository notice; downstream rights not independently established.",
        **benchmark(rounds))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();x=run(a.source)
    reg.publish_once(a.output,x)
    print(json.dumps({k:v for k,v in x.items() if k!="predictions"},sort_keys=True))

if __name__=="__main__":
    main()
