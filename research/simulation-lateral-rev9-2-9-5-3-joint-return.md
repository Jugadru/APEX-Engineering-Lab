# REV9.2.9.5.3 — joint receding-horizon return proposal

Parent 707598b05b60f72f320df08876eef2455c5dfe6b.
User intervention: 2/2 tests, 24/24 complete; car 4 early initiation
at tick 0 causes car 1 divergence at tick 24 (dry sandwich), 29
(dry transitions), 33 (wet transitions). Allowing only car 1 reproduces
baseline. Allowing only car 4 reproduces all five regressions. Wet
sandwich unchanged. This is causal intervention in synthetic model,
not proof of specific mechanism or global optimum.

Opt-in joint selector: compare current baseline vs novel early request,
roll out 40 ticks with original joint solver and ordinary automatic
feedback. Exact observed remainder via optional callback, no change
for existing controllers. Current manual command first, then constant
or full-throttle manual hypotheses. Fixed observed weather/flag.
Both complete, no worsening any automatic's accumulated absolute
offset, terminal offset, or projected stopping offset; at least one
improvement. Commit only first request; ordinary intent remains the
continuation and novel request recalculated each tick. No future
events or horizon, no ID-specific eligibility, no permanent speed cap.
Conditional model, not robust guarantee; horizon/criteria are
experimental choices, future transitions not predicted. Extra compute
may be substantial. Existing rejected controller still fails strict
test; no weakening or release.

Four small tests and offline 20+12 original/prior adverse comparison.
Prior adverse data now known, not independent validation of new policy.
No new execution result; local runtime unavailable. CLI:
python3 -m engineering_lab.simulation_joint_return_audit --output /path/to/report.json
