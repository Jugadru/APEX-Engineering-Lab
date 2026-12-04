# REV9.2.9.5.3 — rejected forecast, cross-car interventions

Parent 72c07a2902ae77018ad16319fe7c4fceea670592.
User local holdout tests 3/3. All 12 complete, no contacts or other
invariant violations. However four two-auto transition regressions:
dry left/right 0 -> 2050 mm each, wet left/right 1250 -> 2320 mm
each. Aggregate 2500 -> 8740 mm, held 2 -> 4. Original tuning set
also regresses car 1 while recovering car 4. Reject dv150-nominal
as a production candidate. Original protected and baseline preserved.

Offline experimental intervention: two sandwich cases and four
two-auto transition cases, all four subsets of automatic IDs, 24
comparisons. Allow only chosen IDs to start novel early plans, never
change ordinary plans, commands, limits or scenario. Empty subset
must reproduce baseline physics exactly; full subset must reproduce
fixed candidate result exactly. Per-driver first early-active tick,
first physical divergence, final offset/step and spillover to drivers
whose novel plans were disabled. The experiment can isolate effects
of eligibility, not prove a globally optimal interaction policy.
Do not promote ID-specific selection or tune on these cases as holdouts.

New diagnostic and 2 tests, not executed locally (ClientError).
Existing rejected early controller remains failing its original strict
test. No version advance, no merge. CLI:
python3 -m engineering_lab.simulation_return_intervention --output /path/to/report.json
