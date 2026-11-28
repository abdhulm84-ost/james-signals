🔧 BUILD WRAP — v13 IMAGE CREDIT REPAIR (D166), PIPE RESTARTED

WHAT IT FIXES: a screenshot-read credit now gets the same chain-mid repair as text credits. Msg 4685's ticket misread the credit as 0.2 against a real mid of 8.2 — the old guard only checked TEXT credits, so the misread rode through. Now any image-sourced credit drifting >25% from the chain mid gets repaired to the mid (with the loud CREDITFIX record). Verified live: the chain said 7.05-8.2 for that spread all along.

SCOPE NOTE: one red in the first run (chart-guard) narrowed the fix correctly — card-only credits keep their old path; only image credits get the new treatment.

SUITE: 1417 checks 0 fails → v13-image-credit (0c7eb00) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v12.1-d163-refined.

Tonight's total: D162, D163 (+fix-up), D164, D165, D166 — five defect fixes + the fill-gap review. Tags v1→v13. TL4685 fills at the open (the real price, not 0.2).
