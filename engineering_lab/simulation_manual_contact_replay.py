"""Full kinematic diagnostic continuation; never a collision-free release gate."""
from . import simulation_multiagent_episode as ep, simulation_tactical_policy as tactical

def evaluate(row,width=5000,initial_offsets=None):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
                       solver="sparse",audit="integer",kernel="original",diagnostics=True,
                       fleet_policy=tactical.requests,manual_contact_mode="record")
