🌊 FLOW-EXIT HALF BUILT (D154) + VERSION CONTROL — v1/v2 tagged, rollback one command

THE BUILD (your "yes do it"): flow-flip exits, in the manage loop every cycle:
• flow LSE side HARD against our stance (MIXED ignored) AND the position under water -> close via the NORMAL path (D137 limits + D140 anchor still govern the fill)
• WINNERS are NEVER flow-cut — a winner with flow against it is noted and held (that is the pattern shape the PATTERN guard protects)
• RTH only, min-hold 600s, per-trade cooldown 1800s, own budget (20/day)

VERSION CONTROL (your condition — "if things are falling apart... manage with version control"):
The live dir C:\Trading\james-signals is now a GIT REPO with two tags:
• v1-entry-confidence (a975674) = baseline before this build (D130-D153)
• v2-flow-exit (35c3957) = current, with the flow-exit half
ROLLBACK:
• instant off (keep the rest): set "flow_exit_enabled": false in config.json + restart
• code rollback: stop the pipes, git checkout v1-entry-confidence, restart
If trades get too tight or losses grow, either one is one command. The PATTERN guard (avg win vs avg loss) reports the shape every pre-open.

Also fixed pre-shipment by the new tests (twice): _stance read only dict legs — the BOOK stores (strike, right, action) tuples and it silently thought the flow AGREED; and a credential .bak file was purged from v1 before the tag was cut (leak-scanned clean).

Suite 97/97 (two test-assumption fixes caught by the suite itself), guards 13/13 flow-exit + 13/13 entry-confidence. Pipe back live.
