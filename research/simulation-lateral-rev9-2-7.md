# REV9.2.7 — return corridor guard / causal replanning

REV9.2.6.1 SHA cd20170c107a39bdcea14be70c1a6f09f9c96ec3, QA
46550586228 passed all 10 workflows, 787 tests per runtime. Diagnostic
replay 960/960 ticks, exactly 35 fixed manual pair-ticks (1,3) in dry 3,
zero other contacts or audited violations. Strict gate remains 7/8.

Add opt-in return guard over the tactical policy, no changes to existing
defaults. Predict acceleration-limited lateral return until centred and
stationary, plus one second reserve; use current/requested constant-speed
range and current/extrapolated peer lateral range. Periodic swept interval
bounds, extra 1000 mm longitudinal and 200 mm lateral warning margins.
If a return request is blocked, brake lateral step by at most 5 mm/tick,
re-evaluate each tick. No changes to hard geometry, envelope, caps,
manual commands, node budget, scenario inputs or prior tests.
This is a conservative bound for the stated projection, not arbitrary
future acceleration, yaw, impact response or a guarantee of safe return.
It may hold the side too long or be too late to stop; hard solver remains
authoritative. Strict and diagnostic modes remain separate.

New tests cover mirror/wrap warnings, mid-return braking, clear return
4/24 cars dry/wet, rear escape and all eight frozen diagnostic replays.
Compare full completion, raw fixed-manual contacts, all other metrics,
reference digest and final offsets. No release gate changed. Local
terminal returned ClientError; no integrated local tests. CI required.
No merge, no promotion.
