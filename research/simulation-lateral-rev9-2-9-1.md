# REV9.2.9.1 — longitudinal opening challenger

Parent ac2eca8f97c2cf6f68746fa2e289b2e10c896df2, QA 46736359789:
10/10 workflows, 801 tests each on Python 3.10/3.13. Strict release
report BLOCKED in both: frozen 7/8, stress 4/6, terminal return
INCONCLUSIVE, oriented integration and post-merge NOT_RUN. 45 legacy
criteria per group PASS, clear-return 2/2 and negative controls 4/4.
Five cars held offset across dry-2 and both sandwich-wrap cases.

Add opt-in green-flag opening search only for stationary lateral offset
beyond the warning margin, with a projected return blocker. Compare
baseline desired target with +/-8000 mm/s targets, forecast acceleration
bounded hold up to 40 ticks, sample every 5, then entire return with
constant forecast speed and existing reserve/margins. Swept periodic
bounds against observed peer speed and lateral-step projections.
Only propose first acceleration-bounded speed when predicted opening
is earlier than baseline. No future event access, no manual overrides,
no new hard geometry, no hard speed cap in green. Existing joint solver
remains authoritative. Not a complete trajectory optimizer or guarantee
of safe future motion; may produce excessive caution or speed changes.
Candidate is not installed into the strict gate. Old policy retained.

Four new tests cover isolated mirrored/wrap observations, two independent
episodes, frozen diagnostic outcomes and adverse strict regression.
Report actual final offsets rather than assert improvement before evidence.
Original strict gate remains unchanged, including 109/120 narrow bound,
85/120 fixed-manual episode. Local terminal invocation returned ClientError.
No integrated local tests; CI must validate new code. No promotion or merge.
