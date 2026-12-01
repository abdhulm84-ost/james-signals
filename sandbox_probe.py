"""sandbox_probe.py — the Tradier watchdog + the AUTO-FAILOVER to Alpaca.

The sandbox's reset time is unknown (the user sleeps through it). The
probe runs every 20 minutes (the SandboxWatch task):

  success            -> log only
  failure #1         -> push the doorbell ("the sandbox is down")
  failure #2 (40m)   -> the AUTO-FAILOVER: flip config.json's
                        option_venue to "alpaca", restart the pipe, and
                        push "the failover is ON". One-way: the return to
                        Tradier is the user's swap (manual), never auto.

The Alpaca lane carries the D203 ticker guard (the index roots — SPXW/
RUTW — are not on Alpaca and park as the manual class).

Run: python sandbox_probe.py            (manual)
Scheduled: the SandboxWatch task (every 20 min).
"""
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ALERT = HERE / "sandbox_alert_sent.flag"
FAILOVER = HERE / "sandbox_failover_on.flag"
COUNT = HERE / "sandbox_probe_fail.count"
CFG = HERE / "config.json"


def push(msg):
    p = HERE / "_probe_push.md"
    p.write_text(msg, encoding="utf-8")
    subprocess.run([sys.executable, str(HERE / "push_report.py"), str(p)],
                   capture_output=True, text=True)


def probe_tradier():
    sys.path.insert(0, str(HERE))
    from james_exec import TradierConfig
    import urllib.request as _u
    cfg = TradierConfig.load("sandbox")
    req = _u.Request(f"{cfg.base_url}/accounts/{cfg.account_id}/positions",
                     headers={"Authorization": f"Bearer {cfg.access_token}",
                              "Accept": "application/json"})
    j = json.loads(_u.urlopen(req, timeout=15).read())
    pos = (j.get("positions") or {}).get("position") or []
    return len(pos) if isinstance(pos, list) else 1


def flip_to_alpaca():
    """D203: the one-way venue flip + the pipe restart."""
    try:
        c = json.loads(CFG.read_text(encoding="utf-8"))
        c["option_venue"] = "alpaca"
        CFG.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        return f"config flip FAILED: {e}"
    try:
        subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File",
                        str(HERE / "kill_all_pipes.ps1")],
                       capture_output=True, timeout=60)
        (HERE / "pipe.pid").unlink(missing_ok=True)
        subprocess.run(["wscript", r"C:\Users\passm\AppData\Roaming\Microsoft"
                        r"\Windows\Start Menu\Programs\Startup"
                        r"\james_signals.vbs"], capture_output=True, timeout=30)
    except Exception as e:
        return f"config flipped but the restart FAILED: {e} — restart manually"
    return "ok"


def main():
    try:
        n = probe_tradier()
        print(f"[{time.strftime('%H:%M')}] sandbox ALIVE — {n} position row(s)")
        COUNT.unlink(missing_ok=True)
        return 0
    except Exception as e:
        fails = int(COUNT.read_text().strip() or "0") + 1 if COUNT.exists() else 1
        COUNT.write_text(str(fails), encoding="utf-8")
        stamp = time.strftime("%Y-%m-%d %H:%M")
        if fails == 1:
            msg = (f"🔔 TRADIER SANDBOX DOWN (1st miss) — "
                   f"{type(e).__name__}: {str(e)[:100]}\n{stamp} NZ. "
                   f"If it's still down at the next probe (20 min), the "
                   f"auto-failover to Alpaca turns itself ON. — Z")
            print(msg)
            if not ALERT.exists():
                try:
                    push(msg)
                    ALERT.write_text(stamp, encoding="utf-8")
                except Exception:
                    pass
            return 1
        # failure #2+ — the AUTO-FAILOVER (one-way)
        if not FAILOVER.exists():
            res = flip_to_alpaca()
            FAILOVER.write_text(stamp, encoding="utf-8")
            msg = (f"🔁 AUTO-FAILOVER ON — the Alpaca paper venue is now "
                   f"live ({res}).\nTradier died: {type(e).__name__}: "
                   f"{str(e)[:80]}.\nNOTE: the index roots (SPXW/RUTW) are "
                   f"NOT on Alpaca (the D203 guard) — those park as the "
                   f"manual class; the equity options (GS/PDD/UNG/SPY...) "
                   f"trade normally. The return to Tradier is your swap "
                   f"step (manual). — Z")
            print(msg)
            try:
                push(msg)
            except Exception:
                pass
        else:
            print(f"[{stamp}] still down (fail #{fails}) — the failover is "
                  f"already ON")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
