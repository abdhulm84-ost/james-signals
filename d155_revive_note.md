🔁 D155 — WHY TL4567 WOULDN'T CLOSE (fixed + revived live) + the PDD question answered

WHY IT WAS STUCK: the stop fired last night at mark 15.50; the D137 cycle ended with a MARKET-ESCAPE order placed 17:19 ET — AFTER the options session closed. The sandbox holds such orders "open" forever (never routes, never expires), and check_tradier_close only reacted to terminal statuses -> the position hung in close_pending all night while the mark recovered 15.50 -> 7.15.

FIX (D155): a quiet non-terminal close order (>30m) is now cancelled and the position reverts to open with stop/targets re-armed — the same treatment expired orders get, with a 🔁 CLOSE REVIVED alert. Also hardened: the status check can never raise into the manage pass.

LIVE PROOF: within 64s of the restart, TL4567 was revived — "zombie close cancelled, back to open", stop 11.2 re-armed, mark 7.15 (a +$85 winner behind the dead order). Versioned as v3-close-revive (rollback: git checkout v2-flow-exit).

THE PDD EXIT-LATENCY QUESTION: NOT covered by tonight's builds — those were the ENTRY side (confidence scores) and the FLOW-flip loser exits. The PDD fix is the separate "marketable close on target-hit" build (a price-hit close goes marketable bounded by the anchor instead of the reprice ladder that took 4 minutes on the fade). It's the one remaining tune from the safe-exit list — say the word and it's next.

Suite 98/98 (4 fixtures fixed en route), tags: v1-entry-confidence / v2-flow-exit / v3-close-revive. Pipe live.
