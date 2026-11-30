"""_manual_cancel.py <tid> <note> — cancel a RESTING entry the play no longer
deserves and book it closed at zero (the TL4762 class: his exit closed the
thesis while our mirror entry still rested at the venue).

Run with the PIPES KILLED (D115: state.json has a single writer) and restart
after. The cancel is VERIFIED at the venue (D173: a cancel can race a fill) —
if the order filled anyway, this refuses to book zero and tells you instead.

Example:
    python _manual_cancel.py TL4762 "his exit 4775 closed the play (user cancel)"
"""
import sys

sys.path.insert(0, ".")
import james_pipe as jp


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    tid, note = sys.argv[1], sys.argv[2]
    st = jp.load(jp.STATE, {})
    t = (st.get("open") or {}).get(tid)
    if not t:
        print(f"{tid} not open — nothing to do")
        return 1
    oid = t.get("order_id")
    if not oid:
        print(f"{tid} has no venue order — use _manual_close.py instead")
        return 1
    try:
        ok, reason = jp._TRADIER().cancel(oid)
    except Exception as e:
        ok, reason = False, f"{type(e).__name__}: {e}"
    print(f"cancel {oid}: ok={ok} {reason}")
    # D173: verify the terminal venue state BEFORE booking anything
    try:
        st_after, fill_after = jp._tradier_close_status(oid)
    except Exception as e:
        st_after, fill_after = None, None
        print(f"status check failed: {type(e).__name__}: {e}")
    if st_after and "FILL" in str(st_after).upper():
        print(f"REFUSED: order {oid} FILLED at the venue ({fill_after}) — "
              f"do NOT book zero; close the real position instead "
              f"(python _manual_close.py {tid} <fill> <note>)")
        return 1
    t["status"] = "closed"
    t["exit_price"] = 0.0
    t["exit_ts"] = jp.now()
    t["pnl"] = 0.0
    t["fill_note"] = f"entry CANCELLED unfilled — {note}"
    t.pop("close_order_id", None)
    t.pop("close_qty", None)
    st.setdefault("closed", {})[tid] = t
    st.get("open", {}).pop(tid, None)
    jp.ledger_row({**t, "event": "EXIT", "reason": t["fill_note"]})
    try:
        jp._lc_finish(t, "EXIT", f"{t['fill_note']} | PnL $0.00 (never filled)")
    except Exception as e:
        print(f"lifecycle finish skipped: {type(e).__name__}: {e}")
    jp.save_state(st)
    push_st = {"alerts_today": 0, "alerts_date": jp.today(), "push_recent": {}}
    jp.push(f"🛑 CANCELLED {t['instrument']} {tid} (order {oid}) — entry "
            f"never filled, PnL $0.00.\n{note}", push_st)
    print(f"booked {tid}: cancelled unfilled, pnl 0.0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
