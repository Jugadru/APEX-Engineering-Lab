# REV9.2.8.2 — integrated evidence before final audit

Parent cac8dbaf878f4710b1d6c700c43a0b477545b906, QA 46715361599:
10/10 workflows passed, 797 tests each in Python 3.10 and 3.13.
Both narrow stress cases reached 109/120, the independently checked
fixed-boundary upper bound, rather than 98/120. The two new feasible
controls passed all 120 ticks. Original stress gate remains FAIL.

Add an offline integrated report for the selected narrow policy across
all 8 frozen and 12 original adverse cases. Strict status preserved;
diagnostic manual continuation explicitly separate. Verify fixed manual
contact against independent runner and Fraction oracle. Include scoped
narrow corridor certificate and terminal return observations (including
peer gaps, current requests, projected blockers and duration). Terminal
return evidence is not a proof earlier or alternative return was
impossible. No new controller behavior, no weakened thresholds,
no scenario changes. Retain all previous tests. Distinguish COMPLETE,
verified immutable manual contact, certified corridor bound, domain
failure and unresolved failures. Full strict stress gate stays FAIL
if incomplete even with a certificate. Negative controls not release
passes. No claim that all 45 original criteria are satisfied. No merge.
Local Python 3.13.5 and /mnt/data accessible; direct git ls-remote fails
DNS. No integrated local tests. New CI must verify reports.
