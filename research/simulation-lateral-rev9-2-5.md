# REV9.2.5 — causal tactical anticipation challenger

REV9.2.4 SHA 2a3d124b4d97ae200ca23bad6a897eec0e6a888a, QA
46538247885: all ten workflows passed, 779 tests per runtime. Terminal
diagnostics found contact-only blocked pairs in seven frozen episodes.
Dry sample 3 stopped at tick 77 on safety_car: speeds 27667 and 28066
mm/s versus cap 20000 and minimum physical speeds 27367 and 27766.

Add optional simultaneous fleet proposal policy. Manual requests immutable.
Use current relative speed and gap, soft clearance LONG+3000, 2500 ms
headway target and bounded-braking allowance for front following. Manual
rear closing projection over 3000 ms can request lateral escape within the
existing target/step/envelope. Retain side while projected longitudinal
overlap persists; no emergency teleport, no new physical limits.
Current yellow requests precautionary 20000 mm/s; green retains 120000
hard cap, and no future calendar is visible to policy. Sudden cap conflicts
remain explicit. This heuristic is not a universal safety guarantee.
No change to existing default or selected finite domains, geometry, budget
or reference oracle. Independent reference replay uses same policy and
original collision checks, not independent behavioral prediction.

New tests for observed threats, manual authority, green pace, rear escape
in dry/wet, narrow request and future-event prefix independence. All eight
frozen samples reported unchanged, full completion required for release
but comparison diagnostic records even unsuccessful outcomes. Return
replanning in complex traffic and physical impossibility classification
remain open. Local container attempt returned ClientError; no new local
results. CI required before accepting this challenger. No merge.
