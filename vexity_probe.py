"""vexity_probe.py — the Vexity free-trial probe (read-only, one run).

User 2026-12-05: "first will try vexity then.." — the trade-off decision
rides on ONE question: does the API/WS carry the per-trade CLASSIFIED FLOW
(side/size/premium per print)? If yes, Vexity Pro $59 replaces UW $99
(flow + the best levels in one vendor). If no, UW stays for the flow.

The probe (all read-only):
  1. GET /api/v2/levels/{ticker}     — the auth + the levels shape
  2. the flow/tape endpoints          — /api/v2/flow/, /tape/, /trades/ ...
  3. the WS live frames               — does a frame carry flow rows?
Key: vexity_config.json {"api_key": "..."} or env VEXITY_API_KEY.

Run: python vexity_probe.py [SPY]
"""
import json
import pathlib
import sys
import urllib.request
import urllib.error

HERE = pathlib.Path(__file__).resolve().parent


def _key():
    try:
        k = str(json.loads((HERE / "vexity_config.json").read_text(
            encoding="utf-8")).get("api_key") or "").strip()
        if k:
            return k
    except Exception:
        pass
    import os
    return os.environ.get("VEXITY_API_KEY", "").strip()


def get(path, params=None, timeout=10):
    k = _key()
    if not k:
        return None, "no key"
    try:
        url = "https://vexity.net" + path
        if params:
            url += "?" + "&".join(f"{a}={b}" for a, b in params.items())
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + k, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
        try:
            return json.loads(body), "ok"
        except Exception:
            return {"raw": body[:200]}, "non-json"
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, type(e).__name__


def main():
    tk = sys.argv[1] if len(sys.argv) > 1 else "SPY"
    if not _key():
        print("no API key — fill vexity_config.json or set VEXITY_API_KEY")
        return 2
    print("== 1. the levels endpoint (the auth check) ==")
    body, st = get(f"/api/v2/levels/{tk}")
    print("  /api/v2/levels/%s -> %s" % (tk, st))
    if body:
        keys = list(body.keys()) if isinstance(body, dict) else "?"
        print("  keys:", keys)
        lv = (body or {}).get("levels")
        print("  levels sample:", json.dumps(lv)[:220] if lv else "(none)")

    print("== 2. the flow/tape endpoints (the decisive question) ==")
    for path in (f"/api/v2/flow/{tk}", f"/api/v2/tape/{tk}",
                 f"/api/v2/trades/{tk}", f"/api/v2/option-flow/{tk}",
                 "/api/v2/flow", "/api/v2/docs", "/api/v2/openapi"):
        body, st = get(path)
        hit = st == "ok"
        print(f"  {path} -> {st}" + ("   <<< FOUND" if hit else ""))
        if hit and isinstance(body, dict):
            print("    keys:", list(body.keys())[:10])
            print("    sample:", json.dumps(body)[:240])

    print("== 3. the WS live frames (30s listen) ==")
    try:
        import websocket  # type: ignore
    except Exception:
        websocket = None
    if websocket is None:
        print("  (websocket-client not installed — skip; run later or use")
        print("   the browser workspace to eyeball the tape panel)")
    else:
        url = ("wss://vexity.net/ws/live?api=2&token=" + _key())
        seen = []
        try:
            ws = websocket.create_connection(url, timeout=10)
            import time
            end = time.time() + 30
            while time.time() < end:
                try:
                    msg = ws.recv()
                except Exception:
                    break
                seen.append(str(msg)[:120])
                if len(seen) >= 6:
                    break
            ws.close()
        except Exception as e:
            print("  ws error:", type(e).__name__, e)
        for s in seen[:6]:
            print("  frame:", s)
        if not seen:
            print("  no frames in 30s (market shut?) — re-run in session hours")
    print("\nVERDICT: the flow-via-API question is answered by section 2/3.")
    print("  flow rows exposed -> Vexity Pro $59 wins the trade-off.")
    print("  levels only       -> UW $99 for the flow + TerraShade free levels.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
