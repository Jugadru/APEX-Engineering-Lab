# REV9 — transactional multi-tick joint episodes

REV8 CI 46326527663: all 10 workflows, 752 tests per Python runtime.
Single-tick 24-car search 2.499–3.193 ms in the two CI jobs; not a race
benchmark. Both wrap fixtures resolved with seven search nodes.

REV9 adds optional stopping-distance feasibility to the existing joint
domain (default off for REV8 compatibility) and a separate multi-tick
integer-strip runner. Carries lateral velocity, speed, periodic progress
and sub-mm remainder across accepted ticks. All requests use only the
current snapshot/current event. Manual commands use original pedal
integration. An infeasible or budget-exhausted tick is not committed.
Independent swept oracle checks every committed pair; replay, flags,
bounds, physical envelope, manual commands and exact state arithmetic
are audited. Independent 4/24-car wet/dry target-return cases and eight
unchanged frozen samples are compared as diagnostics. A truncated
episode is not a successful race; zero contacts before a stopped tick
is not proof of collision avoidance. The old focal variant is unchanged.

This is a prerequisite to connecting the existing oriented/yaw modules,
not their integration. No full predictive policy, real curvature,
contact response, or solution to sudden cap incompatibility. The target
policy is a synthetic test request, not racecraft. No gate relaxed.
Local container invocation returned ClientError in this session; CI
required. No merge or promotion.
