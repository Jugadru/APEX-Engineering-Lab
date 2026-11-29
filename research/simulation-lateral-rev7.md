# REV7 — width-adaptive lateral profile lattice

REV6 CI 46310822689: 10/10 workflows, 744 tests per Python runtime.
Frozen 8 samples: zero focal pair-ticks and zero envelope conflicts, 35
fixed-manual pair-ticks retained. Narrow wet: 11 pair-ticks vs REV5 18;
constant-peer conditional impossibility remains. Sudden SC: four flag
conflicts and zero physical envelope violations. Not homologated.

REV7 challenger adaptive_lattice retains REV6 and earlier alternatives.
The fixed 3 m target unnecessarily rejects intermediate widths where a
smaller offset still exceeds the unchanged 2100 mm pair contact threshold
and respects the existing 1200 mm boundary allowance. Enumerate discrete
symmetric ramp/hold/brake profiles with the original speed and acceleration
limits; choose maximum clearance then shorter duration deterministically.
Full-width profiles are identical to REV6. No margin reduction; no change
to original fixtures. Six new independent dry/wet width cases (7, 7.6,
8.2 m) compare contact counts, mirrored results and completed return.
All original tests and criteria retained. Benchmark frozen samples.

This is a bounded profile lattice, not online full 2D optimization. Other
agents remain centered; no real track curvature, yaw, repeated maneuvers
or sporting compliance for sudden flag changes. CI evidence required.
No merge or v0.10.7 promotion.
