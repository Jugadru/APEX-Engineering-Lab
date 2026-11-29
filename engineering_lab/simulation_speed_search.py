"""Exact integer speed selection for a fixed linear lateral segment.

This is not an exhaustive lateral trajectory search. Each peer stays centred.
For each periodic image, both extrema of the relative longitudinal position
over the lateral-overlap time interval are monotone in the focal speed.
Their intersection yields an inclusive forbidden speed interval. Minimize
the number of touched peers, then distance to desired speed, then speed.
"""
from . import racecraft_collision as collision

def first_true(lo,hi,predicate):
    a,b=lo,hi+1
    while a<b:
        m=(a+b)//2
        if predicate(m):b=m
        else:a=m+1
    return a

def intervals(previous,rows,focal,old_offset,offset,lo,hi,dt,length):
    lateral=collision.interval(-old_offset,old_offset-offset,collision.LAT)
    if lateral is None:return []
    t0,t1=lateral
    own=next(r for r in previous if r[0]==focal)
    def travel(v):return (v*dt+own[4])//1000
    result=[]
    for a,b in zip(previous,rows):
        if a[0]==focal:continue
        x=a[1]-own[1];advance=b[3]-a[3]
        min_x=min(x,x+advance-travel(hi))
        max_x=max(x,x+advance-travel(lo))
        period_lo=-((-(min_x-collision.LONG))//length)
        period_hi=(max_x+collision.LONG)//length
        peer=[]
        for k in range(period_lo,period_hi+1):
            start=x-k*length
            def extrema(v):
                delta=advance-travel(v)
                l=start+delta*t0;h=start+delta*t1
                return min(l,h),max(l,h)
            left=first_true(lo,hi,lambda v:extrema(v)[0]<=collision.LONG)
            right=first_true(lo,hi,lambda v:extrema(v)[1]<-collision.LONG)-1
            if left<=right:peer.append((left,right))
        merged=[]
        for l,h in sorted(peer):
            if merged and l<=merged[-1][1]+1:
                merged[-1]=(merged[-1][0],max(h,merged[-1][1]))
            else:merged.append((l,h))
        result.extend((l,h,a[0]) for l,h in merged)
    return result

def choose(previous,rows,focal,old_offset,offset,lo,hi,desired,dt,length):
    blocked=intervals(previous,rows,focal,old_offset,offset,lo,hi,dt,length)
    events={lo:0,hi+1:0}
    for a,b,_ in blocked:
        events[a]=events.get(a,0)+1
        events[b+1]=events.get(b+1,0)-1
    count=0;best=None;keys=sorted(events)
    for a,b in zip(keys,keys[1:]):
        count+=events[a]
        v=min(b-1,max(a,desired))
        item=(count,abs(v-desired),v)
        if best is None or item<best:best=item
    return best[2],best[0]

def rear_warning(previous,focal,length,horizon_ms=2500):
    own=next(r for r in previous if r[0]==focal)
    for peer in previous:
        if peer[0]==focal:continue
        gap=(own[1]-peer[1])%length
        closing=peer[2]-own[2]
        if 0<gap<=length//2 and closing>0 and (gap-collision.LONG)*1000<=closing*horizon_ms:
            return True
    return False


def rear_reach_target(previous,focal,length,horizon_ms=2500):
    """Soft anticipatory target for a straight, narrow strip only.

    Constant-speed peer projections: ask to match the fastest closing rear
    peer, bounded by forward clearance across the same horizon. Exact
    one-tick search and coupled acceleration bounds remain authoritative.
    Not a reachability guarantee; an empty front/rear interval is reported
    by the caller's existing contact/envelope metrics, not hidden.
    """
    own=next(r for r in previous if r[0]==focal)
    rear=[]
    forward=120000
    for peer in previous:
        if peer[0]==focal:continue
        gap=(peer[1]-own[1])%length
        if gap<=length//2:
            forward=min(forward,peer[2]+(gap-collision.LONG-1)*1000//horizon_ms)
        else:
            back=length-gap
            closing=peer[2]-own[2]
            if closing>0 and (back-collision.LONG)*1000<=closing*horizon_ms:
                rear.append(peer[2])
    if not rear:return None
    return max(0,min(max(rear),forward))
