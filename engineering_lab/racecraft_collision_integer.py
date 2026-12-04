"""Exact integer boundary-event challenger for the existing swept rectangles.

Same linear periodic geometry as racecraft_collision.oracle. Rational times
are represented by integer numerator/positive denominator pairs. Python
integers are unbounded; no rounding, tolerances or reduced margins.
The original Fraction oracle remains unchanged and independent in replay.
"""
from itertools import combinations
from math import gcd
from . import racecraft_collision as col, registry as reg

def first_boundary(x,dx,y,dy,length):
    # Exact necessary broad bounds; equality is contact, never rejected.
    if min(y,y+dy)>col.LAT or max(y,y+dy)<-col.LAT:
        return None
    left=min(x,x+dx)-col.LONG
    right=max(x,x+dx)+col.LONG
    first_image=-((-left)//length)
    last_image=right//length
    if first_image>last_image:
        return None
    times=[(0,1),(1,1)]
    def add(n,d):
        if d<0:
            n,d=-n,-d
        if 0<=n<=d:
            times.append((n,d))
    if dx:
        for k in range(first_image,last_image+1):
            add(k*length-col.LONG-x,dx)
            add(k*length+col.LONG-x,dx)
    if dy:
        add(-col.LAT-y,dy)
        add(col.LAT-y,dy)
    best=None
    for n,d in times:
        if best is not None and n*best[1]>=best[0]*d:
            continue
        period=length*d
        longitudinal=(x*d+dx*n)%period
        if min(longitudinal,period-longitudinal)<=col.LONG*d and abs(y*d+dy*n)<=col.LAT*d:
            best=(n,d)
            if n==0:
                break
    if best is None:
        return None
    g=gcd(*best)
    return [best[0]//g,best[1]//g]

def result(first):
    return dict(contact=first is not None,initial_contact=first==[0,1],
                first_fraction=first)

def oracle_integer(snapshot,aid,bid,ea,eb):
    x,dx,y,dy=col.relative(snapshot,aid,bid,ea,eb)
    return result(first_boundary(x,dx,y,dy,snapshot.length_mm))

def contacts(snapshot,endpoints):
    """Validate every motion once, then examine every unordered pair.

    Returns only contacts, with their exact first-contact fractions. The
    original audit's validation rules are reused, not bypassed.
    """
    ids=[c.id for c in snapshot.cars]
    reg.require(set(endpoints)==set(ids),"audit endpoint roster")
    moves={}
    for i in ids:
        car,x,y=col.motion(snapshot,i,endpoints[i])
        moves[i]=(car.progress_mm,x-car.progress_mm,car.lateral_mm,y-car.lateral_mm)
    hits=[]
    for i,j in combinations(ids,2):
        a,da,b,db=moves[i]
        c,dc,d,dd=moves[j]
        first=first_boundary(c-a,dc-da,d-b,dd-db,snapshot.length_mm)
        if first is not None:
            hits.append((i,j,result(first)))
    return hits


class PreparedContacts:
    """Lazy motion cache owned by one immutable snapshot, never across ticks.

    Keyed by actual endpoint rather than requested speed: distinct options
    with the same integer displacement share the same geometric motion.
    The existing motion validator is called before a cache entry is created.
    """
    def __init__(self,snapshot):
        self.snapshot=snapshot
        self.moves={}
        self.requests=0

    def motion(self,ident,end):
        self.requests+=1
        # Validate the endpoint shape before using it as a cache key.
        reg.exact(end,"progress_mm lateral_mm")
        x,y=end["progress_mm"],end["lateral_mm"]
        # bool and float must not alias a previously validated integer.
        reg.require(type(x) is int and type(y) is int,"integer endpoint")
        key=(ident,x,y)
        # Validate ID type before dictionary lookup (bool == int).
        reg.require(type(ident) is int,"integer car id")
        if key not in self.moves:
            car,x,y=col.motion(self.snapshot,ident,end)
            self.moves[key]=(car.progress_mm,x-car.progress_mm,
                             car.lateral_mm,y-car.lateral_mm)
        return self.moves[key]

    def first(self,aid,bid,ea,eb):
        reg.require(aid!=bid,"distinct pair")
        a,da,b,db=self.motion(aid,ea)
        c,dc,d,dd=self.motion(bid,eb)
        return first_boundary(c-a,dc-da,d-b,dd-db,self.snapshot.length_mm)

    def contact(self,aid,bid,ea,eb):
        return self.first(aid,bid,ea,eb) is not None
