# REV9.2.9.5.3 — rear-protected return recovery challenger

Parent 32bdcdb224531457077ad283b79dbed58e42962a.
User local diagnosis: 2/2 tests pass. Exhaustive one-tick integer pair
domains at dry-2 tick 65 (2,3): 4370/4370 conflict; sandwich dry tick
80 (1,3): 7939/7939; wet tick 80 (1,3): 2593/2593. Total 14902.
Manual car 3 immutable. Rear gaps 5371,5629,5471 mm; auto lateral
offsets -1150,950,1050 mm. Baseline completes each 120 ticks.
This rules out merely enlarging the failed tick speed/step lattice,
not a proof of impossibility at earlier states.

Add opt-in rear contingency shield for novel early plans. Retain original
settled plans and cooldown. Forecast manual rear upper progress with
300 mm/s per tick acceleration bound; conservative ego forecast uses
min(path speed, observed rules' safety-car speed) through return, reserve
and additional lateral escape time. No change to actual green cap,
manual controls, solver, scenario or margins. Revalidate active early
plans; if a rear veto invalidates one, request acceleration-bounded
escape rather than continuing a stale reservation. Scope is a forecast
heuristic, not unconditional guarantee under new manual actions/flags.
 
Existing rejected early-return test and assertions intentionally remain
unchanged; CI can stay red until true repair and acceptance. New challenger
has separate 20-case strict comparison, mirrored/periodic veto controls
and isolated returns. No claim of recovered cases before execution.
Local runtime ClientError; no local tests. No version advance or merge.
