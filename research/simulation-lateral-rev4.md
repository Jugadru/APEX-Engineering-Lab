# REV4 — observed-yellow preparation (experimental)
Baseline: REV3 316314102f9bc9a437f2716af6873eb5557695a2, QA 46297369836.
Both Python versions ran 736 tests each; exact and reserve have zero focal
pair-ticks, 35 global pair-ticks, and three envelope conflicts at yellow
to safety_car transitions (dry 0/1/3, ticks 67/63/77). Their speeds before
transition were 20874/23263/25282 mm/s; the physical lower bounds were
20574/22963/24982 mm/s while the imposed cap was 20000 mm/s.
Precaution has two initial envelope conflicts and a permanent 20 m/s cap;
not a production candidate. All three alternatives have no completed
returns in the eight frozen runs.

Optional yellow_prepare uses exact search and prioritizes the existing SC
speed as a soft target only during observed yellow. Actual legal caps,
geometry, physical envelope, manual commands, event calendars, previous
variants and all 45 legacy criteria unchanged. Collision count outranks pace.
No future calendar knowledge. Abrupt unannounced SC may remain infeasible.
New strict paired experiment: all eight originals, zero focal pair-ticks,
no global pair-tick regression, zero envelope conflicts and zero
replay/oracle/flag/manual/bounds violations. Report failures before assertion.
Timing: one paired wall-clock observation including audit/reference streams,
not a production tick benchmark.
Local Python and terminal returned ClientError. Native tests NOT_RUN locally.
New Python implementation pending CI execution at commit.
No promotion or merge. Remaining: independent adversarial cases, safe
return, track geometry/yaw, multi-agent lateral motion, grip calibration,
24-car validation, benchmarks and post-merge gate.

Concept references (no imported code):
- Frenet: https://publikationen.bibliothek.kit.edu/en/1000022393
- MPCC: https://github.com/alexliniger/MPCC
- CBF-QP: https://authors.library.caltech.edu/records/8mycm-8vt19
- Lattices: https://publications.ri.cmu.edu/kinodynamic-motion-planning-with-state-lattice-motion-primitives
- CCD: https://box2d.org/documentation/md_collision.html
- RVO2: https://github.com/snape/RVO2
