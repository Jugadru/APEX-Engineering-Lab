"""One-tick multi-agent challenger on the integer 50 ms straight strip.

Frozen snapshot and immutable manual endpoints; no write to sporting state.
Uses the existing acceleration ellipse and exact periodic swept collision
oracle. Discrete speed/step alternatives only; no horizon or calibration.
"""
from itertools import combinations
from . import registry as reg, racecraft_collision as collision
from . import simulation_coupled as coupled, simulation_lateral as lat
from . import simulation_agents as agents, simulation_predictive as pred
from . import simulation_joint_search as joint
from . import racecraft_collision_integer as integer

def stopping_distance(step):
    """Distance still needed after this tick to stop under the step limit."""
    v=abs(step)
    return sum(range(v-lat.ACCEL,0,-lat.ACCEL))

def domains(snapshot, previous_steps, desired, manual, weather, flag, stop_guard=False):
    ids={c.id for c in snapshot.cars}
    reg.require(ids==set(previous_steps)==set(desired) and set(manual)<=ids,"roster")
    reg.require(weather in ("dry","wet") and flag in pred.CAPS,"environment")
    out={}
    for car in snapshot.cars:
        i=car.id
        old=previous_steps[i]
        v,step=desired[i]
        reg.require(car.active and type(old) is int and abs(old)<=lat.STEP
                    and type(v) is int and 0<=v<=120000 and type(step) is int
                    and abs(step)<=lat.STEP and abs(car.lateral_mm)<=snapshot.half_width_mm-1200,
                    "joint input")
        if i in manual:
            # Manual longitudinal request is supplied by the existing command
            # executor. Preserve it, not an automatically generated substitute.
            reg.require(abs(step-old)<=lat.ACCEL and
                        abs(car.lateral_mm+step)<=snapshot.half_width_mm-1200,
                        "manual endpoint outside geometry")
            out[i]=((v,step),)
            continue
        options=set()
        for dy in (old-lat.ACCEL,old,old+lat.ACCEL,max(old-lat.ACCEL,min(old+lat.ACCEL,step))):
            if abs(dy)>lat.STEP or abs(car.lateral_mm+dy)>snapshot.half_width_mm-1200:
                continue
            if stop_guard:
                stop=car.lateral_mm+dy+(1 if dy>=0 else -1)*stopping_distance(dy)
                if abs(stop)>snapshot.half_width_mm-1200:
                    continue
            lo,hi=coupled.envelope(car.speed_mm_s,old,dy,weather)
            hi=min(hi,pred.CAPS[flag])
            if lo>hi:
                continue
            for speed in (lo,hi,max(lo,min(hi,v)),max(lo,min(hi,car.speed_mm_s))):
                options.add((speed,dy))
        out[i]=tuple(sorted(options,key=lambda a:(abs(a[1]-step),abs(a[0]-v),a)))
    return out

def interaction_edges(snapshot,choices,remainders,manual,flag):
    """Conservative swept bounds over all options, including periodic images.

    A pair is omitted only if every option pair is contact-free and cannot
    violate the existing non-green crossing constraint. Integer arithmetic.
    """
    cars={c.id:c for c in snapshot.cars}
    if any(not choices[i] for i in cars):
        return []
    bounds={}
    for i in sorted(cars):
        dx=[(v*50+remainders[i])//1000 for v,_ in choices[i]]
        dy=[step for _,step in choices[i]]
        bounds[i]=(min(dx),max(dx),min(dy),max(dy))
    edges=[]
    L=snapshot.length_mm
    for i,k in combinations(sorted(cars),2):
        a,b=cars[i],cars[k]
        al,ah,ay,az=bounds[i];bl,bh,by,bz=bounds[k]
        x=b.progress_mm-a.progress_mm
        y=b.lateral_mm-a.lateral_mm
        xl=min(x,x+bl-ah);xh=max(x,x+bh-al)
        yl=min(y,y+by-az);yh=max(y,y+bz-ay)
        contact=(yl<=collision.LAT and yh>=-collision.LAT and
                 -((-(xl-collision.LONG))//L)<=(xh+collision.LONG)//L)
        crossing=False
        if flag!="green":
            for u,v,high,low in ((i,k,ah,bl),(k,i,bh,al)):
                gap=(cars[v].progress_mm-cars[u].progress_mm)%L
                if u not in manual and 0<gap<=agents.RADIUS and high>=gap+low:
                    crossing=True
        if contact or crossing:
            edges.append((i,k))
    return edges

def plan(snapshot,previous_steps,remainders,desired,manual,weather,flag,node_limit=4096,reference=False,stop_guard=False,solver="legacy",kernel="original",manual_contact_mode="strict"):
    reg.require(solver in ("legacy","forward","sparse","forward_filtered"),"joint solver")
    reg.require(kernel in ("original","prepared"),"joint contact kernel")
    reg.require(manual_contact_mode in ("strict","record"),"manual contact mode")
    choices=domains(snapshot,previous_steps,desired,manual,weather,flag,stop_guard)
    cars={c.id:c for c in snapshot.cars}
    reg.require(set(remainders)==set(cars) and all(type(v) is int and 0<=v<1000 for v in remainders.values()),"remainders")
    manual=set(manual)
    prepared=integer.PreparedContacts(snapshot) if kernel=="prepared" and not reference else None
    # Option and gap caches are scoped to this one invocation. No data
    # survives a new tick, weather, flag, remainder or snapshot.
    advances={};endpoints={};gaps={}
    def advance(i,a):
        if prepared is None:
            return (a[0]*50+remainders[i])//1000
        key=(i,a[0])
        if key not in advances:
            advances[key]=(a[0]*50+remainders[i])//1000
        return advances[key]
    def endpoint(i,a):
        c=cars[i]
        dx=advance(i,a)
        if prepared is None:
            return collision.endpoint(c.progress_mm+dx,c.lateral_mm+a[1])
        key=(i,dx,a[1])
        if key not in endpoints:
            endpoints[key]=collision.endpoint(c.progress_mm+dx,c.lateral_mm+a[1])
        return endpoints[key]
    check=collision.oracle if reference else collision.contact
    def contact(i,a,j,b):
        ea,eb=endpoint(i,a),endpoint(j,b)
        if prepared is not None:
            return prepared.contact(i,j,ea,eb)
        return check(snapshot,i,j,ea,eb)["contact"]
    def forward_gap(i,j):
        if prepared is None:
            return (cars[j].progress_mm-cars[i].progress_mm)%snapshot.length_mm
        key=(i,j)
        if key not in gaps:
            gaps[key]=(cars[j].progress_mm-cars[i].progress_mm)%snapshot.length_mm
        return gaps[key]
    def conflict(i,a,j,b):
        # Only immutable manual/manual motions may be recorded rather than
        # blocking diagnostic continuation. Every automatic pair remains hard.
        if manual_contact_mode=="record" and i in manual and j in manual:
            return False
        if contact(i,a,j,b):
            return True
        if flag!="green":
            for x,u,y,v in ((i,a,j,b),(j,b,i,a)):
                gap=forward_gap(x,y)
                if x not in manual and 0<gap<=agents.RADIUS and advance(x,u)>=gap+advance(y,v):
                    return True
        return False
    fixed=[(i,j) for i,j in combinations(sorted(manual),2)
           if contact(i,choices[i][0],j,choices[j][0])]
    if fixed and manual_contact_mode=="strict":
        return dict(status="FIXED_MANUAL_CONTACT",selected=None,nodes=0,fixed_pairs=fixed)
    if solver in ("sparse","forward_filtered"):
        edges=interaction_edges(snapshot,choices,remainders,manual,flag)
        if solver=="sparse":
            out=joint.resolve_sparse(choices,conflict,edges,node_limit)
        else:
            out=joint.resolve_forward(choices,conflict,node_limit,edges=edges)
        out["graph_edges"]=len(edges)
    else:
        solve=joint.resolve_forward if solver=="forward" else joint.resolve
        out=solve(choices,conflict,node_limit)
    out["fixed_pairs"]=fixed if manual_contact_mode=="record" else []
    return out
