"""Failure evidence for the discrete joint controller; never changes a command.

Inspect only the uncommitted tick. A blocked pair is a certificate for the
finite options, not for all physically possible trajectories. A budget
failure is not a proof of infeasibility. No future calendar access.
"""
from . import simulation_multiagent as multi, simulation_coupled as coupled
from . import simulation_lateral as lat, simulation_predictive as pred
from . import simulation_agents as agents, racecraft_collision as col

def inspect(snapshot,steps,remainders,desired,manual,weather,flag,out):
    manual=set(manual)
    choices=multi.domains(snapshot,steps,desired,manual,weather,flag,True)
    cars={c.id:c for c in snapshot.cars}
    empty=[]
    for i in sorted(choices):
        if choices[i]:
            continue
        c=cars[i];v,step=desired[i];old=steps[i]
        candidates=[]
        for dy in sorted({old-lat.ACCEL,old,old+lat.ACCEL,
                          max(old-lat.ACCEL,min(old+lat.ACCEL,step))}):
            end=c.lateral_mm+dy
            stop=end+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
            if abs(dy)>lat.STEP or abs(end)>snapshot.half_width_mm-1200 or abs(stop)>snapshot.half_width_mm-1200:
                continue
            lo,hi=coupled.envelope(c.speed_mm_s,old,dy,weather)
            candidates.append(dict(step=dy,min_speed=lo,max_speed=hi))
        if not candidates:
            cause="NO_LATERAL_OPTION"
        elif all(c["min_speed"]>pred.CAPS[flag] for c in candidates):
            cause="CAP_BELOW_MINIMUM_SPEED"
        else:
            cause="OTHER_DOMAIN_RESTRICTION"
        empty.append(dict(id=i,cause=cause,speed=c.speed_mm_s,cap=pred.CAPS[flag],
                          lateral_candidates=candidates))
    blocked=[]
    edges=multi.interaction_edges(snapshot,choices,remainders,manual,flag)
    if not empty:
        for i,j in edges:
            count=contact_count=crossing_count=0
            for a in choices[i]:
                for b in choices[j]:
                    da=(a[0]*50+remainders[i])//1000
                    db=(b[0]*50+remainders[j])//1000
                    ea=col.endpoint(cars[i].progress_mm+da,cars[i].lateral_mm+a[1])
                    eb=col.endpoint(cars[j].progress_mm+db,cars[j].lateral_mm+b[1])
                    hit=col.oracle(snapshot,i,j,ea,eb)["contact"]
                    crossing=False
                    if flag!="green":
                        for u,v,du,dv in ((i,j,da,db),(j,i,db,da)):
                            gap=(cars[v].progress_mm-cars[u].progress_mm)%snapshot.length_mm
                            if u not in manual and 0<gap<=agents.RADIUS and du>=gap+dv:
                                crossing=True
                    count+=1
                    contact_count+=int(hit)
                    crossing_count+=int(crossing)
                    if not hit and not crossing:
                        # A compatible choice disproves a pairwise certificate.
                        break
                else:
                    continue
                break
            else:
                blocked.append(dict(pair=[i,j],combinations=count,
                                    contacts=contact_count,crossings=crossing_count,
                                    manual=[k for k in (i,j) if k in manual]))
    return dict(status=out["status"],weather=weather,flag=flag,
                domain_sizes=[[i,len(choices[i])] for i in sorted(choices)],
                empty=empty,blocked_pairs=blocked,graph_edges=len(edges),
                fixed_pairs=[list(v) for v in out["fixed_pairs"]],
                scope="CURRENT_DISCRETE_TICK_ONLY")
