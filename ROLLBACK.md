# ROLLBACK BOARD — version control per build

Every build ships as a git tag (v1 … v38). This file marks the rollback
points so a bad week never strands us. Rollback = one command, then the
pipe restart (kill_all_pipes.ps1 + james_signals.vbs).

## ⏪ ROLLBACK-MAIN — "last week version" (the user's mark, 2026-12-03)
**`v21-log-hygiene`** (2026-11-29) — the end of the rock-solid week
(Mon 11-23 +$510 first live proof · Wed +$488 · Fri +$1,602).

    git checkout v21-log-hygiene        # or: git switch -c rollback-v21 v21-log-hygiene

⚠️ CAVEAT: v21 predates this week's wrong-trade PROTECTIONS — rolling back
to it also removes: D193 (a loss report never opens) · D195/D198/D199
(the drift/credit gates) · D201 (the close backoff) · D202-D205/D214/D215
(the venue handling — the Alpaca failover + the per-trade tag) · D206 (the
guessed-expiry park) · D213 (the bracket flip) · D216 (the mark gate) ·
D217 (the tape column). Use it only to reproduce the last week's BEHAVIOUR.

## 🛡️ ROLLBACK-SAFE — the recommended operational fallback
**`v33-auto-failover`** (2026-12-02) — the end of the audit-fix chain,
BEFORE this week's capacity stack (v34-v38). Keeps every wrong-trade
protection; drops only: the 3-lot sizing · the add rule · the mark gate ·
the tape column · the transfer KPI.

    git checkout v33-auto-failover

## This week's stack (roll back FROM here if the capacity work misbehaves)
    v34-d216-mark-gate      a fire needs an explicable mark
    v35-d217-tape-pnl       the tape-truth P&L column
    v36-d218-lots3          the qty-1 ceiling lifts to 3 (user: 'lot: 3')
    v37-d219-resend-add     his fresh re-call = the ADD (user: 'yep add-on')
    v38-transfer-kpi        the win-transfer scoreboard (56% -> 65%)

## The restart (after any checkout)
    powershell -ExecutionPolicy Bypass -File kill_all_pipes.ps1
    wscript.exe james_signals.vbs        # (a copy now lives in this dir too)
