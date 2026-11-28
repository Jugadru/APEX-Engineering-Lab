"""Observed completed-lap pit-event risk sets, no tyre-age inference.

The last completed lap is an observed endpoint, not an extra negative row.
No future endpoint, final stop count, finish status or race outcome in features.
2013 is reserved; this module never reads its payload.
"""
import argparse
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from collections import Counter
from . import registry as reg, strategy_historical as h, racecraft_historical_reference as hist
from .racecraft_outline_evidence import git, check

def flat(raw):
    records=[];row=None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if line.startswith("- "):
            if row is not None:
                records.append(row)
            row={};line=line[2:]
        else:
            reg.require(row is not None and line.startswith("  "),"flat result row")
            line=line[2:]
        k,sep,v=line.partition(":")
        reg.require(bool(sep) and k not in row,"invalid or duplicate result field")
        row[k]=v.strip()
    if row is not None:
        records.append(row)
    reg.require(bool(records),"empty results")
    return records

def parse_results(raw):
    out={}
    for row in flat(raw):
        d=row.get("driverId","");c=row.get("constructorId","")
        reg.require(h.ID.fullmatch(d) is not None and h.ID.fullmatch(c) is not None and d not in out,"result identity")
        laps=row.get("laps","")
        if laps in ("","null","~"):
            end=None
        else:
            reg.require(h.NUM.fullmatch(laps) is not None and 0<=int(laps)<=100,"completed laps")
            end=int(laps)
        out[d]=(c,end)
    return out

def parse_track(raw,rnd):
    fields={}
    for line in raw.splitlines():
        if not line.strip():
            continue
        k,sep,v=line.partition(":")
        reg.require(bool(sep) and k not in fields,"flat track metadata")
        fields[k]=v.strip()
    reg.require(fields.get("round")==str(rnd),"round identity")
    circuit=fields.get("circuitLayoutId","");typ=fields.get("circuitType","")
    reg.require(h.ID.fullmatch(circuit) is not None and bool(re.fullmatch(r"[A-Z_]+",typ)),"circuit identity")
    length=fields.get("courseLength","");turns=fields.get("turns","")
    reg.require(bool(re.fullmatch(r"[0-9]+(?:\.[0-9]{1,3})?",length)) and h.NUM.fullmatch(turns) is not None,"track geometry")
    metres=int(Decimal(length)*1000);turns=int(turns)
    reg.require(1000<=metres<=10000 and 1<=turns<=100,"track domain")
    # Archived race length/laps omitted: may reflect actual shortened race.
    return circuit,typ,metres,turns

def risk_set(results,pits,track):
    groups={}
    for d,c,k,lap,_ in pits:
        groups.setdefault(d,[]).append((c,k,lap))
    rows=[];issues=[];m=Counter()
    for d in sorted(set(results)|set(groups)):
        events=sorted(groups.get(d,[]),key=lambda x:x[1])
        if d not in results:
            issues.append(dict(driver=d,reason="missing_result",pit_records=len(events)))
            m["excluded_pits"]+=len(events);continue
        c,end=results[d];m["result_drivers"]+=1
        if end is None or end==0:
            m["zero_or_unknown_completed"]+=1
        reason=None
        if any(t!=c for t,_,_ in events):
            reason="team_mismatch"
        elif events and (end is None or any(lap>end for _,_,lap in events)):
            reason="pit_beyond_observed_endpoint"
        elif any(k!=i+1 for i,(_,k,_) in enumerate(events)):
            reason="ordinal_gap"
        elif any(a[2]>=b[2] for a,b in zip(events,events[1:])):
            reason="nonincreasing_pit_lap"
        if reason:
            issues.append(dict(driver=d,reason=reason,pit_records=len(events)))
            m["excluded_pits"]+=len(events);continue
        if not end:
            continue
        m["eligible_drivers"]+=1
        m["drivers_without_recorded_pit"]+=int(not events)
        lookup={lap for _,_,lap in events};previous=0;ordinal=1
        for lap in range(1,end+1):
            event=int(lap in lookup)
            # Only features known before the current lap; pit is the label.
            rows.append((d,c,track,lap,lap-previous,ordinal,event))
            m["observed_laps"]+=1;m["pit_events"]+=event;m["no_pit_laps"]+=1-event
            if event:
                previous=lap;ordinal+=1
        # Right endpoint for last post-stop interval, including no-stop drivers.
        m["censored_terminal_intervals"]+=int(previous<end)
    reg.require(m["pit_events"]+m["excluded_pits"]==len(pits),"pit reconciliation")
    reg.require(m["observed_laps"]==m["pit_events"]+m["no_pit_laps"],"lap reconciliation")
    reg.require(all(1<=r[4]<=r[3] and r[5]>=1 for r in rows),"causal feature domain")
    return tuple(rows),dict(m),issues

def load(root,pins):
    reg.require(git(root,"rev-parse","HEAD")==hist.F1DB_SHA and pins["source_sha"]==hist.F1DB_SHA,"source revision")
    reg.require(not git(root,"status","--porcelain","--untracked-files=all"),"clean source")
    check(root,"LICENSE","4ea99c213c5c0c005ae4e80df8e52169d06896ec")
    expected={f"src/data/seasons/2012/races/{race}/{name}.yml" for race in h.PINS for name in ("race-results","race")}
    reg.require(set(pins["development_2012"])==expected,"complete context pins")
    reserved=pins["reserved_2013"]
    reg.require(len(reserved)==57 and all(p.startswith("src/data/seasons/2013/races/") and reg.sha40(v) for p,v in reserved.items()),"reserved metadata")
    for path,blob in pins["development_2012"].items():
        check(root,path,blob)
    data={}
    for race,blob in h.PINS.items():
        prefix=f"src/data/seasons/2012/races/{race}/";path=prefix+"pit-stops.yml"
        check(root,path,blob)
        rnd=int(race[:2])
        data[rnd]=(parse_results((root/(prefix+"race-results.yml")).read_text(encoding="utf-8")),
                   h.parse((root/path).read_text(encoding="utf-8")),
                   parse_track((root/(prefix+"race.yml")).read_text(encoding="utf-8"),rnd))
    return data

def audit(data):
    reg.require(set(data)==set(range(1,21)),"complete season")
    total=Counter();report=[];digest=hashlib.sha256()
    for rnd,(results,pits,track) in sorted(data.items()):
        rows,counts,issues=risk_set(results,pits,track)
        reg.require(bool(rows),"empty risk set")
        total.update(counts)
        for row in rows:
            digest.update((json.dumps((rnd,row),separators=(",",":"),ensure_ascii=True)+"\n").encode())
        report.append(dict(round=rnd,track=track,counts=counts,issues=issues))
    return dict(kind="OBSERVED_COMPLETED_LAP_RISK_SET",status="PASS",counts=dict(total),
        round_reports=report,row_sha256=digest.hexdigest(),reserved_2013="METADATA_ONLY_NOT_READ",
        promotion="NOT_AUTHORIZED",limitations="Completed-lap risk set only; missing/zero endpoints excluded, inconsistent drivers quarantined. Stops include recorded pit events, not necessarily tyre changes. Age is laps since recorded pit, not tyre life. Terminal endpoint is retrospective label boundary, never input. No weather, SC, compound or telemetry; no calibrated hazard or prospective skill claim. Retirement may be informative censoring. Track metadata archival; no actual race length as feature.")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True);p.add_argument("--pins",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();pins=reg.read_json(a.pins);x=audit(load(a.source,pins))
    x.update(source_sha=hist.F1DB_SHA,source_repo="https://github.com/f1db/f1db",
             attribution="F1DB contributors; CC BY 4.0 repository notice; downstream data rights not independently established.")
    reg.publish_once(a.output,x);print(json.dumps(x,sort_keys=True))

if __name__=="__main__":
    main()
