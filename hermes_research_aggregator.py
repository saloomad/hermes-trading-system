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
    """Load catalyst research from report.json or latest.json."""
    # Try report.json first, then latest.json
    data = load_json(RESEARCH_DIR / "catalysts" / "report.json")
    if not data:
        data = load_json(RESEARCH_DIR / "catalysts" / "latest.json")
    
    events = data.get("events", []) if data else []
    
    # Determine bias from events
    bullish = sum(1 for e in events if e.get("direction") == "bullish")
    bearish = sum(1 for e in events if e.get("direction") == "bearish")
    
    # Also check direct bias field
    direct_bias = data.get("bias") if data else None
    
    age_hours = get_file_age_hours(RESEARCH_DIR / "catalysts" / "report.json")
    if age_hours == float('inf'):
        age_hours = get_file_age_hours(RESEARCH_DIR / "catalysts" / "latest.json")
    
    return {
        "total_events": len(events),
        "bullish_events": bullish,
        "bearish_events": bearish,
        "bias": direct_bias or ("bullish" if bullish > bearish else "bearish" if bearish > bullish else "neutral"),
        "events": events,
        "confidence": data.get("confidence", 0.5) if data else 0.5,
        "age_hours": age_hours,
    }


def load_patterns():
    """Load pattern playbooks from pattern_library.json or report.json."""
    data = load_json(RESEARCH_DIR / "patterns" / "pattern_library.json")
    if not data:
        data = load_json(RESEARCH_DIR / "patterns" / "report.json")
    
    # Handle different field names: "patterns", "matched", or direct list
    patterns = data.get("patterns", data.get("matched", [])) if data else []
    if isinstance(data, dict) and not patterns:
        # Try top-level if it's a list
        patterns = [v for k, v in data.items() if isinstance(v, dict) and "win_rate" in v]
    
    # Calculate aggregate stats
    matched = [p for p in patterns if p.get("matched", True)] if patterns else patterns
    avg_win_rate = sum(p.get("win_rate", 0) for p in matched) / len(matched) if matched else 0
    
    age_hours = get_file_age_hours(RESEARCH_DIR / "patterns" / "pattern_library.json")
    if age_hours == float('inf'):
        age_hours = get_file_age_hours(RESEARCH_DIR / "patterns" / "report.json")
    
    return {
        "total_patterns": len(patterns),
        "matched_patterns": len(matched),
        "avg_win_rate": round(avg_win_rate, 2),
        "top_patterns": sorted(matched, key=lambda x: x.get("win_rate", 0), reverse=True)[:3],
        "age_hours": age_hours,
    }


def load_strategies():
    """Load strategy research from latest.json or report.json."""
    data = load_json(RESEARCH_DIR / "strategies" / "latest.json")
    if not data:
        data = load_json(RESEARCH_DIR / "strategies" / "report.json")
    
    strategies = data.get("strategies", data.get("top_strategies", [])) if data else []
    
    age_hours = get_file_age_hours(RESEARCH_DIR / "strategies" / "latest.json")
    if age_hours == float('inf'):
        age_hours = get_file_age_hours(RESEARCH_DIR / "strategies" / "report.json")
    
    return {
        "count": len(strategies),
        "top_strategies": sorted(strategies, key=lambda x: x.get("score", 0), reverse=True)[:3],
        "age_hours": age_hours,
    }


def load_tradingview():
    """Load TradingView ideas from ideas.json or report.json."""
    data = load_json(RESEARCH_DIR / "tradingview" / "ideas.json")
    if not data:
        data = load_json(RESEARCH_DIR / "tradingview" / "report.json")
    
    # Handle both "ideas" and "top_ideas" field names
    ideas = data.get("ideas", data.get("top_ideas", [])) if data else []
    
    # Count sentiment - handle "short" as bearish, "long" as bullish
    bullish = sum(1 for i in ideas if i.get("direction") in ("long", "bullish"))
    bearish = sum(1 for i in ideas if i.get("direction") in ("short", "bearish"))
    
    # Also check direct sentiment field (community_sentiment or sentiment)
    direct_sentiment = data.get("community_sentiment", data.get("sentiment")) if data else None
    
    age_hours = get_file_age_hours(RESEARCH_DIR / "tradingview" / "ideas.json")
    if age_hours == float('inf'):
        age_hours = get_file_age_hours(RESEARCH_DIR / "tradingview" / "report.json")
    
    return {
        "total_ideas": len(ideas),
        "bullish_count": bullish,
        "bearish_count": bearish,
        "sentiment": direct_sentiment or ("bullish" if bullish > bearish else "bearish" if bearish > bullish else "neutral"),
        "top_ideas": sorted(ideas, key=lambda x: x.get("score", 0), reverse=True)[:3],
        "age_hours": age_hours,
    }


def load_past_playbooks():
    """Load past playbook performance from performance.json or report.json."""
    data = load_json(RESEARCH_DIR / "past_playbooks" / "performance.json")
    if not data:
        data = load_json(RESEARCH_DIR / "past_playbooks" / "report.json")
    
    trades = data.get("trades", []) if data else []
    
    if trades:
        wins = sum(1 for t in trades if t.get("pnl", 0) > 0)
        win_rate = wins / len(trades)
        avg_pnl = sum(t.get("pnl", 0) for t in trades) / len(trades)
    else:
        # Use direct fields if no trades array
        win_rate = data.get("win_rate", 0) if data else 0
        avg_pnl = data.get("avg_pnl", 0) if data else 0
    
    age_hours = get_file_age_hours(RESEARCH_DIR / "past_playbooks" / "performance.json")
    if age_hours == float('inf'):
        age_hours = get_file_age_hours(RESEARCH_DIR / "past_playbooks" / "report.json")
    
    return {
        "total_trades": len(trades) or (data.get("total_trades", 0) if data else 0),
        "win_rate": round(win_rate, 2),
        "avg_pnl": round(avg_pnl, 2),
        "lessons": data.get("learnings", data.get("lessons", [])) if data else [],
        "age_hours": age_hours,
    }


def calculate_research_boost(symbol, direction, research_context):
    """Calculate score boost from research context."""
    boost = 0
    reasons = []
    
    # Normalize direction: short->bearish, long->bullish
    if direction == "short":
        norm_dir = "bearish"
    elif direction == "long":
        norm_dir = "bullish"
    else:
        norm_dir = direction
    
    # Catalyst alignment
    catalysts = research_context.get("catalysts", {})
    if catalysts.get("bias") == norm_dir:
        boost += 10
        reasons.append(f"Catalyst alignment: {norm_dir}")
    
    # Pattern match
    patterns = research_context.get("patterns", {})
    if patterns.get("matched_patterns", 0) > 0 and patterns.get("avg_win_rate", 0) > 0.6:
        boost += 8
        reasons.append(f"Pattern match: {patterns['avg_win_rate']:.0%} win rate")
    
    # TradingView confluence
    tv = research_context.get("tradingview", {})
    if tv.get("sentiment") == norm_dir:
        boost += 5
        reasons.append(f"TV sentiment: {norm_dir}")
    
    # Past playbook check
    past = research_context.get("past_playbooks", {})
    if past.get("win_rate", 0.5) < 0.4:
        boost -= 10
        reasons.append("Poor historical performance")
    elif past.get("win_rate", 0.5) > 0.6 and patterns.get("matched_patterns", 0) > 0:
        boost += 5
        reasons.append("Strong historical performance")
    
    return boost, reasons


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
    
    # Save aggregated context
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
        print("\n✅ All research sources are fresh")


def main():
    parser = argparse.ArgumentParser(description="Hermes Research Aggregator")
    parser.add_argument("--check-stale", action="store_true", help="Check research freshness")
    parser.add_argument("--simulate", action="store_true", help="Generate simulated research")
    args = parser.parse_args()
    
    if args.check_stale:
        check_stale()
    elif args.simulate:
        result = aggregate_research(simulate=True)
        print(f"Simulated research generated at {result['timestamp']}")
        print(f"Fresh: {result['fresh']}")
    else:
        result = aggregate_research()
        print(f"Research aggregated at {result['timestamp']}")
        print(f"Fresh: {result['fresh']}")
        if result['stale_sources']:
            print(f"Stale: {', '.join(result['stale_sources'])}")


if __name__ == "__main__":
    main()
