# REV9.2.9.4 — reservation-aware broad phase

Parent ff0099226d1e6a07144fb86c569f39723ce53111:
10/10 workflows success, 810 tests on each Python, 22 episodes and 2144
frames identical per runtime between cached and uncached planners.
QA 46782770476. Paired integrated timing 3.198552227 -> 3.106297072 s
(3.10), 1.4184654 -> 1.398947019 s (3.13). Indicative gains only.
Five incomplete returns remain. Strict gate remains BLOCKED.

The observed-speed broad phase can skip an accelerating reserved peer
before its actual forecast is inspected. Example: focal stopped at
3000 mm offset, peer 60 m behind at 10 m/s, reserved target 18 m/s.
An isolated arithmetic reconstruction shows a preventive margin conflict
at tick 67, while the old observed envelope is rejected by broad phase.
This is not an actual committed collision.

Fix: retain the observed broad phase only for peers without reservations.
For reserved peers evaluate both existing observed bounds and reserved
segments (including extension), no changed margins or physical solver.
Add tests with valid accelerated trajectories, slow non-conflicting
controls, mirrored sides, periodic wrap and short reservation extension,
cached/uncached. Existing full regression and diagnostic tests retained.
No priority or trajectory optimization change in this revision; assess
effects before further changes. Local container unavailable (ClientError).
No integrated local tests, no merge, no release.
