"""Small invariant tests for the sensitivity harness (full sweep is CLI)."""
import unittest
from engineering_lab import simulation_rear_forecast_sensitivity as sweep
from engineering_lab import simulation_rear_protected_return as shield
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import racecraft_core as core

class RearForecastSensitivityTests(unittest.TestCase):
    def test_factorial_default_and_forecast_monotonicity(self):
        self.assertEqual(len(sweep.VARIANTS),6)
        self.assertEqual(len(set(sweep.VARIANTS)),6)
        for weather in ("dry","wet"):
            for sign in (-1,1):
                for gap in (-10000,-35000,-90000,-400000):
                    s=core.Snapshot.from_rows(0,1000000,5000,[
                        core.row(1,1000,sign*3000,22000),
                        core.row(2,(1000+gap)%1000000,0,30000)])
                    path=pm.trajectory(s.car(1),0,22000,weather,0,3800)
                    args=(s,{1:(22000,0),2:(30000,0)},frozenset((2,)),1,path)
                    default=shield.rear_veto(*args)
                    self.assertEqual(default,sweep.ForecastController(300,20000).contingency_veto(*args))
                    for cap in (20000,None):
                        values=[bool(sweep.ForecastController(dv,cap).contingency_veto(*args))
                                for dv in (0,150,300)]
                        self.assertEqual(values,sorted(values))
                    for dv in (0,150,300):
                        strict=bool(sweep.ForecastController(dv,20000).contingency_veto(*args))
                        nominal=bool(sweep.ForecastController(dv,None).contingency_veto(*args))
                        self.assertGreaterEqual(strict,nominal)

    def test_forecast_parameters_reject_invalid_values(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[core.row(1,1000,3000,22000)])
        path=pm.trajectory(s.car(1),0,22000,"dry",0,3800)
        for dv in (-1,301):
            with self.assertRaises(ValueError):
                shield.rear_veto(s,{1:(22000,0)},frozenset(),1,path,manual_dv=dv)
