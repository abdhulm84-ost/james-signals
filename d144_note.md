✅ D144 BUILT — "Nth target done" is now HIS exit word (last queued item, closed)

WHAT IT DOES NOW: when he posts "1st/2nd target done", the message skips the brain and takes the fast exit path (D138 speed, D137 limits + D140 anchor on the fill):
• it binds to the named ticker, or the single FILLED position (D148 scope)
• 2+ filled or none open -> refused to narrative (never guess)
• unfilled entries never bind (D67)
Before this, 4526/4541/4572 all read narrative and his exit confirmation never reached the book.

Also fixed in the cycle: test_settle_rut's park timestamp went stale (D40 family, 7th member) — now pinned to the runtime clock. Suite 99/99.

TAGS: v1-entry-confidence -> v2-flow-exit -> v3-close-revive -> v4-fast-close -> v5-target-done. The full D130-D156 ladder is now live. Nothing queued.
