# Stage B1 — nominal causal joint planning

Parent fe82ddebd3cefba7d8f67216b97f5f19ec5c58fd. A2.1 native evidence run 47117031631:
Python 3.10 and 3.13 both successful, 10 tests each across A1/A2/A2.1.
All 3 unguided factored witnesses independently verified and replayed
by original solver. Hashes identical across runtimes:
dry-2 e44c5834b0fd93b8deb7f3480fd72a2d9c14a43f0c6a55d65f5aad308a0133b6
dry sandwich 7bd52039047e3fb2201f18c180a298ac8b77e9644239ab2b46b6635a2dcd7d11
wet sandwich 332d94a64962c783c7370748b5d84b1a76d539ec2681b92e78a9cb029cabefa5
All five critical vehicles centered and settled offline. Native QA
remains failed; 10/11 workflows successful. No release.

B1 introduces a separate causal opt-in controller: current observation,
current requests, current flag/weather, hypothetical 100-tick horizon.
Manual first request exact, repeat observed speed increment clipped to
legal numerical speed range thereafter; no actual future calendar or
commands, no witness or stored reference trajectory. Use nominal
ordinary feedback forecast from current state, generated joint schedules
and finite speed choices; require terminal centering and independent
rational sweeps. If ordinary forecast completes, do not worsen any
automatic's predicted lateral costs and skip if already terminal clear.
If ordinary forecast fails, search a complete nominal alternative.
Retain suffix while observed full state, environment and current
manual request match; invalidate otherwise, replan when eligible.
Original solver remains authoritative. Current flag changes, manual
forecast mismatch or solver differences invalidate suffix. Reference
policy continues to observe actual state. No automatic ID-specific
rule. B1 scope green wide geometry, 2–4 cars; other states and 24-car
grids retain reference behavior. Cannot claim robust safety or
real-time performance. Trigger when displaced or requesting lateral
motion; this may miss early prevention. Fixed 100 ticks, retry 10,
finite target schedules and pair budget are experimental decisions.
No original code, gate, criteria, fixtures or tests weakened.

Four scoped tests: manual authority and independent plan, suffix
invalidation, prefix invariance with differing future calendars and
commands, large-grid reference parity. Separate native CI on Python
3.10/3.13, 20 original plus 12 previously examined adverse cases,
compare identity-aware terminal return, metrics, replay and timing.
Prior adverse cases are not new holdouts. Wall times not deterministic
trace content. Workflow success means collection, not homologation.
Local container ClientError; new tests and audit NOT_RUN at publication.
B1 not yet accepted; C/D/E remain pending.
