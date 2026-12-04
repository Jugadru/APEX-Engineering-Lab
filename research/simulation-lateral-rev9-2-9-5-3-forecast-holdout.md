# REV9.2.9.5.3 — candidate validation and identity-aware gate

Parent f1211cd5d69bcda35663cf4e8b50b9b00fae63d3. User local
sensitivity tests 2/2, 120/120 comparisons. dv150-nominal is the
best aggregate candidate: 9130 vs 9810 mm, 4 vs 5 held. However,
sandwich-wrap-dry car 4 centres, car 1 worsens 680 -> 2610 mm.
Other variants unchanged or worse. No full-return PASS.

Preserve previous aggregate gate and add identity-aware nonregression
and improvement. Displacement cannot be silently transferred to a
different vehicle. No changes to driving code, existing assertions or
physical limits. Candidate frozen at 150 mm/s per tick, nominal ego;
this is below maximum manual acceleration, not a certified bound.

Additional 12 predeclared adversarial workloads (not a statistically
independent sample): dry/wet, mirrored offsets, rear full-throttle,
rear brake, two automatic cars, weather and flag transitions. All
original 120 ticks. Strict result, baseline failures and candidate
failures reported without excluding hard cases. All 20 tuning
comparisons repeated with per-car gate; no promotion or parameter
selection. Known rejected early-return test remains failing, so
whole CI cannot be called approved. New harness not run locally.

CLI: python3 -m engineering_lab.simulation_rear_forecast_holdout --output /path/to/report.json
