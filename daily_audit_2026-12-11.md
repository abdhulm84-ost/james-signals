# DAILY AUDIT — 2026-12-11 (US session)
Generated 2026-12-12 11:02 NZ
Pipeline: v107 (D290-D327 + venue-truth guard)

## 1. FRESH ENTRIES TODAY
Count: 1
  • TL5148 SPXW dir=short entry=4.5 qty=1 status=open_tradier

## 2. FRESH CLOSES TODAY
Count: 15
  • TL5090 SPXW entry=8.0 exit=7046.57 pnl=-715 | expired 2026-12-10 — settled intrinsic vs SPX 7046.57 | D290 restate: the entry 
  • TL5115 SPXW entry=5.05 exit=7046.57 pnl=-495 | expired 2026-12-10 — settled intrinsic vs SPX 7046.57 | D290 restate: 3 of 4 leg
  • TL4973 SPXW entry=7.1 exit=4.7 pnl=-240 | expired 2026-12-08 — settled intrinsic vs SPX 7257.08 | D290 restate: venue trut
  • TL4991 SPXW entry=9.1 exit=7257.08 pnl=-378 | expired 2026-12-08 — settled intrinsic vs SPX 7257.08 | D290 restate: venue trut
  • TL5005 SPXW entry=9.5 exit=7257.08 pnl=+900 | expired 2026-12-08 — settled intrinsic vs SPX 7257.08 | D290 restate: venue trut
  • TL5011 SPXW entry=2.5 exit=7257.08 pnl=-1,934 | expired 2026-12-08 — settled intrinsic vs SPX 7257.08 | D290 restate: venue trut
  • O1796740550 CMCSA 25.5C 12-11 entry=1.3767 exit=1.3767 pnl=+0 | expired unfilled — phantom voided
  • TL5117 SPXW entry=10.0 exit=4.8 pnl=+520 | TPO +20% filled (D266) @ fill 4.80
  • TL5121 SPXW entry=9.5 exit=10.25 pnl=-75 | TPO +20% filled (D266) @ fill 10.25
  • B1796999918 NDX100 entry=25954.3 exit=26208.4 pnl=-25 | stop hit (26221.90 >= 26208.39) | recovered from deal history (close 26208.40)
  • O1797001088 RBLX 71C 12-11 entry=2.18 exit=2.4 pnl=+22 | target hit (2.70 >= 2.40) @ fill 2.40
  • TL5139 SPXW entry=6.8 exit=5.4 pnl=+140 | TPO +20% filled (D266) @ fill 5.40
  • O1797008382 QCOM 160C 12-18 entry=3.3 exit=3.5 pnl=+20 | exit[price] (msg 5154) @ fill 3.50
  • TL5152 SPXW entry=5.8 exit=7.95 pnl=-215 | TPO +20% filled (D266) @ fill 7.95
  • TL5150 SPXW entry=6.4 exit=8.75 pnl=-235 | TPO +20% filled (D266) @ fill 8.75

**Realized today (book): -2,710.41**

## 3. EXPIRING TODAY (settling at close)
Count: 0

## 4. FUTURE-DATED OPEN TRADES
Count: 2
  • TL5101 SNDK dir=short entry=6.7 qty=3 expiry=2026-12-18
  • TL5148 SPXW dir=short entry=4.5 qty=1 expiry=2026-12-14

## 5. VENUE VS BOOK RECONCILIATION

### Blind Spots (venue has, book missing):
  ⚠️ CMCSA261211C00025500 side=long qty=2 unreal=-191.3334
  ⚠️ META side=long qty=200 unreal=4544
  ⚠️ SNDK261218P00095000 side=short qty=-3 unreal=-1500
  ⚠️ SPXW261214P07100000 side=long qty=1 unreal=790
  ⚠️ SPXW261214P07110000 side=short qty=-1 unreal=-1550

### Ghost Book (book has, venue missing):
  ⚠️ TL5101 SNDK dir=short qty=3 status=open_tradier
  ⚠️ TL5148 SPXW dir=short qty=1 status=open_tradier

## 6. VENUE POSITIONS SNAPSHOT
  CMCSA261211C00025500 qty=2 side=long avg=1.376667 now=0.42 unreal=-191.3334
  META qty=200 side=long avg=663.88 now=686.6 unreal=4544
  SNDK261218P00095000 qty=-3 side=short avg=6.7 now=11.7 unreal=-1500
  SPXW261214P07100000 qty=1 side=long avg=48.9 now=56.8 unreal=790
  SPXW261214P07110000 qty=-1 side=short avg=53.4 now=68.9 unreal=-1550

---
*Audit complete 2026-12-12 11:02 NZ — venue-truth guard: LOUD*