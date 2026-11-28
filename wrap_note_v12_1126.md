🔧 BUILD WRAP — v12 COMPOUND ENTRY (D165), PIPE RESTARTED

WHAT IT FIXES: a message that carries BOTH an entry and its exit plan no longer loses the entry. Msg 4684 ("Sell SPX 7225C n Buy 7240C n collect $815 for 11/27 - Put a Limit order at 20% to buy back") died as an exit — the "buy back" verb ate it and his 15-lot ran while we took nothing. Now the entry wins and the buy-back becomes its target (20% plan on an 8.15 credit = exit at 6.52, managed automatically). Pure closes ("Sell to Close X…", "buy back at $450", bare exits) stay exits.

SUITE: 1412 checks 0 fails → v12-compound-entry (f866607) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v11-bb-brackets.

Tonight's five fixes: D162 (exit scope), D163 (leg collisions), D164 (BB brackets), D165 (compound entries) + the fill-gap review (nothing to fix). Tags v1→v12. Book FLAT.
Weekend queue: park lane + graduation review, his mental mode, debit/credit exit scoping.
