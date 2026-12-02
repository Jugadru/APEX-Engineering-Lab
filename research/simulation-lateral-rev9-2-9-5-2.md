# REV9.2.9.5.2 — temporal bottleneck analysis (offline)
Parent 1b902316a1bc80fb82d72419754a6d2657efedbd, empty CI retrigger.
User terminal evidence: cooperative tests 3/3 in 31.130s, four mirrored
controls centred, 28 assists; all 20 comparisons preserved. Five held
cars, 9810 mm, no improvement. No CI runs associated at last inspection.

This observational revision does not change driving policy. Hooks
capture actual visited pre-tick state, reservation set, baseline request,
old intent and plan attempts. Check complete frame equality against the
uninstrumented cooperative controller. At displaced green states search
nine speed offsets (±16/12/8/4 m/s and zero), current baseline and prior
target, with original hold grid. Report earliest candidate within the
remaining original horizon, first rejected peer/segment and actual
request versus solver choice. Non-green and narrow states excluded.
No scenario modification, no future inputs to controller.

Offline fixed-peer counterfactual tests candidate paths against recorded
peer endpoints with independent rational swept oracle, actual weather,
integer movement remainder and stopping guard. Green-only; return must
fit original episode. Distinguish full reserve from truncated reserve.
This is an existence witness conditional on peers not reacting, not
proof of joint feasibility or causal availability. Failed finite search
is not impossibility. First witness only, not exhaustive feasible count.

CLI: python3 -m engineering_lab.simulation_temporal_bottleneck --output
/path/outside/repository/temporal-bottleneck.json (single line).
Two tests: isolated positive control and all five critical vehicles.
No merge, no promotion. Python/container unavailable; execution pending.
