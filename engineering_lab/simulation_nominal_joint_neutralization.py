"""B1.4: conditional nominal planning under observed neutralization.

Separate experimental challenger to B1.3. Enable the same bounded
trajectory planner in yellow/safety_car when its existing trigger fires.
All original speed caps, lateral envelope, exact swept geometry,
non-green crossing checks and manual authority remain active. No actual
future transitions are predicted. Existing contradictory inputs must
remain infeasible. This is not robust contingency planning or release.
"""
from . import simulation_nominal_joint_prefix as prefix
from . import simulation_nominal_joint_planner as b
from . import simulation_multiagent_episode as ep
from . import simulation_predictive as pred

MODEL="causal-nominal-joint-neutralization-v1"

class Controller(prefix.Controller):
    def eligible(self,snapshot,flag):
        return (2<=len(snapshot.cars)<=4 and flag in pred.CAPS and
                snapshot.half_width_mm-1200>b.geometry.col.LAT)

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
