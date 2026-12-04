# REV9.2.9.5 — dynamic maneuver priority challenger

Parent de6150ee5dfc8bf56c8c2602b7d4cf00315b6b0d:
QA 46858745759, all ten workflows pass, 812 tests per Python.
Both reservation regressions pass. 22 cached/uncached episodes and 2144
frames equivalent per runtime. Four isolated controls centred.
Remaining offsets dry-2 -2895 mm, sandwich dry 680/2610 mm, wet
765/2860 mm. Strict gate still BLOCKED; no new automatic contacts.

Add overridable ordering hook; default remains canonical. Challenger
prioritizes inward active RETURN, other RETURN, CREATE_GAP, displaced
waiting cars and centred cars. Within phase use observed waiting age,
absolute offset and stable ID. Manual cars remain untouched; non-green
and narrow corridors preserve canonical order. Reservations, margins,
joint solver and all physical limits unchanged. No claim of fairness or
global optimization. Each replay gets an independent controller instance.

Test priority order, both weather and lateral signs, all 8 frozen and
12 adverse episodes. Preserve all metrics, completion and already
centred cases. Report improvement and full-return gates separately
from functional test success. No promotion, unchanged original strict
gate. Local terminal returned ClientError; new integration NOT_RUN
until CI. No assumption that dynamic ordering fixes late returns.
