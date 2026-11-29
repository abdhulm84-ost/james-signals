"""_manual_close.py <tid> <fill> <note> — book a close the VENUE already
settled but the book missed (the D173 class).

Run with the PIPES KILLED (D115: state.json has a single writer) and
restart after. The fill must come from the venue's own order record
(avg_fill_price), never a guess. Examples:
    python _manual_close.py TL4696 14.20 "venue order 42130565 filled @14.20"
"""
import sys

sys.path.insert(0, ".")
import james_pipe as jp


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    tid, fill, note = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    st = jp.load(jp.STATE, {})
    t = (st.get("open") or {}).get(tid)
    if not t:
        print(f"{tid} not open — nothing to do")
        return 1
    t["status"] = "closed"
    t["exit_price"] = fill
    t["exit_ts"] = jp.now()
    if t.get("entry") is None:
        t["pnl"] = None
    else:
        mult = 1 if str(t.get("direction")) == "long" else -1
        per = 1 if t.get("executor") == "tradier_stock" else 100
        t["pnl"] = round(mult * (fill - t["entry"]) * per * (t.get("qty") or 1), 2)
    t["fill_note"] = note
    t.pop("close_order_id", None)
    t.pop("close_qty", None)
    t.pop("_reprice", None)
    t.pop("_lim_escape", None)
    st.setdefault("closed", {})[tid] = t
    st.get("open", {}).pop(tid, None)
    jp.ledger_row({**t, "event": "EXIT", "reason": note})
    try:
        jp._lc_finish(t, "EXIT", f"{note} | PnL {t.get('pnl')}")
    except Exception as e:
        print(f"lifecycle finish skipped: {type(e).__name__}: {e}")
    jp.save_state(st)
    push_st = {"alerts_today": 0, "alerts_date": jp.today(), "push_recent": {}}
    arrow = "🎯" if (t.get("pnl") or 0) >= 0 else "🚪"
    jp.push(f"{arrow} CLOSED {t['instrument']} {tid} @ fill {fill:g} | "
            f"entry {t.get('entry')} → PnL ${t.get('pnl'):+.2f}\n"
            f"manual reconcile: {note}", push_st)
    print(f"booked {tid}: exit {fill} pnl {t['pnl']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
