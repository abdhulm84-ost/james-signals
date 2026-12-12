#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""venue_capability.py — Venue capability matrix and routing rules.

This module defines the capability matrix for each supported venue
and provides intelligent routing based on trade characteristics.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
import json
import pathlib


class Venue(Enum):
    TRADIER = "tradier"
    ALPACA = "alpaca"
    TIGER = "tiger"
    BLACKBULL = "blackbull"
    MANUAL = "manual"


class TradeType(Enum):
    INDEX_OPTION = "index_option"           # SPX, NDX, RUT, etc.
    EQUITY_OPTION = "equity_option"         # SPY, QQQ, TSLA, etc.
    EQUITY = "equity"                       # Stocks
    FUTURE = "future"                       # NDX, ES, etc.
    CRYPTO = "crypto"                       # BTC, ETH, etc.


class StructureType(Enum):
    NAKED_SHORT = "naked_short"             # Single short option
    NAKED_LONG = "naked_long"               # Single long option
    CREDIT_SPREAD = "credit_spread"         # Vertical credit
    DEBIT_SPREAD = "debit_spread"           # Vertical debit
    IRON_FLY = "iron_fly"                   # 4-leg fly
    IRON_CONDOR = "iron_condor"             # 4-leg condor
    CALENDAR = "calendar"                   # Time spread
    DIAGONAL = "diagonal"                   # Diagonal spread
    STRADDLE = "straddle"                   # Straddle
    STRANGLE = "strangle"                   # Strangle
    NAKED_STRADDLE = "naked_straddle"       # Short straddle
    UNKNOWN = "unknown"


@dataclass
class VenueCapability:
    """What a venue can/cannot do."""
    name: Venue
    
    # Multi-leg support
    supports_atomic_mleg: bool = False
    mleg_max_legs: int = 4
    mleg_order_class: str = "mleg"
    
    # Per-leg control
    per_leg_limits: bool = False
    per_leg_tif: bool = False
    
    # Order types
    supports_market: bool = True
    supports_limit: bool = True
    supports_stop: bool = True
    supports_stop_limit: bool = True
    supports_trailing_stop: bool = False
    
    # TIF support
    supports_day: bool = True
    supports_gtc: bool = True
    supports_ioc: bool = False
    supports_fok: bool = False
    
    # Instrument coverage
    supports_index_options: bool = False  # SPX, NDX, RUT
    supports_equity_options: bool = True
    supports_equity: bool = True
    supports_futures: bool = False
    supports_crypto: bool = False
    
    # Risk controls
    rejects_naked_short: bool = False
    requires_covered_short: bool = False
    max_position_size: Optional[int] = None
    
    # Settlement
    pm_settled_index: bool = False
    am_settled_index: bool = False
    
    # API
    composite_order_ids: bool = False  # UUID vs numeric
    rate_limit_per_sec: int = 10
    
    # Settlement cycle
    settlement_t_plus: int = 1  # T+1 for options, T+2 for equity


# ============================================================
# VENUE CAPABILITY REGISTRY
# ============================================================

VENUE_CAPABILITIES: Dict[Venue, VenueCapability] = {
    Venue.ALPACA: VenueCapability(
        name=Venue.ALPACA,
        supports_atomic_mleg=True,
        mleg_max_legs=4,
        mleg_order_class="mleg",
        per_leg_limits=True,
        per_leg_tif=True,
        supports_market=True,
        supports_limit=True,
        supports_stop=True,
        supports_stop_limit=True,
        supports_day=True,
        supports_gtc=True,
        supports_index_options=False,  # SPX/NDX/RUT blocked
        supports_equity_options=True,
        supports_equity=True,
        rejects_naked_short=True,
        requires_covered_short=True,
        composite_order_ids=True,  # UUIDs
        rate_limit_per_sec=10,
        pm_settled_index=False,
        settlement_t_plus=1,
    ),
    
    Venue.TRADIER: VenueCapability(
        name=Venue.TRADIER,
        supports_atomic_mleg=True,
        mleg_max_legs=4,
        mleg_order_class="condor",
        per_leg_limits=True,
        per_leg_tif=True,
        supports_market=True,
        supports_limit=True,
        supports_stop=True,
        supports_stop_limit=True,
        supports_trailing_stop=True,
        supports_day=True,
        supports_gtc=True,
        supports_ioc=True,
        supports_fok=True,
        supports_index_options=True,  # SPXW/NDXW/RUTW OK
        supports_equity_options=True,
        supports_equity=True,
        supports_futures=False,
        rejects_naked_short=False,  # Allows naked
        composite_order_ids=False,  # Numeric IDs
        rate_limit_per_sec=30,
        pm_settled_index=True,  # SPXW PM-settled
        settlement_t_plus=1,
    ),
    
    Venue.TIGER: VenueCapability(
        name=Venue.TIGER,
        supports_atomic_mleg=True,
        mleg_max_legs=4,
        per_leg_limits=True,
        supports_market=True,
        supports_limit=True,
        supports_stop=True,
        supports_stop_limit=True,
        supports_day=True,
        supports_gtc=True,
        supports_index_options=True,
        supports_equity_options=True,
        supports_equity=True,
        supports_futures=True,
        composite_order_ids=False,
        rate_limit_per_sec=20,
    ),
    
    Venue.BLACKBULL: VenueCapability(
        name=Venue.BLACKBULL,
        supports_atomic_mleg=False,
        per_leg_limits=False,
        supports_market=True,
        supports_limit=True,
        supports_stop=True,
        supports_index_options=True,
        supports_equity_options=True,
        supports_futures=True,
        rate_limit_per_sec=5,
    ),
    
    Venue.MANUAL: VenueCapability(
        name=Venue.MANUAL,
        supports_atomic_mleg=False,
        supports_index_options=True,
        supports_equity_options=True,
        supports_futures=True,
        rate_limit_per_sec=0,
    ),
}


# ============================================================
# ROUTING RULES
# ============================================================

@dataclass
class RoutingRule:
    """A routing rule: condition -> venue."""
    name: str
    condition: str  # Human-readable
    check: callable  # (trade_dict) -> bool
    venue: Venue
    priority: int = 0
    reason: str = ""


ROUTING_RULES: List[RoutingRule] = [
    # Index options -> Tradier (Alpaca doesn't support)
    RoutingRule(
        name="index_options_to_tradier",
        condition="Underlying is index (SPX/NDX/RUT/VIX)",
        check=lambda t: t.get("underlying", "").upper() in {"SPX", "SPXW", "SPX500", "SPXPM", "NDX", "NDXW", "RUT", "RUTW", "VIX", "US2000"},
        venue=Venue.TRADIER,
        priority=100,
        reason="Alpaca doesn't support index options",
    ),
    
    # PM-settled same-day expiry -> Tradier (Alpaca rejects post-close)
    RoutingRule(
        name="pm_settled_sameday_to_tradier",
        condition="PM-settled index, same-day expiry, post-close",
        check=lambda t: (
            t.get("expiry") and t.get("underlying", "").upper() in {"SPX", "SPXW", "SPX500", "SPXPM", "NDX", "NDXW", "RUT", "RUTW", "RUTW"}
            and not t.get("market_open", True)
        ),
        venue=Venue.TRADIER,
        priority=95,
        reason="Alpaca rejects PM-settled closes after market close on expiration",
    ),
    
    # Naked short -> Tradier (Alpaca rejects)
    RoutingRule(
        name="naked_short_to_tradier",
        condition="Naked short option (no covering long)",
        check=lambda t: (
            t.get("direction") == "short" 
            and not any(l.get("action", "").lower().startswith("b") for l in t.get("legs", []))
            and len(t.get("legs", [])) == 1
        ),
        venue=Venue.TRADIER,
        priority=90,
        reason="Alpaca rejects naked short options",
    ),
    
    # Credit spreads / defined risk -> Alpaca (atomic mleg)
    RoutingRule(
        name="credit_spreads_to_alpaca",
        condition="Credit spread / defined risk vertical",
        check=lambda t: (
            len(t.get("legs", [])) >= 2
            and t.get("structure") in {"credit_spread", "vertical", "bull_put", "bear_call"}
        ),
        venue=Venue.ALPACA,
        priority=80,
        reason="Alpaca supports atomic mleg for credit spreads",
    ),
    
    # Iron fly/condor -> Alpaca (atomic mleg)
    RoutingRule(
        name="complex_spreads_to_alpaca",
        condition="Iron fly/condor or 4-leg structure",
        check=lambda t: (
            len(t.get("legs", [])) >= 3
            or t.get("structure") in {"iron_fly", "iron_condor", "fly", "condor"}
        ),
        venue=Venue.ALPACA,
        priority=85,
        reason="Alpaca supports atomic mleg up to 4 legs",
    ),
    
    # Naked short equity -> Tradier
    RoutingRule(
        name="naked_equity_short_to_tradier",
        condition="Naked short equity option",
        check=lambda t: (
            t.get("direction") == "short"
            and t.get("asset_class") == "equity"
            and not t.get("legs")
        ),
        venue=Venue.TRADIER,
        priority=80,
        reason="Alpaca rejects uncovered equity shorts",
    ),
    
    # Futures -> Tradier/BlackBull
    RoutingRule(
        name="futures_to_tradier",
        condition="Futures contract (NDX/ES/RTY)",
        check=lambda t: t.get("asset_class") == "future" or t.get("underlying", "").upper() in {"NDX", "ES", "RTY", "YM"},
        venue=Venue.TRADIER,
        priority=70,
        reason="Alpaca doesn't support futures",
    ),
    
    # Crypto -> BlackBull/Manual
    RoutingRule(
        name="crypto_to_blackbull",
        condition="Crypto asset",
        check=lambda t: t.get("asset_class") == "crypto",
        venue=Venue.BLACKBULL,
        priority=60,
        reason="Alpaca/Tradier don't support crypto options",
    ),
    
    # Default: Alpaca for equity/ETF options
    RoutingRule(
        name="default_to_alpaca",
        condition="Default for equity/ETF options",
        check=lambda t: True,
        venue=Venue.ALPACA,
        priority=0,
        reason="Default venue for equity/ETF options with atomic mleg support",
    ),
]


# ============================================================
# RISK RANKING SYSTEM
# ============================================================

@dataclass
class TradeRiskScore:
    """Risk score for a trade."""
    trade_id: str
    instrument: str
    total_score: float  # 0-100 (higher = riskier)
    factors: Dict[str, float]
    risk_tier: str  # LOW, MEDIUM, HIGH, EXTREME
    max_loss: float
    notes: List[str] = field(default_factory=list)


class RiskRanker:
    """Ranks trades by risk for position sizing and monitoring."""
    
    # Base weights for risk factors
    WEIGHTS = {
        "naked_short": 30,
        "undefined_risk": 25,
        "zero_dte": 20,
        "large_size": 15,
        "low_liquidity": 10,
        "earnings_near": 15,
        "high_iv": 10,
        "thin_credit": 10,
        "wide_spread": 10,
        "unknown_expiry": 10,
    }
    
    @classmethod
    def score_trade(cls, trade: dict) -> TradeRiskScore:
        """Score a trade's risk (0-100, higher = riskier)."""
        score = 0.0
        factors = {}
        notes = []
        
        # 1. Naked short = highest risk
        if cls._is_naked_short(trade):
            score += cls.WEIGHTS["naked_short"]
            factors["naked_short"] = cls.WEIGHTS["naked_short"]
            notes.append("Naked short position (undefined risk)")
        
        # 2. Undefined risk (no defined max loss)
        if cls._is_undefined_risk(trade):
            score += cls.WEIGHTS["undefined_risk"]
            factors["undefined_risk"] = cls.WEIGHTS["undefined_risk"]
            notes.append("Undefined max loss")
        
        # 3. 0DTE / same-day expiry
        if cls._is_zero_dte(trade):
            score += cls.WEIGHTS["zero_dte"]
            factors["zero_dte"] = cls.WEIGHTS["zero_dte"]
            notes.append("0DTE / same-day expiry")
        
        # 4. Large size (> ceiling)
        qty = trade.get("qty", 1)
        ceiling = trade.get("ceiling", 1)
        if qty > ceiling:
            score += cls.WEIGHTS["large_size"] * min(qty / ceiling, 3)
            factors["large_size"] = cls.WEIGHTS["large_size"]
            notes.append(f"Size {qty}x > ceiling {ceiling}x")
        
        # 5. Low liquidity / wide spreads
        if cls._is_low_liquidity(trade):
            score += cls.WEIGHTS["low_liquidity"]
            factors["low_liquidity"] = cls.WEIGHTS["low_liquidity"]
            notes.append("Low liquidity / wide spreads")
        
        # 6. Earnings near
        if cls._earnings_near(trade):
            score += cls.WEIGHTS["earnings_near"]
            factors["earnings_near"] = cls.WEIGHTS["earnings_near"]
            notes.append("Earnings within 5 days")
        
        # 7. High IV
        if cls._high_iv(trade):
            score += cls.WEIGHTS["high_iv"]
            factors["high_iv"] = cls.WEIGHTS["high_iv"]
            notes.append("High implied volatility")
        
        # 8. Thin credit (credit spread with < $0.50 credit)
        if cls._thin_credit(trade):
            score += cls.WEIGHTS["thin_credit"]
            factors["thin_credit"] = cls.WEIGHTS["thin_credit"]
            notes.append("Thin credit (< $0.50)")
        
        # 9. Wide spread (> $5 width)
        if cls._wide_spread(trade):
            score += cls.WEIGHTS["wide_spread"]
            factors["wide_spread"] = cls.WEIGHTS["wide_spread"]
            notes.append("Wide spread (> $5)")
        
        # 10. Unknown/guessed expiry
        if trade.get("expiry_guessed"):
            score += cls.WEIGHTS["unknown_expiry"]
            factors["unknown_expiry"] = cls.WEIGHTS["unknown_expiry"]
            notes.append("Expiry guessed (not stated)")
        
        # Cap at 100
        score = min(score, 100.0)
        
        # Determine tier
        if score >= 75:
            tier = "EXTREME"
        elif score >= 50:
            tier = "HIGH"
        elif score >= 25:
            tier = "MEDIUM"
        else:
            tier = "LOW"
        
        # Max loss estimate
        max_loss = cls._estimate_max_loss(trade)
        
        return TradeRiskScore(
            trade_id=trade.get("id", "?"),
            instrument=trade.get("instrument", "?"),
            total_score=round(score, 1),
            factors=factors,
            risk_tier=tier,
            max_loss=max_loss,
            notes=notes,
        )
    
    @staticmethod
    def _is_naked_short(trade: dict) -> bool:
        legs = trade.get("legs", [])
        if not legs:
            return trade.get("direction") == "short"
        sells = [l for l in legs if str(l.get("action", "")).lower().startswith("s")]
        buys = [l for l in legs if str(l.get("action", "")).lower().startswith("b")]
        return len(sells) > len(buys)
    
    @staticmethod
    def _is_undefined_risk(trade: dict) -> bool:
        # Naked short = undefined risk
        if RiskRanker._is_naked_short(trade):
            return True
        # Ratio spread with more shorts than longs
        legs = trade.get("legs", [])
        sells = [l for l in legs if str(l.get("action", "")).lower().startswith("s")]
        buys = [l for l in legs if str(l.get("action", "")).lower().startswith("b")]
        if len(sells) > len(buys):
            return True
        return False
    
    @staticmethod
    def _is_zero_dte(trade: dict) -> bool:
        exp = trade.get("expiry")
        if not exp:
            return False
        from datetime import date
        try:
            exp_date = date.fromisoformat(str(exp)[:10])
            today = date.today()
            return exp_date <= today
        except Exception:
            return False
    
    @staticmethod
    def _is_low_liquidity(trade: dict) -> bool:
        # Heuristic: small caps, wide strikes, low OI
        inst = trade.get("instrument", "").upper()
        # Placeholder - would check OI, spread width
        return False
    
    @staticmethod
    def _earnings_near(trade: dict) -> bool:
        # Check earnings calendar
        return False
    
    @staticmethod
    def _high_iv(trade: dict) -> bool:
        # Would check IV percentile
        return False
    
    @staticmethod
    def _thin_credit(trade: dict) -> bool:
        credit = trade.get("credit", trade.get("entry", 0))
        try:
            return float(credit) < 0.50
        except Exception:
            return False
    
    @staticmethod
    def _wide_spread(trade: dict) -> bool:
        legs = trade.get("legs", [])
        if len(legs) < 2:
            return False
        try:
            strikes = [float(l.get("strike", 0)) for l in legs if l.get("strike")]
            return max(strikes) - min(strikes) > 5.0
        except Exception:
            return False
    
    @staticmethod
    def _estimate_max_loss(trade: dict) -> float:
        """Estimate maximum possible loss."""
        legs = trade.get("legs", [])
        qty = trade.get("qty", 1)
        direction = trade.get("direction", "long")
        
        if not legs:
            # Single option
            entry = trade.get("entry", 0)
            return entry * 100 * qty if direction == "long" else float("inf")
        
        # Credit spread: max loss = width - credit
        # Debit spread: max loss = debit paid
        try:
            strikes = sorted(float(l.get("strike", 0)) for l in legs if l.get("strike"))
            if len(strikes) >= 2:
                width = strikes[-1] - strikes[0]
                credit = trade.get("credit", trade.get("entry", 0))
                if width > 0 and credit > 0:
                    # Assume credit spread if credit > 0
                    return (width - credit) * 100 * qty
                else:
                    return abs(credit) * 100 * qty
        except Exception:
            pass
        
        # Fallback: notional
        return 1000.0


def route_trade(trade: dict) -> Venue:
    """Determine best venue for a trade."""
    for rule in sorted(ROUTING_RULES, key=lambda r: -r.priority):
        try:
            if rule.check(trade):
                return rule.venue
        except Exception:
            continue
    return Venue.ALPACA


def get_venue_capability(venue: Venue) -> VenueCapability:
    return VENUE_CAPABILITIES[venue]


def can_venue_handle(venue: Venue, trade: dict) -> bool:
    """Check if venue can handle this trade."""
    cap = VENUE_CAPABILITIES[venue]
    
    # Check instrument support
    if trade.get("asset_class") == "index_option" and not cap.supports_index_options:
        return False
    if trade.get("asset_class") == "future" and not cap.supports_futures:
        return False
    if trade.get("asset_class") == "crypto" and not cap.supports_crypto:
        return False
    
    # Check structure support
    legs = trade.get("legs", [])
    if len(legs) > cap.mleg_max_legs:
        return False
    if len(legs) > 1 and not cap.supports_atomic_mleg:
        return False
    
    # Check naked short
    if RiskRanker._is_naked_short(trade) and cap.rejects_naked_short:
        return False
    
    return True


# ============================================================
# PERSISTENCE
# ============================================================

CONFIG_PATH = pathlib.Path(__file__).parent / "venue_config.json"

def save_venue_config():
    """Save venue config to JSON for audit."""
    data = {}
    for v, cap in VENUE_CAPABILITIES.items():
        data[v.value] = {k: v for k, v in cap.__dict__.items() if not callable(v)}
    CONFIG_PATH.write_text(json.dumps(data, indent=2, default=str))

def load_risk_rankings() -> Dict[str, TradeRiskScore]:
    """Load cached risk rankings."""
    p = pathlib.Path("trade_risk_scores.json")
    if p.exists():
        data = json.loads(p.read_text())
        return {k: TradeRiskScore(**v) for k, v in data.items()}
    return {}

def save_risk_rankings(rankings: Dict[str, TradeRiskScore]):
    """Save risk rankings to JSON."""
    data = {k: v.__dict__ for k, v in rankings.items()}
    pathlib.Path("trade_risk_scores.json").write_text(json.dumps(data, indent=2, default=str))


def rank_all_open_trades(st: dict) -> Dict[str, TradeRiskScore]:
    """Rank all open trades by risk."""
    rankings = {}
    for tid, trade in (st.get("open") or {}).items():
        if isinstance(trade, dict):
            rankings[tid] = RiskRanker.score_trade(trade)
    save_risk_rankings(rankings)
    return rankings


if __name__ == "__main__":
    # Demo
    save_venue_config()
    print("Venue capability matrix saved to venue_config.json")
    
    # Test routing
    test_trades = [
        {"instrument": "SPXW", "underlying": "SPX", "expiry": "2026-12-18", "direction": "short", "legs": [[7000, "put", "sell"], [6950, "put", "buy"]]},
        {"instrument": "SNDK", "underlying": "SNDK", "expiry": "2026-12-18", "direction": "short", "legs": [[95, "put", "sell"]]},
        {"instrument": "AAPL", "underlying": "AAPL", "expiry": "2026-12-18", "direction": "long", "legs": [[150, "call", "buy"]]},
    ]
    
    for t in test_trades:
        venue = route_trade(t)
        print(f"{t['instrument']} -> {venue.value}")
    
    print("\nRouting rules:")
    for r in ROUTING_RULES:
        print(f"  [{r.priority}] {r.name}: {r.reason}")
