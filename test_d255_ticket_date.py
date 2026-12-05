"""test_d255_ticket_date.py — the ticket image wins his date typos
(2026-12-05, the user: "build it — the intention is to trade more, catchup
his winrate and go live").

His date typos cost real trades (msg 4882: 'for 11/3' rode a LEAPS while
his 15 lots filled the 0DTE and won +$1,800; msg 4827 parked wrong). The
correction order: the TICKET IMAGE date first (the async fields get the
bounded window), the day-of-month snap second, the park third.

Run: python test_d255_ticket_date.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

print("D255 — the merge keeps the ticket date even when the text lied")
card = {"expiry": "2027-11-03"}          # the typo date already parsed
jp._merge_img_into_card(card, {"expiry": "2026-12-03"})
check("the img_expiry is stamped beside", card.get("img_expiry"), "2026-12-03")
check("the typo expiry is not overwritten silently",
      card.get("expiry"), "2027-11-03")
blank = {}
jp._merge_img_into_card(blank, {"expiry": "2026-12-03"})
check("the blank card still fills from the image",
      blank.get("expiry"), "2026-12-03")

print("D255 — the bounded wait for the async ticket date")
norm = {"_has_photo": True}
class _Late(dict):
    def get(self, k, d=None):
        if k == "img_expiry" and self.pop("_fire", None):
            self["img_expiry"] = "2026-12-03"
        return dict.get(self, k, d)
n2 = _Late({"_has_photo": True, "_fire": True})
jp.CFG["img_enrich_timeout"] = 3
check("the late-landing ticket date is caught",
      jp._image_expiry_wait(n2), "2026-12-03")
check("a photo with no ticket date falls through",
      jp._image_expiry_wait({"_has_photo": True}), None)
check("no photo: no wait at all",
      jp._image_expiry_wait({}), None)
check("the present date returns instantly",
      jp._image_expiry_wait({"img_expiry": "2026-12-05"}), "2026-12-05")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
