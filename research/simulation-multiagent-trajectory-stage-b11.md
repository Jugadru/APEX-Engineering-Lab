# Stage B1.1 — rolling suffix renewal and visible behavioral check

Parent 59d6993e845231b2e7eaeb7c48d9c3fd54edb33b. Real native run 47127199509:
both Python jobs passed four tests each and executed all 32 comparisons.
19/20 original comparable; wet sandwich 2 recovered, 3625 -> 0 mm,
120/120; dry sandwich 120 -> 105 ticks, pair [1,2] nine of nine
discrete combinations blocked by contact; dry-2 unchanged 2895 mm.
Additional 12/12 comparable and strict complete, two residuals
2500 mm unchanged. Seven new plans, 342 suffix ticks, six invalidations.
Original QA 47127199180: Python 3.13 853 tests, 557.790 s,
one historical early-return failure; Python 3.10 cancelled.
No promotion.

Dry sandwich consumed a 100-tick plan before stopping at 105.
Temporal association, not proof of cause. Renew starting when <=40 ticks
remain, retry on the existing 10-tick cadence; retain valid suffix if
renewal fails. Expiry/invalidation itself triggers planning even if
centred. Independently verified nominal reference continuation may
be stored for rolling handoff. No actual future information, no
episode-specific horizon or scenario-specific tuning.
Renewal interval experimental, additional compute expected. May fail
to resolve dry sandwich or regress wet; only actual CI can decide.
New unit control tests retention of a still-valid suffix on renewal failure.
Add counts of renewal, accepted renewal and retained suffix to audit.
Add explicit strict behavioral acceptance job after evidence collection
and artifact upload; both runtime reports bound to exact commit and
checked for original and prior-adverse comparability, full return,
individual nonregression, improvement, replay and strict additional
safety. Fails visibly when these criteria fail. This is not the
complete release gate. Existing QA and criteria untouched.
Container ClientError; new tests and audit NOT_RUN at publication.
