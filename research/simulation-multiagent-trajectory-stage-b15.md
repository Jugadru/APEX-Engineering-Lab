# B1.5 — early settled-return challenger

Parent 4c255b03b51843c82ac3c941348668cde712c2b7. Actual B1.4 native CI 47153868706:
12 scoped tests per runtime, 32/32 comparable, no individual regression
versus B1.3. Original 4/5 recovered, 2545 mm residual. Additional wet
transition mirror cases each 1250 -> 600 mm, 120/120 ticks. Combined
12310 -> 3745 mm (-69.6%). Strict job 144426032513 red only for full
return in original and prior adverse. Full QA still red. No promotion.

B1.5 tests early permanently settled centering rather than another
horizon increase. B1.4 runs as first choice; when a displaced auto is
observed, explore bounded schedule/velocity alternatives. Per-car
nominal reference or B1.4 candidate imposes the existing lateral
cost bounds; accept replacement only if settled time and all existing
cost components are individually non-worse and at least one improves.
A nominal forecast with no complete reference uses the same witness
requirements. No actual future information, no special case ID or
episode endpoint. Original checks and terminal reserve unchanged.
Separate candidate and predecessor reports on all 32 original and
previously investigated adverse cases, both runtimes; gate additionally
compares directly to B1.4. Two targeted tests. More candidate
generation is a cost tradeoff, not proven performance gain.
Local command returned ClientError. New code and evidence NOT_RUN
at publication. Candidate not accepted until native checks establish
behavior; if no progress, reject it rather than automatically tune
parameters further. Keep all prior variants and original strict gate.
