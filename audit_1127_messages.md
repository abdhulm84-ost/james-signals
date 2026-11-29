# Message-by-message audit — US Fri 2026-11-27 (half-day)

Running log for the weekend collation. One section per user-fed batch.
HIS = his Robinhood book (screenshots); OURS = our venue orders + state.json.

## Batch 1 — msgs 4710 / 4711 / 4715

### msg 4710 — "Pl take gains on 20/40 bear calls" (SPXW 7320/7340 trim)
- HIS: −7 lots, avg credit 8.05, marked 6.45 → +$1,120 unrealized at the
  screenshot; the position is gone from his later list → he took the gains.
- OURS: we held NO 7320/7340. Our entry for it (TL4704, corrected @ 8.10
  via place.txt) was the resting order the D169 auto-combine CANCELLED to
  build the combined structure. Exit scope: "nothing FILLED matched;
  unfilled entries left (D67)" → $0, correct no-op. The D67 guard kept the
  4 pre-open unfilled rests out of the trim scope ✓.
- Capture note: the listener missed 4710; the gap-check recovered it at
  12:26:15 (~40s delay) ✓ self-healed.
- VERDICT: no error. Strategic note: the combine traded AWAY the structure
  he won on (+$1,120) and replaced it with the buggy naked pair (see 4715).

### msg 4711 — "Sell SPX 7310C n Buy 7325C n collect $620 to $630 for today"
- HIS: SPXW 7310/7325, −8 lots, avg credit 6.50, expiry 11/27 → +$920
  (the list screenshot; the position decayed 6.50 → ~5.35 into the close).
- OURS: traded as TL4711 with the WRONG EXPIRY — venue order 42123394 =
  SPXW**261204**C07310000 / 07325000 (verified at the venue), filled
  7.00. Text said "for today" (11/27); the image date guessed 12/04; the
  D151 conflict alarm fired but the wrong rest stood (correction-on-
  conflict NOT built). Closed 15:12 @ 7.30 (msg 4738 exit words + D137
  ladder + market-escape) → −$30.
- VERDICT: the expiry-guess class cost the trade AND the win. On the right
  contract the same entry decays ≈ +$85..+115/lot (his numbers) — instead
  −$30 on a week-long contract that barely moved. REPEAT of the TL4702
  pattern → tracker EXPIRY-GUESS.

### msg 4715 — "Sell SPX 7305C n Buy 7320C n collect $620 to $630 for today"
- HIS: SPXW 7305/7320, −8 lots, avg credit 6.35 → +$360.
- OURS: combined with TL4704's rest (D169: shared 7320 cancels, credits
  sum 14.3 → fill-rebased 16.2). Book intent = vertical (sell 7305 +
  buy 7340) but the VENUE order 42123691 = sell 7305 + SELL 7340 = a
  NAKED SHORT PAIR (both sell_to_open, credit 16.20). Book believed max
  −$1,880 (35-wide); true worst case ≈ −$13,880 at SPX 7400. All close
  attempts send sell_to_close on legs we are SHORT → rejected (the real
  rejection reason; the stuck loop). Expired 0DTE, NOT settled (old
  sandbox is assignment-blind): if the SPX settle print < 7305 → +$1,620
  kept. VERIFY the print, then book.
- VERDICT: structure WRONG at the venue (D172 leg-normalization). P&L
  pending the settle.

## Cross-check flags (batch 1)
- RUT CLAIM-vs-BOOK: his own list shows RUTW 2725/2740 = −$1,392 on 8
  spreads, while his channel claimed "65% then 85% on rut bear calls".
  Claims contradicted his book (at the screenshot moment). Our TL4709
  (same direction, the replica) lost −$205 on 1 lot = −$205/lot vs his
  −$174/lot. Both lost; his gains claims were marketing. The three-way
  exit check (claim vs mark vs print) would have caught it live.
- 7280/7315: his book holds −3 spreads (+$201); our venue never traded it.
  The shadow book tracked it (BOOK CLOSE msgs 4722/4728). Find the source
  message in the stream → tracker MISS-7280.

## Batch scorecard (batch 1)
- HIS: +$1,120 (trimmed) + $920 + $360 = +$2,400 (excludes 7280/7315 +$201).
- OURS: $0 (4710 correct no-op) + −$30 (4711 wrong expiry) + naked pair
  pending ≤ +$1,620 (4715, needs the settle print).
- Both gaps map to tracker items: EXPIRY-GUESS (4711), D172 (4715).

## Batch 2 — msgs 4717 / 4719 / 4720 / 4722 (levels + claims + the pre-open exit)

### msg 4717 — "7285 target, If SPX breaks 7285, we will see much bigger drop to 7250"
- HIS: a conditional level. SPX was ALREADY below 7285 (7,242 at 09:45) and
  dropped through 7,250 to below 7,210 — the direction printed; the
  "breaks 7285" trigger framing was stale (the market never needed it).
  Attached T5 board: 5m -63 / 15m -60 (short-term bearish, consistent).
- OURS: LEVELS captured (7285 break_trigger + target), classified
  PREDICTION (no trade command) -> not traded; image content recorded.
- VERDICT: correct — a conditional level is not an entry. Settles on
  Monday's print.

### msg 4719 — the MK levels post (NDX bracket: bearish <26580 / bullish >26780)
- HIS: a forwarded analyst levels post (S1-S3/R1-R3 + the view lines), not
  his own trade instruction.
- OURS: the listener initially missed it; the gap-check recovered it (~40s,
  the second self-heal of the session). Levels + watch trigger stored, the
  bracket ARMED. The CFD crossed 26580 -> FIRED short 0.1 lots @ 26,573.2
  (the D164 chase guard: 0.026% past the trigger — inside the 0.4% band),
  ladder target S2 = 26,420 hit -> closed @ 26,420 -> +$15.32 (booked via
  the deal-history recovery).
- VERDICT: the full D164 cycle live: arm -> guarded fire -> second-line
  target -> profit. The BB mechanics proved end-to-end.

### msg 4720 — "US2000/RUT also dropping, it will move into gains soon"
- HIS: RUT was dropping (true — his book recovered -1,392 -> -952 -> -552)
  but his position never reached gains by the snapshots, and BlackBull's
  close (2,742.97) left his 2725/2740 vertical a loser at the close ->
  the claim FAILED at Friday's close (formal settle on Monday's print).
- OURS: classified PREDICTION -> not traded; chart recorded.
- VERDICT: correct handling. Claims-ledger flag: his THIRD RUT claim of the
  day contradicted by his own book (65% / 85% / "into gains soon").

### msg 4722 — "Pl book gains on spx bear calls in gains"
- HIS: booking gains — snapshot C: 7310/7325 +$1,320, 7305/7320 +$800,
  7280/7315 +$606, RUT -$552.
- OURS: D138 fast exit path -> EXIT class -> the scope matched only
  UNFILLED entries -> left alone (D67). At 14:12 UTC the market was still
  closed (the open 14:30) and every Friday entry was a queued rest — D67
  refuses to cancel/trim unfilled entries on a management command (the
  4271 lesson: that class once cost ~$3,560). The later msg 4738 exit (after
  the fills) closed TL4690/4692 as booked in batch 1.
- VERDICT: correct — pre-open timing + D67 by design, not a miss.

### Snapshot progression (his book, Friday morning)
| position | 4716 | 4721 | 4722 |
| RUTW 2725/2740 x8 | -1,392 | -952 | -552 |
| SPXW 7310/7325 x8 | +920 | +1,240 | +1,320 |
| SPXW 7305/7320 x8 | +360 | +680 | +800 |
| SPXW 7280/7315 x3 | +201 | +471 | +606 |

His visible book at snapshot C: +$2,174 unrealized vs our booked
+$1,602.32 (corrected) — both sides winning Friday; his bigger on the SPX
calls, ours on the TL4696 fill recovery.

## Batch 3 — msgs 4723 / 4724 / 4725 / 4726 (the claims + the plan + the ES status)

### msg 4723 — "7285 done, 30% to 40% on all Bear calls. We took double size for 7320/7340 n made nearly 35%..."
- HIS: past-tense gains claims. "7285 done" was posted 09:19 ET BEFORE the
  cash open — the overnight/early futures touched his 7,285 level (his
  level call validated; the formal settle still pending). The % claims are
  REALIZED-at-the-dip: he sold into the morning low (the snapshots show
  the marks rising into 14:13; his exits are the "Pl book gains" posts).
- OURS: the exit fast-path classified it EXIT (the D121 rule: "took" +
  "40% on") -> AMBIGUOUS EXIT (names no position) + D67 (1 unfilled rest
  excluded, pre-open) -> nothing filled matched -> NO TRADE. Correct
  outcome. Classify nit: a past-tense "we took double size... made 35%"
  reads as an exit command — harmless (the ambiguity refusal blocks it
  even post-open), but the past-tense/status distinction could tighten.
- VERDICT: correct handling; the claims recorded for the claims ledger.

### msg 4724 — "Waiting for a pull back to enter"
- OURS: watch trigger captured (the standing pull-back watch, same class as
  3634/3790 since Nov 13) + OPTION IDEA recorded ("no contract in text,
  recorded not filled") + the signal chart recorded. No order.
- VERDICT: correct — a re-entry plan becomes a watch + idea, never an
  entry (the plan class working as designed).

### msg 4725 — "Same time with ES Shorts" (his ES short chart: -1, +$837.50)
- HIS: he is short ES futures (his own position, +$837.50 on the chart).
- OURS: narrative -> not traded — the brain said "entry" but the TEXT gate
  overrode it (no options trade command) + futures are the skipped lane by
  directive. The image recorded.
- VERDICT: correct — we record his futures claims, never trade them.

### msg 4726 — "US 2000/RUT at Break even now, If it breaks Support, we will see nice gains"
- OURS: prediction -> not traded; captured for the settle (open row).
- HIS claim vs his book: "break even" while his snapshot (14:13) showed
  RUTW 2725/2740 at -$552 — optimistic (the 4th RUT claim of the day
  contradicted by his own book; the gauge data point).
- VERDICT: correct handling.

### Day-level note: the afternoon squeeze proved the exit layer
SPX V-shaped: the morning low ~7,208 -> the close 7,296.60 (+1.07% from
his 4737 ref). EVERY one of our bear-call exits fired at the DIP on his
words before the squeeze: TL4690 closed 10.80 vs ~15.00 at the close
(the exit saved ~$420), TL4696 closed 14.20 vs ~35.00 (saved ~$2,080).
The one position held into the squeeze (TL4715, the D172 leftover naked
pair) survived by 8.4 points (7,305 short vs 7,296.60 close) -> +$1,620
expected on the Monday settle. His "made 35%" claims = the same dip exits
— both sides booked at the low; the rally punished anyone who held.

## Batch 4 — msgs 4727 / 4728 / 4729 / 4730 / 4731 / 4733 / 4734 (the exit wave + the RUT correction)

### The messages (HIS vs OURS)
- 4727 "SPX below 7240, All SPX bear calls in gains": OURS = levels
  captured (7240:below) + narrative -> not traded. HIS = a status claim
  (SPX was ~7,240 at that moment — the morning dip, true). Correct.
- 4728 "Pl book gains on 7240/7260, SPX below 7232": OURS = the exit
  fast-path + the LIFECYCLE closed his book rows (7310/7325, 7305/7320,
  7280/7315 +1) + the level 7232:below + "5 unfilled entries excluded
  (D67)" -> no venue action (pre-open). Correct — his exits, his book.
- 4729 "2162 with ES short": OURS = narrative -> not traded (his ES claim;
  futures = the skipped lane) + the image's 7285 level recorded. Correct.
- 4730 "Expected a pull back at Open so closed them 35% to 40%...": OURS =
  the exit + the lifecycle TRIM (his ES entry) + "5 unfilled (D67)" -> no
  venue action. HIS = he closed 35-40% at the open (his words). Correct —
  and his "expected a pull back at Open" = the V-shape he traded: the dip
  THEN the rally; he sold the dip. Correct.
- 4731 "Book gains on rut bear calls": OURS = the exit fast-path + the
  lifecycle closed his RUT rows (2655/2665 old + 2725/2740) + "1 unfilled
  (D67)" -> no venue action. The vision parsed his position shot: credit
  8.71, qty -8 (the FULL RUT position — see the correction below). Correct.
- 4733 "RUT/US 2000 - Nice drop of 20 points": OURS = narrative -> not
  traded + the image's RUT levels [2726.0, 2748.0] recorded. Correct.
- 4734 "100 points drop on SPX on this new reversal alert...": OURS = the
  reversal-alert screenshot recorded ("SPX500 5: ALL-TF REVERSAL" — the
  MK-class signal chart he references); no trade command. Correct.

### THE CORRECTION — his RUT claims were accurate
The position shot (4731) shows avg credit $8.71 x 8. The value path is
then consistent end to end: -1,392 (value 10.40, pre-open) -> -552 (9.40)
-> "65%" (3.05 at 12:40) -> "85%" (1.31) -> ~4-5 at the close (the
US2000 charts ~2,726-2,735; BB's 2,742.97 = a late/thin print, same
ref-quality issue). MY batch-1 and batch-3 verdicts ("claims contradicted
his book") were a TEMPORAL comparison error — the snapshots were 09:02-09:13,
the claims at 12:40+; the position moved 6+ points between them.
- HIS RUT realized: trim 80% at +65%, the rest at +85% ~= +$4,700-5,100.
- OURS: the stale-fill trim = -$205. Per-lot exit gap ~= $815/lot.
- With D175 (the true spot for the anchor), the same exit would have
  capped near 5-6 -> +$700-800. D175+D177 swing this class ~$1,000.
- Claims ledger: the RUT chain (65/85/into-gains/break-even) = ACCURATE.

### Batch 4 scorecard: 7/7 correct handling (claims/status -> no trade,
D67 pre-open refusals, narrative/prediction classes all working).

## Batch 5 — msgs 4735 / 4736 / 4737 / 4738 / 4739 / 4742 / 4743 (the MK signal + the big exit + the two parks)

### msg 4735 — MK signal "buy SPY 726P at 5 for 11/27, Targets $6/7.5/9.5, SL 2.5"
- HIS: the SPY put signal (entry 5.00; the first target $6).
- OURS: TRADED — O1795791210: SPY 726P, qty 1, entry 4.77 (a better entry
  than his 5.00), target hit (mark 5.99 vs our 5.72 = his +20% mapped to
  our entry) -> exit filled 4.91 -> +$14. The exit landed at the long-
  single band floor (0.70x mark) on a fast tape: our target 5.72 vs the
  fill 4.91 = ~$86 of the target left on the table (the band is 30% wide).
- VERDICT: correct trade; exit-quality observation (the long-single close
  band may be too wide on fast tapes) — for the weekend exit thread.

### msg 4736 — "1st target done ✅ -MK"
- HIS: the signal service's TP1 update on the SPY put ($6 hit).
- OURS: informational -> no trade (our position was already closed at
  4.91). Correct.

### msg 4737 — "20 points drop on RUT/US 2000 after all 4 MTF reversal..."
- OURS: prediction -> not traded; ref SPX@7,219.30 captured; settled
  WRONG on Saturday's run (SPX closed 7,296.60, +1.07% — the rally after
  his message). Correct handling; the claim scored.

### msg 4738 — "SPX below 7210, If anyone holding any Bear calls, Pl book gains on all of them"
- THE DAY'S EXIT EVENT: OURS closed four positions at the dip —
  TL4690 +$110, TL4692 +$510, TL4696 +$1,150 (the close that the book
  missed — the D173 incident), TL4711 -$30 = +$1,740 net on this one
  message. HIS: his dip booking (the same low). Both sides sold the dip
  before the +1.07% afternoon squeeze.
- VERDICT: correct — the exit layer's best single message of the week.

### msg 4739 — "UNG 10C at 0.25 for 12/2" (the ticket)
- HIS: bought 5x UNG 10C @0.25 avg (the ticket FILLED 09:21:54), held for
  Monday ("Holding PDD and UNG").
- OURS: PARKED by the chart-guard — a FALSE park: the ticket's date
  "12/02" and price parsed as strikes [10, 12, 2] -> "2 beside a median
  of 10". THE D178 INCIDENT (fixed Saturday: a date after a written
  strike+right is the expiry).
- Counterfactual with D178: we'd have bought qty 1 @~0.25-0.26 (exp
  12/02), held over the weekend — the outcome lands Monday (his carry).

### msg 4742 — "Sell SPX 7260C n Buy 7275C n collect $710 to $720 for today"
- HIS: his -8 @7.45 (the shot shows the mark 6.65-7.10 mid-morning) — he
  booked it at the dip like everything else (his exit wave) — his
  realized on this structure ~= +$4,000-4,800.
- OURS: PARKED by the D163 leg collision ("s7260c vs open TL4696") — but
  TL4696 was ALREADY FLAT at the venue (the missed fill, D173): the book
  held a phantom long 7260C and refused a trade the venue would have
  accepted. THE D173 CONSEQUENCE: the phantom blocked a real entry.
  With D173's fix (live since Saturday) the book would be flat -> no
  collision -> we take the trade.
- VERDICT: the gate behaved as designed on the data it had; the ROOT is
  the D173 phantom (Monday's reconcile fixes the book).

### msg 4743 — "Book gains"
- OURS: the exit wave's tail — the close attempts on TL4696 (already
  filled) and TL4715 (rejected all day: the D172 close-side bug — the
  sell_to_close-on-shorts, fixed Saturday).
- HIS: his final dip booking. Correct handling.

### Batch 5 scorecard
- OURS on the batch: +$14 (SPY) + the 4738 exits +$1,740 = +$1,754.
- 7 messages: 1 trade (correct), 1 prediction (scored wrong), 2 parks
  (1 false -> D178 fixed; 1 phantom-blocked -> D173 root), 3 exits/
  informational — all per design.
- THE MENTAL-MODE PATTERN (for the weekend item): his playbook is now
  fully visible — pre-positioned bear calls -> book at the FIRST dip ->
  "waiting for a pull back to enter again" -> re-enter. He sold the V-
  bottom everywhere; we sold it too (his words as our exits). The gap
  that remains is the entries he takes on the pullback that we only
  watch (the pull-back watch + the COPY-BOOK proposal).

## Batch 6 — msgs 4744 / 4745 / 4747 / 4748 / 4750 (the funded trade + the lottos + the RUT trim)

### The statement screenshot — checked: it is HIS, not ours
The broker table (Account TEO49597, SPX NOV 27 7265/7275, -1/+1, total
-35.00) matched our sandbox account check = FALSE — it is JAMES's FUNDED
account (msg 4744 says "Funded - 1C" — one contract). His fill: short 10.4
/ long 6.5 = net credit 3.90, marked -35 mid-trade.
OUR venue order 42138191: FILLED, avg_fill 4.70 (legs 14.5 / 9.8) — our
book's entry 4.70 VERIFIED against the venue ✓ no book error. Comparison:
we got a BETTER credit than his funded account (4.70 vs 3.90 = +$90/lot).

### msg 4744 — "Sell 7265C n Buy 7275C n collect $380 for today - Funded - 1C"
- HIS: the funded-account 1-contract spread at 3.90.
- OURS: TRADED — TL4744, qty 1, entry 4.70 (venue-verified), stop 6.58
  fired on the mark 7.10, escape fill 4.40 -> +$30 (the fill beat the
  mark, D129 divergence 38% noted in the morning review).
- VERDICT: correct; our entry better than his.

### msg 4745 — "PDD 89C at 1.71 for 12/4"
- HIS: ticket (the screenshot) — 5 @ 1.71 avg, filled 10:52:53.
- OURS: O1795798523, qty 1 (ceiling), filled 1.81 — the +$0.10 = the
  D139 band's cost (our limit 1.71x1.15 = 1.97). Held for Monday (his
  "Holding PDD" carry). VERDICT: correct, the band cost noted.

### msg 4747 — "Sell RUT 2740C n Buy 2750C n collect $420 to $430 for today"
- OURS: PARKED — "ITM guard could not get a spot for RUTW" (THE 4747
  incident: the dead RUT quote). THE D175+D174 FIX (live since Saturday).
- HIS: his book holds -15 lots @ avg 4.51 (the shot) — his size, never
  ours (qty-1 ceiling). VERDICT: the park was the quote hole, now fixed.

### msg 4748 — "IWM 273P at 0.38 for today - Lotto"
- HIS: ticket — 1 @ 0.38 avg; his claim "100% on IWM Puts" at 17:41
  implies 0.76 at that moment.
- OURS: O1795799608, qty 1 (lotto), filled 0.31 (BETTER than his 0.38),
  exit on his claim -> fill 0.39 -> +$8 (+26%).
- Gap: our fill 0.39 vs his claim-implied 0.76 — either the fast 0DTE
  decay between his claim and our reprice fill (the V-shape was killing
  the put) or the quote-source lag (our option marks come from Tiger's
  DELAYED briefs — the known ~15-min lag). ~$30 of giveback on a lotto;
  the same family as the RUTW stale chain — for the weekend's
  quote-reliability/exit thread. D177 would not catch it (our +26% is a
  gain; the guard blocks only loss-vs-claim).
- VERDICT: correct trade (the better entry), the exit-timing note logged.

### msg 4750 — "65% on rut bear calls, trim 80%"
- OURS: TL4709 closed at 15.50 -> -$205 (the stale RUTW chain — the
  D175/D177 fix). HIS claim was accurate at its moment (the correction
  pushed earlier: his credit 8.71 x 8, the value path consistent).
- VERDICT: the loss class now fixed; see the RUT correction push.

### Batch 6 scorecard
- 6 messages: 2 traded (both won, better entries than his), 1 parked
  (the quote hole -> fixed), 1 closed (the stale mark -> fixed), 2
  claims/informational — all per design.
- The statement check cleared: NO book error (our entry 4.70 venue-
  verified); his funded fill 3.90 is a separate account.
- New exit-thread data point: the IWM claim-vs-fill gap (the delayed
  option marks class).

## Batch 7 — msgs 4751 / 4753 / 4754 / 4755 / 4756 / 4757 (the tail: claims, schedule, the carries)

### msg 4751 — "80%" (a bare status with his RUT position shot attached)
- HIS: a progress report (the shot: RUTW 2740/2750, -15 @ avg 4.51,
  current 1.22, his platform's RUT 2,740.32 vs breakeven 2,744.52 ->
  +$4,935 in gains at that moment; the 85% claim follows at RUT ~2,738).
- OURS: the exit ENGINE engaged (the brain's exit label; the D162 image-
  scope let the shot's strikes join since the text names none) and logged
  matched=1 — but NO ORDER was placed: the position it could have touched
  was already close_pending (the retry loop) and the named-strikes no-op
  (D162) kept it harmless. No state change.
- VERDICT: harmless outcome. Classify nuance for the weekend's exit
  thread: a BARE "80%" (no "% on family", no verb) can still reach the
  exit engine via the brain's label — the D121 bare-% rule covers
  "N% on <family>" but not the lone number. Double-guarded here (the
  close_pending + the named no-op) but worth tightening.

### msg 4753 — "100% on IWM Puts, Pl book gains"
- OURS: the IWM exit -> fill 0.39 -> +$8 (batch 6 detail: his claim
  implied 0.76 vs our delayed-mark fill — the quote-lag note). Correct.

### msg 4754 — "IWM" (chart post)
- OURS: narrative (the brain said entry; the TEXT gate overrode) -> not
  traded; the IWM chart levels [272.44, 272.69] recorded. Correct.

### msg 4755 — "85% on RUT Bear calls, Pl book gains on remaining"
- OURS: the exit fast-path -> the LIFECYCLE closed HIS 2740/2750 row ->
  "no open position in RUT" -> EXIT NOT HELD (record-only). Correct: our
  TL4709 had been closed at the 65% trim (12:43); nothing left to close.
- HIS: his remaining 20% exits at +85% (his platform shows the value
  1.22 -> 0.68 path) — his RUT trade ended a ~$5,700 win.

### msg 4756 — "Market closes at 12 CST otherwise..." (THE D181 INCIDENT)
- OURS at the time: misclassified as an EXIT (the close verb + "gains"
  across clauses) -> the scope even extracted a bogus ticker "CST" (from
  "12 CST") -> "no open position in CST" -> EXIT NOT HELD (harmless
  no-op — nothing was in "CST").
- AFTER D181 (live since Saturday): this classifies as narrative at the
  arrival — never reaches the exit path. Verified by test_d181 (7 checks).
- VERDICT: harmless then, clean now. The bogus-ticker detail (CST) is
  exactly why the schedule-note carve matters.

### msg 4757 — "Holding PDD and UNG for Monday"
- OURS: hold class -> not traded (correct — a carry announcement).
- ALIGNMENT: his carries = PDD + UNG; OUR book holds PDD (1.81) and —
  after today's re-place — UNG (the D178 correction) too. We now hold
  what he holds for Monday. Correct.

### Batch 7 scorecard
- 6 messages: 1 near-miss no-op (the bare-% nuance, double-guarded),
  1 traded exit (batch 6), 2 narrative/hold correct, 1 D181 incident
  (fixed), 1 correct hold — all outcomes harmless or correct.
- HIS RUT 2740/2750 final: ~+$5,700 (the -15 @ 4.51 -> ~0.5-1.2) — the
  trade WE PARKED (the dead RUT quote) — the ~$380 qty-1 counterfactual
  stands as the one-time cost of the quote hole (fixed by D175).
