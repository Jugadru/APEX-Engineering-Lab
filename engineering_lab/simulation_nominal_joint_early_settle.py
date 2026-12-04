"""B1.5 — early settled-return challenger to preserved B1.4.

Expand bounded lateral primitive schedules and longitudinal target
choices only when a displaced automatic car is observed. Prioritize
the first permanently centred, settled state within the nominal
forecast. If B1.4 already proposes a complete plan, use that plan as
a per-car cost and settled-time floor, not as a future actual trace.

No actual episode length, calendar, future commands, fixture identifiers
or end-of-test special cases are consulted. All physical constraints,
actual solver, terminal reserve and full-return acceptance unchanged.
A nominal certificate is not a robust safety certificate.
"""
from . import simulation_nominal_joint_neutralization as old
from . import simulation_nominal_joint_prefix as prefix
from . import simulation_nominal_joint_planner as b
from . import simulation_multiagent_episode as ep
from . import registry as reg

MODEL="causal-nominal-joint-early-settle-v1"
DELTAS=(-12000,-8000,-4000,-2000,0,2000,4000,8000,12000)
STARTS=(0,5,10,20)
RELEASES=(5,10,15,20,25,30,40,50,60,70,80)
MAX_SCHEDULES=89

def schedules(p,i):
    yield (0,0,0)
    for side in (-1,1):
        for start in STARTS:
            for release in RELEASES:
                if start<release<p["ticks"]:
                    yield side,start,release

def settled_tick(path):
    """Earliest state after the last non-centred/non-settled state."""
    return max((t+1 for t,a in enumerate(path) if a[1] or a[3]),default=0)

def rank(path,pace):
    return (settled_tick(path),b.path_cost(path),pace,path)

def dominates(p,candidate,reference):
    ids=tuple(i for i in p["ids"] if i not in p["manual"])
    def costs(paths,i):
        return (settled_tick(paths[i]),*b.path_cost(paths[i]))
    old=[costs(reference,i) for i in ids]
    new=[costs(candidate,i) for i in ids]
    return (all(all(x<=y for x,y in zip(a,z)) for a,z in zip(new,old))
            and any(a!=z for a,z in zip(new,old)))

class Controller(old.Controller):
    def choose_paths(self,p,proposals,refpaths):
        base,detail=super().choose_paths(p,proposals,refpaths)
        # Do not introduce novel maneuvers in a fully centred observation.
        if not any(p["initial"][i][1] or p["initial"][i][3]
                   for i in p["ids"] if i not in p["manual"]):
            return base,detail
        floor=base if base is not None else refpaths
        # A complete reference forecast may still have late recovery.
        # Keep all its per-car lateral cost bounds. If it is already
        # settled throughout, there is no recovery to improve.
        if floor is not None and all(settled_tick(floor[i])==0
                       for i in p["ids"] if i not in p["manual"]):
            return base,detail
        candidate,extra=b.build_plan(p,proposals,floor,
            terminal_reserve=prefix.TERMINAL_RESERVE,
            schedule_factory=schedules,speed_deltas=DELTAS,
            path_rank=rank,skip_clear=False)
        accept=candidate is not None and (floor is None or dominates(p,candidate,floor))
        merged=dict(detail)
        for key in ("generated","prefilter","pair_checks"):
            merged[key]+=extra[key]
        merged.update(early_settle_attempt=True,early_settle_accepted=accept,
            early_settle_search=extra["reason"],early_settle_floor=(
                "B14_PLAN" if base is not None else "REFERENCE" if floor is not None else "NONE"))
        if accept:
            reg.require(b.verify(p,candidate,proposals),"early settle witness")
            merged["reason"]="EARLY_SETTLE_WITNESS"
            return candidate,merged
        return base,merged

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
