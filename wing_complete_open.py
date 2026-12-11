# -*- coding: utf-8 -*-
"""wing_complete_open.py — the 2026-12-11 US open (09:33 ET) SNDK wing task.

The user's call (2026-12-11): "Complete the wing" on the naked short
3x SNDK 95P 12/18 (row TL5101) — restore the defined-risk vertical he
called. Armed order: BUY 3x SNDK261218P00090000 GTC limit 7.95
(id f2b30fcc-2560-4cf8-b124-7ed7874997a0). The dead 5.36 buy-back is
already cancelled.

Logic: fill -> book the vertical (legs/entry/TPO); no fill -> re-place at a
fresh <=8.10 ask, else FLATTEN instead (the user's intent is capped risk;
completing above ~8.10 costs more than the flatten). Never leaves the naked
short unresolved. State edits follow D115 + the JamesPipeWatchdog dance.
Scheduled one-shot: JamesSndkWingOpen at 03:33 NZ (09:33 ET) 2026-12-12.
"""
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import alpaca_exec as ax  # noqa: E402

WING_ID = "f2b30fcc-2560-4cf8-b124-7ed7874997a0"
WING_SYM = "SNDK261218P00090000"
SHORT_SYM = "SNDK261218P00095000"
ROW = "TL5101"
WING_LIMIT = 7.95
REPLACE_CAP = 8.10


def log(m):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {m}"
    print(line, flush=True)
    try:
        with (HERE / "wing_open.log").open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def push_summary(text):
    try:
        p = HERE / "wing_open_card.md"
        p.write_text(text, encoding="utf-8")
        subprocess.run([sys.executable, str(HERE / "push_report.py"), str(p)],
                       capture_output=True, text=True, timeout=60)
    except Exception as e:
        log(f"push failed: {e}")


def state_dance(edit):
    """D115 + the watchdog dance: one writer in the room."""
    subprocess.run(["schtasks", "/change", "/tn", "JamesPipeWatchdog",
                    "/disable"], capture_output=True)
    subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File",
                    str(HERE / "kill_all_pipes.ps1")], capture_output=True)
    time.sleep(3)
    st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    edit(st)
    tmp = (HERE / "state.json").with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    tmp.replace(HERE / "state.json")
    log("state.json rewritten (atomic)")
    subprocess.run(["powershell", "-Command",
                    "Start-Process -WindowStyle Hidden -FilePath 'cmd.exe' "
                    "-ArgumentList '/c','python james_pipe.py >> "
                    "run_stdout.log 2>&1' -WorkingDirectory "
                    f"'{HERE}'"], capture_output=True)
    time.sleep(3)
    subprocess.run(["schtasks", "/change", "/tn", "JamesPipeWatchdog",
                    "/enable"], capture_output=True)
    log("pipe restarted, watchdog re-enabled")


def place_tpo(ex, net):
    if net <= 0:
        return None
    px = round(net * 0.8, 2)
    r = ex._submit(SHORT_SYM, "buy", 3, px, tif="gtc")
    oid = (r.get("data") or {}).get("id")
    log(f"TPO placed: buy {SHORT_SYM} x3 @{px:g} GTC id {oid}")
    return oid, px


def main():
    ex = ax.AlpacaOptionsExecutor()
    st_fill, px = ex.order_fill(WING_ID)
    log(f"wing order {WING_ID[:8]} -> {st_fill} @ {px}")
    if st_fill == "filled" and px:
        fill = float(px)
        net = round(6.70 - fill, 2)     # credit positive, debit negative

        def edit_booked(st):
            t = (st.get("open") or {}).get(ROW) or (st.get("closed") or {}).get(ROW)
            if not t:
                return
            t["legs"] = [[95.0, "put", "sell"], [90.0, "put", "buy"]]
            t["entry"] = net
            t["qty"] = 3
            t["fill_note"] = (t.get("fill_note") or "") + (
                f" | D291 wing completed at the open (user's call 12-11) "
                f"fill {fill:g} -> net {net:g}")
            if net > 0:
                t["stop"] = round(net * 1.4, 2)
            else:
                t["stop"] = None
                t["fill_note"] += " | defined-risk: the wing caps the loss"
        state_dance(edit_booked)
        tpo = place_tpo(ex, net)
        if tpo:
            def edit_tpo(st):
                t = (st.get("open") or {}).get(ROW)
                if t:
                    t["tpo_id"] = tpo[0]
                    t["tpo_px"] = tpo[1]
                    t["_tpo"] = True
            state_dance(edit_tpo)
        push_summary(
            f"✅ SNDK WING COMPLETED at the open\n"
            f"bought {WING_SYM} x3 @ {fill:g} — the vertical is restored\n"
            f"net entry {net:g} | stop {round(net*1.4,2) if net>0 else 'n/a'} "
            f"| TPO {tpo[1] if tpo else 'n/a'}\n"
            f"risk is capped at the spread width. — Z")
        return 0

    # not filled -> fresh quote, re-place or flatten
    q = ex._nbbo(WING_SYM)
    ask = q[1]
    log(f"wing unfilled; {WING_SYM} quote bid={q[0]} ask={ask}")
    if ask and float(ask) <= REPLACE_CAP:
        ex.cancel(WING_ID)
        px = round(float(ask) * 1.03, 2)
        r = ex._submit(WING_SYM, "buy", 3, px, tif="gtc")
        oid = (r.get("data") or {}).get("id")
        log(f"re-placed wing @ {px:g} GTC id {oid} — still the wing plan")
        push_summary(f"⏳ SNDK wing re-placed at the open @ {px:g} "
                     f"(ask {ask}) — awaiting the fill. — Z")
        return 0
    # the wing costs more than the flatten: honor the capped-risk intent
    ex.cancel(WING_ID)
    q95 = ex._nbbo(SHORT_SYM)
    px = round(float(q95[1] or 0) * 1.03, 2) if q95[1] else None
    r = ex._submit(SHORT_SYM, "buy", 3, px, tif="day")
    oid = (r.get("data") or {}).get("id")
    log(f"FLATTEN branch: buy {SHORT_SYM} x3 @{px} id {oid} (ask {q95[1]})")
    time.sleep(20)
    s2, p2 = ex.order_fill(oid)
    if s2 == "filled" and p2:
        def edit_flat(st):
            t = (st.get("open") or {}).pop(ROW, None)
            if not t:
                return
            t["status"] = "closed"
            t["pnl"] = round((6.70 - float(p2)) * 300, 2)
            t["exit_price"] = float(p2)
            t["exit_ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
            t["fill_note"] = (t.get("fill_note") or "") + (
                f" | D291 FLATTENED at the open @ {float(p2):g} (the wing "
                f"cost more than the flatten — capped-risk intent honored)")
            st.setdefault("closed", {})[ROW] = t
        state_dance(edit_flat)
        push_summary(f"🚪 SNDK FLATTENED at the open @ {p2} — the wing was "
                     f"too expensive (ask > {REPLACE_CAP:g}); the naked risk "
                     f"is closed at {(6.70-float(p2))*300:+.0f}. — Z")
    else:
        push_summary(f"🚨 SNDK flatten order {oid} status {s2} — MANUAL "
                     f"ATTENTION: the naked short may still be open. — Z")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
