# Recovery REV9.2.3 — prepared tick-local contact kernel

REV9.2.2 SHA 986f7bc696cd95b6e916a09caf96c4b330c62081; QA run
46524214380 passed 10/10 workflows, 771 tests per Python runtime.
2507 exact pair cases (360 hits, 303 interior), 11280 batch pair checks
per runtime, identical frames and improved audit time in all 32 measured
architecture/runtime/sample combinations. All eight frozen episodes still
terminate early; no release gate pass.

New opt-in kernel="prepared" caches integer advance, endpoints, validated
motion and directional gaps only within one plan invocation. Geometry cache
uses actual integer endpoint, not speed; distinct speeds may round to the
same displacement. Original validation occurs before insertion, including
protection against bool/float key aliasing. Uses REV9.2.2 exact integer
boundary event calculation. Reference path always calls the original
Fraction oracle; default kernel and prior alternatives unchanged. No
change to graph, option order, budgets, dimensions, flags, or constraints.
Existing pair compatibility cache remains unchanged.

Tests: cache lifetime and invalid inputs, 320 seeded plan comparisons
with original and reference, independent 4/24-car full episodes, all eight
frozen samples for both search variants. Alternate repeated measurements
on the same integer audit, report medians/raw values and exact frame
equivalence. A small number of actual contact checks after graph pruning
may make caching unnecessary or slower; do not select without evidence.
Local terminal invocation returned ClientError; CI required.
No merge, promotion or claim of resolving tactical anticipation.
