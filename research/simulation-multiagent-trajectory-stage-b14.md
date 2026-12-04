# B1.4 — observed neutralization challenger

Parent ad9c3d589cb4e07ff5891586898d3cfdaf558c35; actual B1.3 CI 47144234399, both
Python versions 10/10 targeted tests. Original 20/20 comparable,
4/5 held recovered, 9810 -> 2545 mm (-74.1%), no individual
regression versus original gate. Dry sandwich restored 120/120,
wet sandwich still 120/120; both fully centred. Dry-2 car2 -2545/65
(previous -2895/30). Additional 12/12 strict complete, two wet
transition residuals 1250/20 each unchanged. Strict behavior job
144390852328 failed only original_full_return and
prior_adverse_full_return. Engineering Lab QA still failed.
10/12 workflows successful. No release.

Remaining cases include neutralization transitions. B1.3 eligibility
excludes yellow/safety_car, which is a concrete limitation, not yet
proven causal. Test an opt-in B1.4 subclass that extends only flag
eligibility, keeping trigger, forecast, terminal reserve, all actual
caps, non-green crossing rules, manual commands, and exact original
solver. Preserve B1.3 defaults and rerun both B1.3 and B1.4 on all
32 unchanged cases. Compare to original and explicitly fail the
behavioral check if any B1.3 terminal individual or comparability
regression. Two targeted tests for scope, cap and existing negative
controls. No relaxation of actual gates or horizon. No robust claim.
Runtime command attempted locally returned ClientError; new tests
and comparisons NOT_RUN. Experimental decision: extend neutralization
eligibility rather than another parameter sweep. No merge/promotion.
