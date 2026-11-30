"""Named research baseline for the next anticipation experiments.

Select the sparse solver plus exact integer audit; retain original collision
kernel because the prepared-cache timing advantage is inconsistent.
Never replaces the existing controller's default or authorizes promotion.
"""
from . import simulation_multiagent_episode as ep

def evaluate(row,width=5000,policy=ep.center_policy,initial_offsets=None):
    return ep.evaluate(row,width,policy,initial_offsets,node_limit=4096,
                       solver="sparse",audit="integer",kernel="original",diagnostics=True)
