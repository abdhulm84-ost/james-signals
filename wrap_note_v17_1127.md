🔧 BUILD WRAP — v17 WING-GRID SNAP (D170), PIPE RESTARTED + THE AUDIT ACTIONS

THE BATCH (4701–4709) EXPOSED TWO THINGS, BOTH HANDLED:
1. TL4702 wrong expiry — the image guess booked 12/04 while his text said "for 11/27" (today's half-day). The D151 conflict alarm fired ✓ but the wrong rest stood. CORRECTED via the new place.txt lane (its first live use, zero restarts): the 12/04 rest cancelled, TL4704 queued with the right 11/27 expiry at 8.10.
2. D170 — the D160 replica wings landed off the venue's strike grid (RUTW 2733/2748 → 'Undefined symbol'; the listed strikes are 2735/2750). FIXED: every synthetic wing now snaps to the venue grid (opt_strike_valid knows the index 5-point grid).

The batch's good news: the new builds fired live and correctly — the D166 credit repair (8.71 → 22.45), the D160 replica construction, the D151 conflict alarm, the priority lanes. The venue rejected the off-grid package and it parked fail-closed.

SUITE: 1448 checks 0 fails → v17-wing-grid (ee08009) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v16-runtime.

Book entering the half-day: TL4690 (7200/7215), TL4692 (7235/7255), TL4696 (combined 7225/7260), TL4704 (7320/7340 @ 11/27) — 4 entries queued, collision-free. Tags v1→v17.
