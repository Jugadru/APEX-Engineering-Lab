"""Reserved acceleration must not be culled by observed-speed broad phase."""
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_return_guard as guard

class CooperativeReservationTests(unittest.TestCase):
    def test_accelerating_reservation_survives_broad_phase(self):
        length=1000000
        for own_x in (100000,1000):
            for sign in (-1,1):
                with self.subTest(own_x=own_x,sign=sign):
                    s=core.Snapshot.from_rows(0,length,5000,[
                        core.row(1,own_x,sign*3000,0),
                        core.row(2,(own_x-60000)%length,sign*3000,10000)])
                    steps={1:0,2:0};desired={1:(0,0),2:(10000,0)}
                    own=pm.trajectory(s.car(1),0,0,"dry",0,3800)
                    fast=pm.trajectory(s.car(2),0,18000,"dry",0,3800)
                    slow=pm.trajectory(s.car(2),0,10000,"dry",0,3800)
                    self.assertIsNotNone(own)
                    self.assertIsNotNone(fast)
                    self.assertIsNotNone(slow)
                    end=(len(own)-1)*50
                    x=(s.car(2).progress_mm-s.car(1).progress_mm)*1000
                    self.assertFalse(guard.overlap_periodic(
                        min(x,x+(10000-120000)*end),max(x,x+10000*end),
                        length*1000,pm.LONG))
                    # Independent endpoint witness with periodic gap, within
                    # the same preventive margins, not a physical impact.
                    def witness(path):
                        for a,b in zip(own,path):
                            d=(x+b[0]-a[0]+length*500)%(length*1000)-length*500
                            if abs(d)<=pm.LONG and abs(b[1]-a[1])<=pm.LAT:
                                return True
                        return False
                    self.assertTrue(witness(fast))
                    self.assertFalse(witness(slow))
                    args=(s,steps,desired,frozenset(),1,own)
                    for cache in (None,{}):
                        self.assertTrue(pm.clear_projection(*args,{},span_cache=cache))
                    for cache in (None,{}):
                        self.assertFalse(pm.clear_projection(*args,{2:fast},span_cache=cache))
                    for cache in (None,{}):
                        self.assertTrue(pm.clear_projection(*args,{2:slow},span_cache=cache))

    def test_reservation_extension_is_checked(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,3000,0),core.row(2,40000,3000,10000)])
        own=pm.trajectory(s.car(1),0,0,"dry",0,3800)
        fast=pm.trajectory(s.car(2),0,18000,"dry",0,3800)
        # A shorter reservation ends at a completed centre return. Its
        # constant-speed extension must still be checked until own horizon.
        end=next(i for i,p in enumerate(fast) if p[1]==0 and p[3]==0)
        self.assertLess(end,len(own)-1)
        short=fast[:end+1]
        args=(s,{1:0,2:0},{1:(0,0),2:(10000,0)},frozenset(),1,own)
        self.assertFalse(pm.clear_projection(*args,{2:short}))
        self.assertFalse(pm.clear_projection(*args,{2:short},span_cache={}))
