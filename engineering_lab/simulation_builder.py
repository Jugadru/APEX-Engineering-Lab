"""Original deterministic scenario builder; no simulation execution."""
from pathlib import Path
from . import registry as reg, simulation_foundation as base, experimental as exp

COMMON=("scenario_id","rules","seed","tick_ms","ticks","track_length_mm","initial_weather")
ALGORITHM="sha256-grid-order-v1"
LIMITATIONS="Generated initial scenario only; driver IDs are recipe labels, no driver traits, geometry clearance, physics, sporting or runtime evidence."

def normalize_recipe(recipe):
    reg.exact(recipe,"schema "+" ".join(COMMON)+" grid roster commands")
    reg.require(type(recipe["schema"]) is int and recipe["schema"]==1,"recipe schema")
    length=recipe["track_length_mm"]
    reg.require(base.integer(length,1000000,10000000) and base.integer(recipe["seed"],0,2**32-1),"track/seed")
    grid=recipe["grid"]
    reg.exact(grid,"order lead_progress_mm spacing_mm")
    reg.require(grid["order"] in ("car_id","seeded") and base.integer(grid["lead_progress_mm"],0,length-1)
                and base.integer(grid["spacing_mm"],1,length-1),"grid domain")
    roster=recipe["roster"]
    reg.require(isinstance(roster,list) and 1<=len(roster)<=24,"roster")
    reg.require((len(roster)-1)*grid["spacing_mm"]<length,"grid spans full circuit")
    cars=set();drivers=set()
    for r in roster:
        reg.exact(r,"car_id team_id driver_id speed_mmps control")
        reg.require(base.integer(r["car_id"],1,99) and r["car_id"] not in cars,"car identity")
        reg.require(reg.match(r["driver_id"],r"[A-Z0-9-]{1,32}") and r["driver_id"] not in drivers,"driver identity")
        cars.add(r["car_id"]);drivers.add(r["driver_id"])
    # Foundation remains authoritative for all shared fields and command domains.
    provisional=dict(schema=1,**{k:recipe[k] for k in COMMON},
        cars=[{k:r[k] for k in ("car_id","team_id","speed_mmps","control")} | {"progress_mm":0} for r in roster],
        commands=recipe["commands"])
    checked=base.normalize(provisional)
    result=dict(schema=1,**{k:checked[k] for k in COMMON},grid=dict(grid),
                roster=[dict(r) for r in sorted(roster,key=lambda r:r["car_id"])],
                commands=checked["commands"])
    reg.require(len(reg.canonical(result))+1<=reg.LIMIT,"recipe bytes")
    return result

def build(recipe):
    r=normalize_recipe(recipe);g=r["grid"];roster=r["roster"]
    if g["order"]=="seeded":
        # Stable across Python versions; no implementation-dependent RNG state.
        roster=sorted(roster,key=lambda c:(reg.digest([ALGORITHM,r["seed"],c["car_id"]]),c["car_id"]))
    rows=[];slots=[]
    for slot,c in enumerate(roster):
        progress=(g["lead_progress_mm"]-slot*g["spacing_mm"])%r["track_length_mm"]
        rows.append({k:c[k] for k in ("car_id","team_id","speed_mmps","control")} | {"progress_mm":progress})
        slots.append(dict(slot=slot+1,car_id=c["car_id"],driver_id=c["driver_id"],team_id=c["team_id"],progress_mm=progress))
    reg.require(len({c["progress_mm"] for c in rows})==len(rows),"duplicate grid position")
    s=base.normalize(dict(schema=1,**{k:r[k] for k in COMMON},cars=rows,commands=r["commands"]))
    return s,slots

def receipt(recipe,ident,sha):
    r=normalize_recipe(recipe)
    scenario,slots=build(r)
    p=base.plan(scenario,ident,sha)
    return dict(schema=1,algorithm=ALGORITHM,revision=sha,id=ident,
                recipe_sha256=reg.digest(r),scenario_sha256=reg.digest(scenario),
                plan_sha256=reg.validate_plan(p),grid_slots=slots,
                promotion="NOT_AUTHORIZED",simulation_status="NOT_RUN")

def freeze(root,recipe,ident,sha):
    r=normalize_recipe(recipe)
    scenario,_=build(r)
    evidence=receipt(r,ident,sha)
    result=base.freeze(root,scenario,ident,sha)
    reg.publish_once(root/"recipe.json",r)
    reg.publish_once(root/"builder.json",evidence)
    return check(root,ident,sha)

def check(root,ident,sha):
    result=base.check(root,ident,sha)
    r=reg.read_json(root/"recipe.json")
    reg.require(r==normalize_recipe(r),"noncanonical recipe")
    scenario,slots=build(r)
    reg.require(scenario==reg.read_json(root/"scenario.json"),"generated scenario mismatch")
    evidence=reg.read_json(root/"builder.json")
    reg.require(evidence==receipt(r,ident,sha),"builder receipt mismatch")
    reg.require(evidence["plan_sha256"]==result["plan_sha256"],"builder plan mismatch")
    return dict(**result,builder_status="PASS",recipe_sha256=evidence["recipe_sha256"],
                grid_algorithm=ALGORITHM,grid_order=r["grid"]["order"],teams=len({c["team_id"] for c in slots}),
                drivers=len(slots),grid_slots=slots,builder_limitations=LIMITATIONS)

def add_commands(sub):
    for name in ("simulation-build","simulation-build-check"):
        p=sub.add_parser(name)
        p.add_argument("--registry",required=True,type=Path)
        p.add_argument("--id",required=True)
        if name=="simulation-build":
            p.add_argument("--recipe",required=True,type=Path)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    if args.action=="simulation-build":
        return freeze(args.registry,reg.read_json(args.recipe),args.id,sha)
    return check(args.registry,args.id,sha)
