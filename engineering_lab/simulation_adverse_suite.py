"""Independent predeclared adversarial straight-strip workloads.

No original frozen ensemble inputs are changed. Not real curvature or yaw.
"""
from . import registry as reg, simulation_foundation as base
from . import simulation_competition as comp

LENGTH=5303000
TICKS=120

def case(name,weather,n,width,states,manual=(),offsets=None,commands=(),events=(),
         expectation="COMPLETE",return_ids=()):
    cars=[]
    for i in range(1,n+1):
        x,v=states.get(i,(400000+(i-1)*180000,20000))
        cars.append(dict(car_id=i,team_id="T-"+str(i),progress_mm=x%LENGTH,
                         speed_mmps=v,control="manual" if i in manual else "automatic"))
    scenario=base.normalize(dict(schema=1,scenario_id="SCN-ADVERSE-"+name.upper(),
        rules="2012-research-v1",seed=928,tick_ms=50,ticks=TICKS,track_length_mm=LENGTH,
        initial_weather=weather,cars=cars,commands=list(commands)))
    config=comp.normalize(dict(schema=1,focal_car_id=1,
        calendar=dict(schema=1,events=list(events))),scenario)
    return dict(name=name,weather=weather,width=width,offsets=dict(offsets or {}),
        expectation=expectation,return_ids=list(return_ids),
        row=dict(scenario=scenario,config=config))

def manifest():
    cases=[]
    for weather in ("dry","wet"):
        cases.append(case("clear-return-"+weather,weather,24,5000,
            {1:(1000,20000),2:(LENGTH-180000,20000)},manual=(2,),
            offsets={1:3000 if weather=="dry" else -3000},return_ids=(1,)))
        # Front/rear manual rivals and side automatic rival; wrap.
        cases.append(case("sandwich-wrap-"+weather,weather,4,5000,
            {1:(1000,22000),2:(36000,20000),3:(LENGTH-31000,30000),
             4:(12000,23000)},manual=(2,3),offsets={4:3000},
            expectation="INVESTIGATE"))
        cases.append(case("narrow-closing-"+weather,weather,4,3000,
            {1:(100000,22000),2:(114000,20000),3:(65000,27000),
             4:(700000,20000)},manual=(2,3),expectation="INVESTIGATE"))
        # Dense pack, observed braking, changing grip and flags.
        states={i:(100000+(i-1)*12000,20000+(i%3)*500) for i in range(1,25)}
        brake=tuple(dict(tick=t,car_id=4,throttle_permille=0,brake_permille=600)
                    for t in range(15,35))
        events=(dict(tick=20,kind="weather",value="wet" if weather=="dry" else "dry"),
                dict(tick=40,kind="flag",value="yellow"),
                dict(tick=85,kind="flag",value="safety_car"),
                dict(tick=105,kind="flag",value="green"))
        cases.append(case("pack-braking-"+weather,weather,24,5000,states,manual=(4,),
             commands=brake,events=events,expectation="INVESTIGATE"))
        # Physically contradictory instantaneous cap, not future information.
        cases.append(case("sudden-cap-"+weather,weather,4,5000,
             {1:(100000,40000),2:(400000,20000)},manual=(2,),
             events=(dict(tick=0,kind="flag",value="safety_car"),),
             expectation="EMPTY_DOMAIN"))
        # Immutable manual collision within first tick.
        cases.append(case("fixed-manual-"+weather,weather,4,5000,
            {1:(100000,20000),2:(300000,25000),3:(305301,20000),4:(700000,20000)},
            manual=(2,3),expectation="FIXED_MANUAL_CONTACT"))
    return cases

def binding(c):
    return reg.digest(dict(c,offsets=[[i,y] for i,y in sorted(c["offsets"].items())]))
