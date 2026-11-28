🔧 BUILD WRAP — v10 LEG COLLISION (D163), PIPE RESTARTED

WHAT IT DOES: a new order can no longer die at the venue on our own open position. If a leg would open the OPPOSITE side of a contract we already hold (sell what we're long, buy what we're short — same expiry/strike/right), the door skips it with a 🛑 LEG COLLISION note naming the trade id, and parks it (the counterfactual settles for free). The venue's answer ("Sell short order cannot be placed while you have a current long position") now arrives BEFORE the order, not after.

Incident fixed: msg 4671's 7200/7210 died because our TL4670 held the long 7200C wing — his trade went +85% while we discovered the rule at Tradier. 10 minutes later the stop freed the wing and the same order would have placed.

SUITE: 1396 checks 0 fails → v10-leg-collision (4bfcf6b) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v9-exit-scope.

Tags v1→v10. Weekend review queue unchanged: park lane + graduation, his mental mode, BB lane, debit/credit exit scoping. Book FLAT.
