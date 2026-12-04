"""Bounded symmetric lateral profile lattice for the synthetic straight strip.

Enumerates ramp/hold/brake profiles at the existing 5 mm/tick step-change
and 100 mm/tick velocity limits. No instantaneous movement, no margin or
body change. Not a curvature-aware or multi-agent trajectory solver.
"""
from . import simulation_lateral as lat, racecraft_collision as collision

def profile(half_width):
    allowed=min(lat.TARGET,half_width-1200)
    if allowed==lat.TARGET:
        return lat.maneuver_steps()
    if allowed<=collision.LAT:
        return ()
    best=None
    for n in range(1,lat.STEP//lat.ACCEL+1):
        peak=n*lat.ACCEL
        for m in range((allowed-lat.ACCEL*n*n)//peak+1):
            distance=lat.ACCEL*n*n+peak*m
            if not collision.LAT<distance<=allowed:
                continue
            steps=tuple(range(lat.ACCEL,peak+1,lat.ACCEL))+(peak,)*m+tuple(range(peak-lat.ACCEL,-1,-lat.ACCEL))
            # Prefer maximum available clearance, then shorter profile,
            # then deterministic lexicographic step order.
            key=(-distance,len(steps),steps)
            if best is None or key<best:
                best=key
    return best[2] if best is not None else ()
