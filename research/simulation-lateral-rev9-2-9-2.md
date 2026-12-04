# REV9.2.9.2 — persistent maneuver / bounded predictive challenger

Parent d7b459c3d30c3a606366b710992e845aba17219d: all ten workflows passed
after platform rerun. QA 46739961578, 805 tests per Python runtime.
Prior opening challenger retained all five held offsets; isolated dry/wet
controls finished at 3000 mm. No promotion. Local Python 3.13.5 and
/mnt/data accessible; git ls-remote failed DNS, so no integrated local
execution. New CI required.

Create per-stream controller factory (candidate and reference isolated),
with explicit NORMAL/ESCAPE/HOLD/CREATE_GAP/RETURN/RECOVERY requests,
persistent absolute longitudinal target, fresh full projected feasibility
each tick, bounded recovery hysteresis, and sequential return reservations.
Finite target/hold lattice uses physical ellipse in every predicted tick,
not continuous globally optimal MPC. Peer current/requested speed range
and lateral extrapolation remain simplified; no future calendar inputs.
Reservation bounds supplement baseline observed-peer bounds. No changes
to hard solver, manual inputs, collision thresholds, previous defaults or
strict gate. Priority remains deterministic, not proven fair. All actual
actions still checked by joint solver. Request state is included in trace
for replay; a failed tick is not committed. Prior policy preserved.

Hard new isolated controls require full centering, stationary lateral
velocity, deterministic replay and a consistent target during active
maneuver (both weather and mirrored sides). Further tests compare frozen
and adversarial outcomes and causal prefix. No claim of successful
return before CI. No v0.10.6.2 release/merge.
