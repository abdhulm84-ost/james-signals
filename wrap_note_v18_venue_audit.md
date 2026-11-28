🧾 CORRECTION to MORNING REVIEW 1128 — venue-verified (Tradier orders/positions audit)

1) TL4696 (SPXW 7225/7260) is NOT stuck — it is a WIN. The close FILLED at
the venue (order 42130565: buy_to_close 7225 + sell_to_close 7260) @ 14.20.
True result: 25.70 credit kept − 14.20 = +$1,150. The book missed the fill:
the D137 cancel returned HTTP 400 on an ALREADY-FILLED order (misread as
"stays resting"), then every retry hit a flat position → "close rejected".
Reconcile: book TL4696 closed @ 14.20.

2) TL4715 is NOT the vertical the book records. The venue holds a NAKED
SHORT PAIR — fill order 42123691 shows BOTH legs sell_to_open (7305C +
7340C), credit 16.20. The combine path stored single-letter leg codes
('b' on 7340) that the order builder did not recognize → it SOLD the buy
leg. Real risk was UNBOUNDED (book believed max −$1,880; true worst case
≈ −$13,880 at SPX 7400). Every close attempt sends sell_to_close on legs
we are SHORT → venue rejects — that is the real rejection reason. Expired
0DTE: if the SPX settle print is below 7305 both expire worthless →
+$1,620 kept. Verify the settle print, then book.

3) TL4709 stands as booked (−$205) — both its orders carried the correct
4 replica legs and filled. But the exit fill 15.50 contradicts his own
msg 4750 ("65% on rut bear calls") at the same minute: on his prints the
replica was worth ≈ 6–10 to buy back. The sandbox RUTW chain sat above
the real tape — we have no RUTW quote route at all ("no spot for RUTW",
the same hole that parked his winning 4747). Same trade on his prices ≈
+$350 to +$750; held to expiry ≈ +$850 to +$1,150 (est., anchored on
his 65%/85% claims).

CORRECTED DAY (Fri 11-27 half-day): +$452.32 booked + TL4696 +$1,150 =
+$1,602.32, plus TL4715 settle pending (≤ +$1,620). Week ≈ +$3,758.

Weekend fix proposals (not built — for review): D172 combine leg-
normalization + order-side assertion (naked-pair gate must run on the
combined result); D173 close-loop fill-miss (cancel HTTP 400 → check
STATUS first; a filled close must be booked, never retried); claim-vs-
mark exit guard (his "+65%" vs our "-15%" mark = stop the close);
RUTW fail-closed (no spot → no entry); stop-check bad-print band (a mark
above spread width is impossible).
