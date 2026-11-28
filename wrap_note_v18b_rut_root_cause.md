🔧 RUT ROOT CAUSE + TL4709 counterfactual revision (quote audit)

1) WHY EVERY RUT GUARD RAN BLIND — found it. _UND_QUOTE maps RUTW → "RUT",
but BlackBull's Russell symbol is US2000. Live test just now:
   _under_quote("RUT") = None (all three sources fail)
   BlackBull get_quote("US2000") = 2742.97 ✓
One-line map fix (keep the D133 band — BB once returned an SPX level for
RUT) restores spot for: the ITM guard, the far-strike guard, the close
anchor, and exit verification.

2) GUARD ASYMMETRY (code-verified): the ITM guard only runs on 2-leg
spreads (len(legs)==2). His 4747 vertical got PARKED on no-spot; our
4-leg replica SKIPPED the guard entirely and entered blind. It parked his
WINNER and let our LOSER in. Fix: any short structure needs spot.

3) TL4709 COUNTERFACTUAL REVISED DOWN — real print vs his claims:
BlackBull US2000 last print = 2742.97. Hold-to-expiry on the replica
(settle value ≈ 12.97 vs credit 13.45) = ≈ +$48 (a wash) — NOT the
+$850 to +$1,150 I estimated from his claims. The exit's real cost vs
holding ≈ $250, not $1,000+. His 65%/85% claims imply RUT ≈ 2734 at
12:43; the print implies ≈ 2743 at the close — the claims do not confirm
against the real tape either. The −$205 stands closer to a REAL loss.
Lesson upgrade: exit closes need a THREE-WAY check — his claim vs our
mark vs the real print — before any fill.

Weekend fix list for RUT (proposed, not built): (a) the RUTW→US2000 quote
map + band; (b) spot required for ALL short structures (replica included);
(c) three-way exit check (claim/mark/print).
