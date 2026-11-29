"""Conditional rear reach certificates for the existing periodic straight strip.

Integer end-of-tick integration, constant peer velocity and weather, no future
commands, no curvature or impact response. Not a real-world safety proof.
"""
from . import racecraft_collision as collision

def max_accel_closure(closing_mmps, accel_mmps2, dt_ms=50):
    """Maximum-acceleration trajectory: positive closure in 1/1000 mm."""
    dv=accel_mmps2*dt_ms//1000
    if dv<=0 or closing_mmps<0:
        raise ValueError("positive discrete acceleration and nonnegative closure required")
    n=max(0,(closing_mmps-1)//dv)
    return dt_ms*(n*closing_mmps-dv*n*(n+1)//2)

def rear_certificates(rows,focal,length,width,weather,horizon_ms=2500):
    own=next(r for r in rows if r[0]==focal)
    accel={"dry":6000,"wet":4000}[weather]
    out=[]
    for peer in sorted(rows,key=lambda r:r[0]):
        if peer[0]==focal:
            continue
        gap=(own[1]-peer[1])%length
        closing=peer[2]-own[2]
        if not (0<gap<=length//2 and closing>0 and
                (gap-collision.LONG)*1000<=closing*horizon_ms):
            continue
        closure=max_accel_closure(closing,accel)
        residual=gap*1000+own[4]-peer[4]-closure
        blocked=width-1200<=collision.LAT
        # One mm conservative allowance for independent endpoint rounding.
        impossible=blocked and residual<=(collision.LONG-1)*1000
        out.append(dict(peer=peer[0],gap_mm=gap,closing_mmps=closing,
                        max_accel_mmps2=accel,closure_micromm=closure,
                        residual_micromm=residual,lateral_blocked=blocked,
                        classification="CONTACT_UNAVOIDABLE_IN_PROJECTION" if impossible
                        else "NOT_RULED_OUT"))
    return out
