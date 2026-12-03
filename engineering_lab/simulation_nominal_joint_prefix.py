"""B1.3 experimental forecast-consistent rolling horizon.

An exogenous manual/manual collision in a nominal forecast is not
controllable. Restrict the *hypothetical* domain to its collision-free
prefix, explicitly record the first excluded collision, and require
a settled terminal reserve. Never truncate or waive an actual episode,
alter manual controls, or call the prefix a robust safety certificate.
Actual solver and behavioral gate remain unchanged. Opt-in only.
"""
from itertools import combinations
from . import simulation_nominal_joint_planner as b
from . import simulation_joint_trajectory_oracle as geom
from . import simulation_multiagent_episode as ep
from . import registry as reg

MODEL="causal-nominal-joint-prefix-v1"
MAX_HORIZON=140
MIN_HORIZON=40
TERMINAL_RESERVE=15

def forecast_prefix(p,proposals):
    fixed=b.manual_paths(p,proposals)
    hits=[hit for i,j in combinations(sorted(fixed),2)
          if (hit:=geom.pair_conflict(p,i,fixed[i],j,fixed[j],reference=True))]
    hit=min(hits,key=lambda h:(h["tick"],h["pair"])) if hits else None
    horizon=p["ticks"] if hit is None else hit["tick"]
    evidence=dict(forecast_horizon=horizon,forecast_limit=hit,
        terminal_reserve=TERMINAL_RESERVE)
    if horizon<MIN_HORIZON:
        return None,dict(evidence,reason="NOMINAL_MANUAL_CONFLICT_TOO_NEAR")
    return dict(p,ticks=horizon,calendar=p["calendar"][:horizon]),evidence

class Controller(b.Controller):
    def forecast_problem(self,snapshot,steps,remainders,weather,flag,manual,proposals):
        p=b.problem(snapshot,steps,remainders,weather,flag,manual)
        p=dict(p,ticks=MAX_HORIZON,calendar=((weather,flag),)*MAX_HORIZON)
        return forecast_prefix(p,proposals)

    def choose_paths(self,p,proposals,refpaths):
        return b.build_plan(p,proposals,refpaths,terminal_reserve=TERMINAL_RESERVE)

    def reference_acceptable(self,p,paths,proposals):
        return b.verify(p,paths,proposals) and all(
            b.terminal_settled(path,TERMINAL_RESERVE)
            for i,path in paths.items() if i not in p["manual"])

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
