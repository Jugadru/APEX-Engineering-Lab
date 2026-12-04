# B1.3 — forecast-consistent prefix experiment

Parent 1bee1418c05a1e6809348aa4f66ce1f60d19c5d1. Native B1.2 run 47137140512: five
planner tests plus two diagnostic tests passed on both runtimes.
Behavioral job 144376467935 failed five checks as expected.
Dry sandwich initial witness exists; subsequent attempts at 60/70/80/90/100
all NOMINAL_FIXED_MANUAL_CONFLICT. Unfiltered 100 and 140-tick probes
do not recover later attempts. At first witness terminal, constant-speed
coast predicts auto/manual contact in four ticks; continuation predicts
fixed manual conflict. Wet sandwich accepted at 20 and completed 120,
yet nominal terminal probe predicts manual/manual contact three ticks
later. Dry-2 unchanged. Findings conditional on hypothetical manual
motion, not actual episode collision or a proof of physical infeasibility.
No release.

Implement opt-in prefix variant: maximal nominal horizon 140,
find first predicted immutable manual/manual contact by independent
Fraction oracle. Use only contact-free prefix if at least 40 ticks;
otherwise explicit nominal forecast unavailable, retain valid suffix
if any, else reference. Require last 15 ticks of new trajectories
settled at centre. Variable suffix length and early renewal; unchanged
manual actions, current-state-only input, no actual future calendar.
The prefix ends before a predicted uncontrollable event, not a
certificate beyond it. This is not robust planning; all actual
episodes still execute full original horizon and strict gate. Fixed
manual actual negative controls unchanged. No permanent speed cap.
New forecast horizon, minimum and reserve are experimental design.
B1.1 retained through default hooks; preserve its diagnostic.
Native comparison now selects prefix variant, full 20+12 and both
runtimes; strict behavior gate unchanged. Three scoped tests.
Local container command pwd/list/python returned ClientError in
current turn; new tests/audit NOT_RUN. No promotion.
