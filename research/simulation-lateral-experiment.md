# v0.10.6.2 — Lateral Escape: first experimental slice

Status: draft research, NOT_AUTHORIZED for sporting promotion or release.

Hypothesis: the 29 focal contact pair-ticks in frozen dry sample index 2 may
be avoided by early bounded lateral motion, without changing any longitudinal
state. Compare centre, reactive infeasibility trigger and predictive manual
squeeze warning. Mirror the latter. All eight pre-existing ensemble samples
are retained, and the old 45 acceptance criteria and workflows are unchanged.

Synthetic assumptions fixed before execution: 10 m wide periodic straight
strip, all peers centred, focal car target ±3 m, 50 ms ticks, tick-average
velocity <=2 m/s and its finite difference <=2 m/s². A 5 s warning reuses
the previous robustness diagnostic; no future events are consumed. The
maneuver is committed once; it holds its final offset, not a return-to-line
controller. Emergency trigger may occur under any flag, not a sporting
overtaking authorization. Exact rational swept rectangle detection and
boundary-event oracle are reused from Racecraft. No feedback to longitudinal
controller; no yaw, curvature, grip coupling, track geometry, calibrated tire
limits or impact dynamics. No claim of race safety.

CI discovers the new unittest with the existing Python matrix. The test
prints all eight paired outcomes without hiding adverse cases. Technical
test success is not a promotion gate: no new contacts in other samples,
strict improvement in the adverse sample and a complete coupled lateral/
longitudinal controller including return, flag rules, real geometry and grip
must be addressed before release. Preserve main and keep v0.10.7 blocked.
