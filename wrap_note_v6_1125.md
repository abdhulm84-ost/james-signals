🔧 BUILD WRAP 11-25 — v6 TAGGED, PIPE RESTARTED

SUITE: 100/100 GREEN → v6-d157-d159 (6b44939) → pipes killed + Startup VBS restart → PREFLIGHT OK

THREE FIXES (the 11-24 session finds):
1. D157 NO SILENT MESSAGES — msg 4594 ("35%") was processed and left zero rows. ledger_row now tracks every msg id; the dispatch writes a SILENT row if nothing logged after parse. No message can vanish again.
2. D158 NAKED-PAIR REFUSAL — "Selling QQQ 637C n 638C" booked as a vertical (both legs SELL = undefined risk, no stop) — twice, closed by hand. Now all-sells packages are refused at entry (🛑 NAKED PACKAGE push + PARKED). Real verticals/condors (buy leg present) unaffected.
3. D159 DATE-WORD GUARDS — "for today" false-alarmed the D151 expiry guards (they only knew 11/24 forms). One _DATE_STATED regex now sees today/tomorrow/tonight/weekday words + M/D + ISO. The alarm keeps its meaning.

ALSO IN v6: test_settle_rut D40 fixture pins (dynamic past dates; the 3-day rule keys on expiry age).

ROLLBACK: git checkout v5-target-done (or flow_exit_enabled=false for the flow-exit switch)

PIPE: LIVE [LIVE-PAPER], 0 msgs to recover, 1 open position (TL4610 settled side tracked). Pattern guard 2.51x HELD. Next session = first live proof of D157-D159.
