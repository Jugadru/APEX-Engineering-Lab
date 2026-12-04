# REV9.2.9.5.3 — early causal return eligibility experiment

Parent 30e6db3ae46a49b09c3e72d1671f63a10149d071.
User terminal: temporal tests 2/2 in 19.672s, original trace unchanged.
Five earliest projected windows at ticks 13,35,0,35,0 versus first
actual planning attempts 93,84,96,84,107. 130 projected in-time
vehicle-tick windows, 139 fixed-peer witness windows, two solver
request overrides. These are conditional observations, not proof of
closed-loop feasibility. Current CI runs not found.

Extract original fresh-plan and cooldown hooks without changing defaults.
Opt-in challenger tests green wide-strip displaced cars while moving,
including offsets within LAT. Retains active plan logic and aborts.
Reconsiders recovery only when green and a fresh full path is approved.
Nine speed deltas +/-16/12/8/4 and zero m/s, baseline, recovery target.
Hold permitted only with zero lateral step. Rank earliest centre,
then nearest baseline. No future calendar, scenario horizon or frozen
peer replay enters the causal controller. All margins, original solver,
manual proposals, flags and frozen inputs preserved. No global cache.
 
Test moving small offset, recovery, flags, four isolated mirrored cases,
future-event causality and all 20 comparisons; log metrics before
assertions. Improvement and full-return gates independent of safety
tests. No claim of improvement until measured. Local container
ClientError; integration NOT_RUN. No merge or release.
