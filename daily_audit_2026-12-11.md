# DAILY AUDIT — 2026-12-11 (US session)
Generated 2026-12-12 07:39 NZ
Pipeline: v107 (D290-D327 + venue-truth guard)

## 1. FRESH ENTRIES TODAY
Count: 3
  • TL5148 SPXW dir=short entry=4.5 qty=1 status=open_tradier
  • TL5150 SPXW dir=short entry=6.4 qty=1 status=open_tradier
  • TL5152 SPXW dir=short entry=5.8 qty=1 status=open_tradier

## 2. FRESH CLOSES TODAY
Count: 13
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

**Realized today (book): -2,260.41**

## 3. EXPIRING TODAY (settling at close)
Count: 2
  • TL5150 SPXW dir=short entry=6.4 qty=1 expiry=2026-12-11
  • TL5152 SPXW dir=short entry=5.8 qty=1 expiry=2026-12-11

## 4. FUTURE-DATED OPEN TRADES
Count: 2
  • TL5101 SNDK dir=short entry=6.7 qty=3 expiry=2026-12-18
  • TL5148 SPXW dir=short entry=4.5 qty=1 expiry=2026-12-14

## 5. VENUE VS BOOK RECONCILIATION

### Blind Spots (venue has, book missing):
  ⚠️ CMCSA261211C00025500 side=long qty=6 unreal=-136.0002
  ⚠️ META side=long qty=200 unreal=4445
  ⚠️ SNDK261218P00095000 side=short qty=-3 unreal=-1470
  ⚠️ SPXW261211C07095000 side=short qty=-1 unreal=-50
  ⚠️ SPXW261211C07100000 side=short qty=-1 unreal=0
  ⚠️ SPXW261211C07110000 side=long qty=1 unreal=-220
  ⚠️ SPXW261211C07115000 side=long qty=1 unreal=-180
  ⚠️ SPXW261214P07100000 side=long qty=1 unreal=-1110
  ⚠️ SPXW261214P07110000 side=short qty=-1 unreal=1100

### Ghost Book (book has, venue missing):
  ⚠️ TL5101 SNDK dir=short qty=3 status=open_tradier
  ⚠️ TL5148 SPXW dir=short qty=1 status=open_tradier
  ⚠️ TL5150 SPXW dir=short qty=1 status=open_tradier
  ⚠️ TL5152 SPXW dir=short qty=1 status=open_tradier

## 6. VENUE POSITIONS SNAPSHOT
  CMCSA261211C00025500 qty=6 side=long avg=1.376667 now=1.15 unreal=-136.0002
  META qty=200 side=long avg=663.88 now=686.105 unreal=4445
  SNDK261218P00095000 qty=-3 side=short avg=6.7 now=11.6 unreal=-1470
  SPXW261211C07095000 qty=-1 side=short avg=16.3 now=16.8 unreal=-50
  SPXW261211C07100000 qty=-1 side=short avg=13.3 now=13.3 unreal=0
  SPXW261211C07110000 qty=1 side=long avg=9.9 now=7.7 unreal=-220
  SPXW261211C07115000 qty=1 side=long avg=7.5 now=5.7 unreal=-180
  SPXW261214P07100000 qty=1 side=long avg=48.9 now=37.8 unreal=-1110
  SPXW261214P07110000 qty=-1 side=short avg=53.4 now=42.4 unreal=1100

---
*Audit complete 2026-12-12 07:39 NZ — venue-truth guard: LOUD*