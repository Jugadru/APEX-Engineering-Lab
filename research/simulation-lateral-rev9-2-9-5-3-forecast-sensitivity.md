# REV9.2.9.5.3 — rear forecast sensitivity experiment

Parent a6f2bf4e6c675b6035dc612dfed6a9c1cfaf0a81.
User local protected test 3/3, 35.299 s; 20/20 comparable cases.
Recovered all three premature stops, but five incomplete returns,
9810 mm unchanged. QA 46963524225 Python 3.13 independently confirms
both gates: rejected early controller fails, shield matches baseline.
828 tests, one failure, 399.565 s. Python 3.10 cancelled.
 
Keep rejected controller and strict tests, protected default unchanged.
Factorial sensitivity uses 0/150/300 mm/s per tick rear acceleration
forecasts and conservative 20000 mm/s versus nominal ego progress.
Actual physics, sporting caps, projection margins, post-return reserve
and escape horizon unchanged. Smaller forecast assumptions are NOT
certified bounds and cannot justify safety under all commands.
 
Run all 20 original cases per variant, same input digests, replay, metrics,
completion and terminal returns. Corrected comparative gate rejects
shortened or otherwise incomparable episodes. Verify default variant
exactly equals original protected evaluation. No automatic promotion;
independent holdouts required even if an exploratory candidate improves.
Full sweep is an offline CLI, not an added long mandatory test.
Local terminal ClientError; no new execution evidence.
 
python3 -m engineering_lab.simulation_rear_forecast_sensitivity --output /path/to/report.json
