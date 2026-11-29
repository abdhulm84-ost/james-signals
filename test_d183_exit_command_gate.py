"""test_d183_exit_command_gate.py — a brain-"exit" label needs a textual
command (D183).

msg 4751 (2026-11-27): the bare "80%" (a status with his position shot
attached) rode the BRAIN's exit label into the exit engine — the D162
image-scope gave it strikes and the engine logged matched=1 — saved only
because the position was already close_pending. The entry direction has
the TEXT-WINS guard; the exit direction had no mirror. Every genuine
command form carries an ACTION_VERB (the D121 list) or is an explicit
close — without one the message is a STATUS.

Run: python test_d183_exit_command_gate.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- the harness: a brain that says EXIT, everything else stubbed ---------
EXIT_CALLS, LEDGER, PUSHES, LC = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp.park_signal = lambda c, m, t, w: None
jp._listed = lambda *a: (True, False, None)
jp.spread_credit_mid = lambda u, e, l: None
jp._under_quote = lambda u: 7639.6
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 7639.6)})()
jp.handle_exit_update = lambda act, norm, msg_id, st, text: EXIT_CALLS.append(
    (act, msg_id, text))
try:
    import trade_lifecycle as _tlc
    _tlc.comment_lifecycle = lambda *a, **k: LC.append(a)
except Exception:
    pass


def run(text, card_over=None, msg_id="9830"):
    EXIT_CALLS.clear(); LEDGER.clear(); PUSHES.clear()
    card = {"instrument": "SPX500", "direction": "short", "action": "exit",
            "entry": None, "stop": None, "targets": [], "confidence": 50,
            "horizon": "", "rationale": "x", "trim": None,
            "spread": None, "option": None}
    card.update(card_over or {})
    jp.hermes_parse = lambda t, photo=None: dict(card)
    jp.process_message(text, msg_id, 0, None,
                       {"seen_msg": {}, "open": {}, "closed": {},
                        "alerts_today": 0})
    return EXIT_CALLS[:], LEDGER[:], PUSHES[:]


# ---- 1. the incident: a status with a position shot, no command -----------
# (a bare "80%" trips the pre-existing too-short skip when there is no
# image; the long form reproduces 4751's shape: a progress report with no
# command that the brain labelled "exit")
calls, rows, pushes = run(
    "80% on all of them",
    card_over={"img_strikes": [2740.0, 2750.0], "message_on_image": "shot",
               "instrument": "RUTW"})
check("D183: a command-less status with a shot never reaches the exit engine",
      not calls, str(calls))
check("D183: the status is recorded (classify answer, not an order)",
      any(r.get("event") in ("NARRATIVE", "PREDICTION", "HOLD") for r in rows),
      str([r.get("event") for r in rows]))
check("D183: it threads as a lifecycle comment (the D171 trail)",
      bool(LC), str(LC[:1]))

# ---- 2. real commands still run ------------------------------------------
calls, _, _ = run("Pl book gains on bear calls")
check("D183: 'Pl book gains' still runs the exit (regression)",
      calls and calls[0][0] == "exit", str(calls))

calls, _, _ = run("trim 80% on rut bear calls")
check("D183: 'trim 80% on ...' still runs the exit (regression)",
      calls and calls[0][0] == "exit", str(calls))

calls, _, _ = run("close it now")
check("D183: 'close it' still runs the exit (regression)",
      calls and calls[0][0] == "exit", str(calls))

# (the act=="update" path is untouched by this gate: the pre-existing
# narrative guard already eats a command-less update before the exit
# branch — D183 only narrows act=="exit".)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
