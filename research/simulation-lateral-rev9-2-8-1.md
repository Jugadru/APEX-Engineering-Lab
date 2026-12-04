# REV9.2.8.1 — narrow corridor anticipation and impossibility certificate

Parent df9638e4c1208d6253cb8665ba3527b639968c68. QA 46710680150:
10/10 workflows, 793 tests per Python runtime. Stress gate FAIL (4/6).
Both narrow-closing cases stop at 98/120; pair 1,3 has 12/12 conflicting
options. All other committed audit metrics zero. No promotion.

The immutable front/rear manual vehicles start 49000 mm apart and close
350 mm each 50 ms. The automatic car starts between them. Its allowed
offset is <=1800 mm; manual vehicles stay at zero, and inclusive lateral
contact threshold is 2100 mm. Continuous collision-free motion cannot
change order. At integer boundaries strict longitudinal clearance on
each side needs 5301 mm, total 10602 mm. At tick boundary 109 the gap
is 10850 mm; at 110 it is 10500 mm. Thus at most 109 complete safe ticks
are possible under these exact fixed commands and strip constraints.
This is not a real-world inevitability claim. No change to original
stress criteria, scenarios or thresholds; even reaching 109 leaves FAIL.

Add optional causal midpoint speed request for green, narrow strips
bounded by a closing centred manual pair. Uses current manual proposals,
not future calendar or offline certificate. Same lateral request,
acceleration ellipse, hard collision check, node budget, and manual
authority. Wider strips and non-green requests pass through unchanged.
Offline certificate is narrowly scoped to constant-speed integer advance,
no boundary-car commands, initial ordering and valid geometry.

Independent JS scalar longitudinal calculation with 1000 ms midpoint
response obtained 109 safe ticks in both weather conditions; this is
not integrated Python or CI evidence. Tests compare actual candidate
against guard, require upper bound attainment, verify certificate via
original manual runner, and add two feasible independent controls
(rear 24000 mm/s). Original scenarios remain frozen. Existing default
unchanged; no merge. Local terminal returned ClientError this turn.
