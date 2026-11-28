🛡️ BUILD WRAP — v7 NAKED REPLICA (D160), PIPE RESTARTED

YOUR DECISION BUILT: "we can't skip the class forever — build cheap protection, okay to have -150 instead of a huge dent."

WHAT IT DOES: his all-sells pairs (like "Selling QQQ 635C n 636C") now trade AGAIN — bounded. One cheap wing per short leg turns the pair into two verticals:
• win: ~2/3 of the naked win (the wing premium is the insurance)
• loss: hard cap ≈ $150-200 per trade (was UNBOUNDED — the flip test showed -$3,671 on the same day's own range)
• 3+ sell legs still refuse (the venue takes 4 legs)
• no chain price = still refuses (fail-closed)
• naked_replica_enabled=false = instant rollback to the old refusal

EXAMPLE (Tuesday's trades redone): +$330 -> ≈+$200, +$228 -> ≈+$150; the flipped day -$3,671 -> capped ≈-$300 both.

SUITE: 1371 checks 0 fails (13 new in test_d160_replica.py) → v7-naked-replica (6ab2403) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v6-d157-d159, or flip naked_replica_enabled=false.
Next session = first live proof of D157-D160.
