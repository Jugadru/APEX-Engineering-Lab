# REV5 — independent strip audit and narrow rear reach
REV4 (01fa7a31d4240ce6ed5505831f9aa46f27f6ce92) passed all 10 workflows,
737 tests per Python 3.10/3.13, with zero focal pair-ticks, zero envelope
conflicts and 35 retained global pair-ticks. Eight original traces preserved.
No completed return in those 120-tick cases.

REV5 is an optional straight-strip challenger derived from yellow_prepare.
It activates bounded throttle headroom and a constant-speed rear matching
target only under green, observed rear threat and insufficient width for the
existing 3 m maneuver. It bounds the target by forward projected clearance.
It does not change existing policies, margins, car size, flags, frozen cases
or manual authority. This is not a full reachable-set or multi-agent solver.

Independent 240-tick four-car fixtures start near the finish line. A fixed
manual rear car travels at 45 m/s; focal begins at 20 m/s with 60 m gap.
Other peers are distant. Dry/wet wide strips exercise escape and return;
dry narrow strip compares anticipatory reserve with yellow_prepare.
Wet narrow is a retained diagnostic; no zero-contact claim for impossible
constraints. Unannounced safety car is explicitly checked for conflict.
All eight original samples also undergo exact pair/tick identity comparison,
not merely total counts; pair authority is recorded for remaining contacts.
A contact between two fixed manual agents is unavoidable by the focal
controller under fixed commands, not proof of real physical inevitability.
Other contacts remain unresolved unless proven otherwise.

New test results pending CI; no release or merge. Local Python remains
unavailable. No changes to prior 45 criteria or test files.
