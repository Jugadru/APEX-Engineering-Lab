# REV9.2.8 — independent adversarial scenarios

Parent bb216ff86954cd858c26096ac8cbcb9c1609f77f; QA 46561145287,
10/10 workflows successful, 791 tests each on Python 3.10/3.13.
Frozen diagnostic replay 960/960, 35 fixed manual pair-ticks, zero other
contacts or audited errors; dry index 2 car 2 ends at -3000 mm. Strict
gate remains 7/8; the fixed-manual impact model is not implemented.

Predeclare 12 independent deterministic scenarios, six families times
dry/wet. Full widths 6000/10000 mm, 4/24 cars, 120 ticks, 50 ms.
Two positive clear-return controls, six stress workloads (wrap sandwich
with side rival, narrow closing, dense pack with observed braking and
weather/flag changes), four negative controls (instant cap contradiction
and immutable manual contact). No changes to original scenarios or
controller. Exact replay and independent manual longitudinal oracle,
all committed metrics zero, node budget <=4096; positive/negative
controls hard assertions. Report lateral travel and direction reversals
as diagnostics (a reversal can be legitimate), final offsets, timing,
completion and terminal certificates for both policies. Each stress
failure explicitly FAIL in ADVERSE_RELEASE_GATE; evidence-collection
test success is not release success. No physical inevitability claim
from finite discrete domains. No real curvature, yaw or impact dynamics
in straight strip. Preserve all existing criteria; no merge or promotion.
Local terminal attempted, ClientError; new CI required. No results
claimed for new cases before execution.
