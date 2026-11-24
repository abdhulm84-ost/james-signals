🚨 POST-CLOSE REPORT — what traded after 4573, and one defect caught red-handed (D151)

AFTER THE REVIEW (market-close window):
• 4574 "we took Bear calls n made nice gains" → narrative exit (no position) ✓
• TL4551 (unfilled bull-puts rest) → clean 6h cancel at 20:30, $0, no phantom ✓
• Shadows settled at expiry: SIM4548 +430 / SIM4550 +435 / SIM4560 +550 "ack cost us" — but see below: two are the fill->post lag class (his entry prices no longer existed), one duplicates a structure we already held.
• **TL4567 stop FIRED at 21:15 (mark 15.50 >= 11.20) — closes still unfilled** (the anchor caps buy-backs at width 15.0; market above). Bound: -$700 max. 3 days to 11/27 — holding keeps the recovery chance, closing at width = the same max loss, so the retries continuing is CORRECT.

THE DEFECT (D151, root-caused from the ticket image):
His 4568 text said "collect $705 for 11/24". The image ticket's "Expiration dates" line was CUT OFF (verified on the actual jpg). Vision returned null; the next-Friday FALLBACK silently booked 11/27. The text twin with the REAL date was deduped as a resend. His exit "today's n tomorrow" scoped on our wrong date and kept it.
Numbers: his real 11/24 contract settled a FULL-CREDIT WIN (SPX 7,246.90 < 7,290); his take-gains at 19:08 would have been +$500 for us; instead the wrong-date position rides at ~-$700 bound.

FIXED (3 layers, all alert-class):
1. Vision prompt: expiry ONLY if FULLY visible — NEVER guess (the tracker's t-series rule, now here).
2. Next-Friday fallback: ⚠️ EXPIRY GUESSED push + ledger + trade flag on every guess.
3. Resend text-vs-booked expiry mismatch: ⚠️ EXPIRY CONFLICT push + ledger.

Day total (with the mark on TL4567): +$510 realized, one width-bound position open. D151 guards 8/8; full suite running; pipe restarts green.
