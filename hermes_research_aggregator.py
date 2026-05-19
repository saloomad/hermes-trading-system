#!/usr/bin/env python3
"""
Hermes Research Aggregator
==========================
Combines all research outputs into a single RESEARCH_CONTEXT.json
that feeds into the trading pipeline.

Research sources:
- catalysts/      → macro events, news, upcoming events
- patterns/       → pattern playbooks with win rates
- strategies/     → backtested strategies from YouTube/forums
- tradingview/    → TradingView ideas and sentiment
- past_playbooks/ → historical trade performance review

Usage:
    python3 hermes_research_aggregator.py
    python3 hermes_research_aggregator.py --check-stale
    python3 hermes_research_aggregator.py --simulate
"""

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

RESEARCH_DIR = Path("/root/.hermes/trading/research")
REPORTS_DIR = Path("/root/.hermes/trading/reports/auto")


def load_json(path, default=None):
    if not os.path.exists(path):
        return default if default is not None else {}
    try:
        with open(path) as f:
            return json.load(f)
    except:
        return default if default is not None else {}


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def get_file_age_hours(filepath):
    if not os.path.exists(filepath):
        return float('inf')
    mtime = os.path.getmtime(filepath)
    return (datetime.now().timestamp() - mtime) / 3600


def load_catalysts():
    """Load catalyst research."""
    data = load_json(RESEARCH_DIR / "catalysts" / "latest.json")
    if not data:
        # Try macro bias as fallback
        data = load_json(REPORTS_DIR / "MACRO_BIAS.json", {})
    return {
        "bias": data.get("bias", "neutral"),
        "confidence": data.get("confidence", 0.5),
        "events": data.get("events", data.get("factors", [])),
        "age_hours": get_file_age_hours(RESEARCH_DIR / "catalysts" / "latest.json"),
    }


def load_patterns():
    """Load pattern playbooks."""
    data = load_json(RESEARCH_DIR / "patterns" / "pattern_library.json")
    patterns = data.get("patterns", []) if data else []
    
    # Calculate aggregate stats
    matched = [p for p in patterns if p.get("matched", False)]
    avg_win_rate = sum(p.get("win_rate", 0) for p in matched) / len(matched) if matched else 0
    
    return {
        "total_patterns": len(patterns),
        "matched_patterns": len(matched),
        "avg_win_rate": round(avg_win_rate, 2),
        "top_patterns": sorted(matched, key=lambda x: x.get("win_rate", 0), reverse=True)[:3],
        "age_hours": get_file_age_hours(RESEARCH_DIR / "patterns" / "pattern_library.json"),
    }


def load_strategies():
    """Load strategy research."""
    data = load_json(RESEARCH_DIR / "strategies" / "latest.json")
    strategies = data.get("strategies", []) if data else []
    
    return {
        "count": len(strategies),
        "top_strategies": sorted(strategies, key=lambda x: x.get("score", 0), reverse=True)[:3],
        "age_hours": get_file_age_hours(RESEARCH_DIR / "strategies" / "latest.json"),
    }


def load_tradingview():
    """Load TradingView ideas."""
    data = load_json(RESEARCH_DIR / "tradingview" / "ideas.json")
    ideas = data.get("ideas", []) if data else []
    
    # Count sentiment
    bullish = sum(1 for i in ideas if i.get("direction") == "long")
    bearish = sum(1 for i in ideas if i.get("direction") == "short")
    
    return {
        "total_ideas": len(ideas),
        "bullish_count": bullish,
        "bearish_count": bearish,
        "sentiment": "bullish" if bullish > bearish else "bearish" if bearish > bullish else "neutral",
        "top_ideas": sorted(ideas, key=lambda x: x.get("score", 0), reverse=True)[:3],
        "age_hours": get_file_age_hours(RESEARCH_DIR / "tradingview" / "ideas.json"),
    }


def load_past_playbooks():
    """Load past playbook performance."""
    data = load_json(RESEARCH_DIR / "past_playbooks" / "performance.json")
    trades = data.get("trades", []) if data else []
    
    if trades:
        wins = sum(1 for t in trades if t.get("pnl", 0) > 0)
        win_rate = wins / len(trades)
        avg_pnl = sum(t.get("pnl", 0) for t in trades) / len(trades)
    else:
        win_rate = 0
        avg_pnl = 0
    
    return {
        "total_trades": len(trades),
        "win_rate": round(win_rate, 2),
        "avg_pnl": round(avg_pnl, 2),
        "lessons": data.get("learnings", []) if data else [],
        "age_hours": get_file_age_hours(RESEARCH_DIR / "past_playbooks" / "performance.json"),
    }


def calculate_research_boost(symbol, direction, research_context):
    """Calculate score boost from research context."""
    boost = 0
    reasons = []
    
    # Catalyst alignment
    catalysts = research_context.get("catalysts", {})
    if catalysts.get("bias") == direction:
        boost += 10
        reasons.append(f"Catalyst alignment: {direction}")
    
    # Pattern match
    patterns = research_context.get("patterns", {})
    if patterns.get("matched_patterns", 0) > 0 and patterns.get("avg_win_rate", 0) > 0.6:
        boost += 8
        reasons.append(f"Pattern match: {patterns['avg_win_rate']:.0%} win rate")
    
    # TradingView confluence
    tv = research_context.get("tradingview", {})
    if tv.get("sentiment") == direction:
        boost += 5
        reasons.append(f"TV sentiment: {direction}")
    
    # Past playbook check
    past = research_context.get("past_playbooks", {})
    if past.get("win_rate", 0) < 0.4:
        boost -= 10
        reasons.append("Poor historical performance")
    
    return boost, reasons


def aggregate_research(simulate=False):
    """Combine all research into single context."""
    if simulate:
        return simulate_research()
    
    context = {
        "timestamp": datetime.now().isoformat(),
        "catalysts": load_catalysts(),
        "patterns": load_patterns(),
        "strategies": load_strategies(),
        "tradingview": load_tradingview(),
        "past_playbooks": load_past_playbooks(),
    }
    
    # Check staleness
    stale_threshold = 12  # hours
    stale_sources = []
    for source, data in context.items():
        if source == "timestamp":
            continue
        if isinstance(data, dict) and data.get("age_hours", 0) > stale_threshold:
            stale_sources.append(source)
    
    context["stale_sources"] = stale_sources
    context["fresh"] = len(stale_sources) == 0
    
    # Save
    save_json(REPORTS_DIR / "RESEARCH_CONTEXT.json", context)
    return context


def simulate_research():
    """Generate simulated research for testing."""
    context = {
        "timestamp": datetime.now().isoformat(),
        "simulated": True,
        "catalysts": {
            "bias": "bearish",
            "confidence": 0.75,
            "events": [
                "FOMC meeting tomorrow",
                "BTC ETF outflows accelerating",
                "DXY breaking resistance"
            ],
            "age_hours": 2,
        },
        "patterns": {
            "total_patterns": 15,
            "matched_patterns": 3,
            "avg_win_rate": 0.72,
            "top_patterns": [
                {"name": "Bearish CHoCH + FVG", "win_rate": 0.78, "matched": True},
                {"name": "Mean Reversion at BB", "win_rate": 0.65, "matched": True},
            ],
            "age_hours": 4,
        },
        "strategies": {
            "count": 5,
            "top_strategies": [
                {"name": "SMC Breaker Block", "score": 85},
                {"name": "Funding Rate Arb", "score": 72},
            ],
            "age_hours": 6,
        },
        "tradingview": {
            "total_ideas": 24,
            "bullish_count": 8,
            "bearish_count": 16,
            "sentiment": "bearish",
            "top_ideas": [
                {"symbol": "BTCUSDT", "direction": "short", "score": 88},
                {"symbol": "ETHUSDT", "direction": "short", "score": 76},
            ],
            "age_hours": 3,
        },
        "past_playbooks": {
            "total_trades": 47,
            "win_rate": 0.62,
            "avg_pnl": 125.5,
            "lessons": [
                "Tighten stops in high volatility",
                "Avoid entries during news events"
            ],
            "age_hours": 8,
        },
        "stale_sources": [],
        "fresh": True,
    }
    
    save_json(REPORTS_DIR / "RESEARCH_CONTEXT.json", context)
    return context


def check_stale():
    """Check which research sources are stale."""
    context = aggregate_research()
    
    print("Research Staleness Check:")
    print("=" * 50)
    
    for source, data in context.items():
        if source in ("timestamp", "stale_sources", "fresh"):
            continue
        if isinstance(data, dict):
            age = data.get("age_hours", float('inf'))
            status = "🟢 FRESH" if age < 12 else "🟡 STALE" if age < 24 else "🔴 VERY STALE"
            print(f"  {source:20s} {age:6.1f}h {status}")
    
    if context["stale_sources"]:
        print(f"\nStale sources: {', '.join(context['stale_sources'])}")
    else:
        print("\nAll research fresh")
    
    return context


def main():
    parser = argparse.ArgumentParser(description="Hermes Research Aggregator")
    parser.add_argument("--simulate", action="store_true", help="Generate simulated research")
    parser.add_argument("--check-stale", action="store_true", help="Check research staleness")
    args = parser.parse_args()
    
    if args.check_stale:
        check_stale()
    else:
        context = aggregate_research(simulate=args.simulate)
        print(f"Research aggregated: {context['timestamp']}")
        print(f"Fresh: {context['fresh']}")
        if context.get("stale_sources"):
            print(f"Stale: {', '.join(context['stale_sources'])}")


if __name__ == "__main__":
    main()
