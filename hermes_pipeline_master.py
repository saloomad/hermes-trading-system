#!/usr/bin/env python3
"""
Hermes Pipeline Master Orchestrator v2
=======================================
Active pipeline coordination with RESEARCH INTEGRATION.

Uses ALL THREE options:
- Option A: This master script coordinates the core pipeline
- Option B: Kanban tasks feed research into pipeline
- Option C: Cron jobs as fallback

Research Integration:
- Reads RESEARCH_CONTEXT.json (from hermes_research_aggregator.py)
- Applies research boosts to trade scores
- Validates setups against pattern playbooks
- Checks catalyst alignment

Usage:
    python3 hermes_pipeline_master.py --mode live
    python3 hermes_pipeline_master.py --mode simulate
    python3 hermes_pipeline_master.py --mode diagnose
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPORTS_DIR = Path("/root/.hermes/trading/reports/auto")
STATE_DIR = Path("/root/.hermes/trading/.pipeline/state")
SIM_DIR = Path("/root/.hermes/trading/.pipeline/simulate")
RESEARCH_DIR = Path("/root/.hermes/trading/research")

STATE_DIR.mkdir(parents=True, exist_ok=True)
SIM_DIR.mkdir(parents=True, exist_ok=True)

# Pipeline stages in order
STAGES = [
    "data_collection",
    "chart_analysis",
    "market_analysis",
    "opportunity_screener",
    "entry_watch",
    "execution",
    "position_management",
    "closeout_review",
]

# Stage config: script, timeout, required outputs
STAGE_CONFIG = {
    "data_collection": {
        "script": "/root/.hermes/scripts/hermes-pipeline-data_collection.sh",
        "timeout": 120,
        "outputs": ["CANDLES.json", "MARKET_CONTEXT.json"],
        "skills": ["market-analysis-collection", "technical-analysis"],
    },
    "chart_analysis": {
        "script": "/root/.hermes/scripts/hermes-pipeline-chart_analysis.sh",
        "timeout": 180,
        "outputs": ["CHART_ANALYSIS.json"],
        "skills": ["tradingview-mcp", "technical-analysis"],
    },
    "market_analysis": {
        "script": "/root/.hermes/scripts/hermes-pipeline-market_analysis.sh",
        "timeout": 300,
        "outputs": ["TRADE_FINDER_RESULTS.json", "MACRO_BIAS.json"],
        "skills": ["divergence-scanner", "macro-analyst", "sentiment-analyst"],
    },
    "opportunity_screener": {
        "script": "/root/.hermes/scripts/hermes-pipeline-opportunity_screener.sh",
        "timeout": 60,
        "outputs": ["SCREENER_RESULTS.json", "WATCHLISTS.json"],
        "skills": ["model-routing"],
    },
    "entry_watch": {
        "script": "/root/.hermes/scripts/hermes-pipeline-entry_watch.sh",
        "timeout": 60,
        "outputs": ["ENTRY_SIGNALS.json", "TRIGGER_STATE.json"],
        "skills": ["entry-watch"],
    },
    "execution": {
        "script": "/root/.hermes/scripts/hermes-pipeline-execution.sh",
        "timeout": 60,
        "outputs": ["PAPER_TRADES.json"],
        "skills": ["go-trader", "chimera-trade-lifecycle-operator"],
    },
    "position_management": {
        "script": "/root/.hermes/scripts/hermes-pipeline-position_management.sh",
        "timeout": 60,
        "outputs": ["POSITION_STATUS.json", "RISK_REPORT.json"],
        "skills": ["chimera-paper-watch", "risk-engine"],
    },
    "closeout_review": {
        "script": "/root/.hermes/scripts/hermes-pipeline-closeout_review.sh",
        "timeout": 120,
        "outputs": ["TRADE_CLOSEOUTS.json", "LEARNING_QUEUE.json"],
        "skills": ["chimera-learning-system", "trade-judge"],
    },
}


def log(msg):
    print(f"[{datetime.now().isoformat()}] {msg}")


def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def get_file_age_minutes(filepath):
    if not os.path.exists(filepath):
        return float('inf')
    mtime = os.path.getmtime(filepath)
    return (time.time() - mtime) / 60


def run_stage_script(stage, simulate=False):
    """Run a pipeline stage script directly."""
    config = STAGE_CONFIG[stage]
    script = config["script"]
    timeout = config["timeout"]

    log(f"=== STAGE: {stage.upper()} ===")
    log(f"Script: {script}")
    log(f"Timeout: {timeout}s")

    if simulate:
        log("[SIMULATE MODE] Using simulated outputs")
        return simulate_stage(stage)

    if not os.path.exists(script):
        log(f"ERROR: Script not found: {script}")
        return False

    try:
        result = subprocess.run(
            ["bash", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd="/root/.hermes/trading"
        )
        log(f"Exit code: {result.returncode}")
        if result.stdout:
            log(f"Output: {result.stdout[:500]}")
        if result.stderr:
            log(f"Stderr: {result.stderr[:500]}")
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        log(f"TIMEOUT after {timeout}s")
        return False
    except Exception as e:
        log(f"ERROR: {e}")
        return False


def spawn_hermes_agent(stage, goal, simulate=False):
    """Spawn a Hermes instance as a sub-agent for a stage."""
    config = STAGE_CONFIG[stage]
    skills = ",".join(config["skills"])

    # Build the prompt/goal for the spawned agent
    prompt = f"""
You are a pipeline stage agent for '{stage}'.
Your goal: {goal}

Rules:
1. Run the stage script: {config['script']}
2. Check that required outputs exist: {config['outputs']}
3. If outputs are missing or stale, diagnose and fix
4. Report back with: success/failure, outputs created, any issues found

Required outputs must be in: {REPORTS_DIR}
"""

    log(f"Spawning Hermes agent for {stage}...")
    log(f"Skills: {skills}")

    if simulate:
        log("[SIMULATE] Would spawn: hermes chat -q '{prompt[:100]}...'")
        return simulate_stage(stage)

    # Spawn Hermes instance
    cmd = [
        "hermes", "chat", "-q", prompt,
        "-s", skills,
        "--pass-session-id",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=config["timeout"] + 60,  # Extra time for Hermes startup
        )
        log(f"Agent exit code: {result.returncode}")
        if result.stdout:
            log(f"Agent output: {result.stdout[:800]}")
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        log(f"Agent TIMEOUT")
        return False
    except Exception as e:
        log(f"Agent ERROR: {e}")
        return False


def simulate_stage(stage):
    """Simulate a stage with test data."""
    log(f"[SIMULATE] Generating test data for {stage}")

    if stage == "data_collection":
        # Create simulated market data
        sim_data = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "prices": {
                "BTCUSDT": {"price": 77186.45, "change_24h": -2.3},
                "ETHUSDT": {"price": 2137.12, "change_24h": -1.8},
                "SOLUSDT": {"price": 85.64, "change_24h": -3.1},
            },
            "fear_greed": {"value": 25, "classification": "Extreme Fear"},
            "dominance": {"btc": 58.2},
        }
        save_json(REPORTS_DIR / "MARKET_CONTEXT.json", sim_data)

        # Generate realistic candle history (60 periods) for condition detection
        import random
        random.seed(42)  # Reproducible
        
        base_price = 78000
        candles_history = []
        for i in range(60):
            # Generate realistic looking candle with slight downtrend
            open_p = base_price - i * 50 + random.randint(-200, 100)
            close_p = open_p + random.randint(-300, 100)
            high_p = max(open_p, close_p) + random.randint(50, 200)
            low_p = min(open_p, close_p) - random.randint(50, 200)
            vol = random.randint(5000, 20000)
            candles_history.append({
                "timestamp": int(time.time()) - (60 - i) * 3600,
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": vol
            })
        
        # Simulated candles
        candles = {
            "BTCUSDT": {
                "1d": candles_history,
                "4h": candles_history,
            }
        }
        save_json(REPORTS_DIR / "CANDLES.json", candles)
        log("[SIMULATE] Created MARKET_CONTEXT.json and CANDLES.json")
        return True

    elif stage == "chart_analysis":
        chart_data = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "symbol": "BTCUSDT",
            "timeframes": {
                "4h": {
                    "smc": {
                        "market_structure": {"trend": "bearish", "events": [{"type": "bearish_choch"}]},
                        "order_blocks": {"fresh_bearish": [{"body_low": 77500, "body_high": 78000, "strength": 0.8}]},
                        "fair_value_gaps": {"unfilled_bearish": [{"top": 77800, "bottom": 77500}]},
                        "bias": {"direction": "bearish", "confidence": "high"},
                    }
                }
            },
            "multitf": {
                "confluence_score": 75,
                "alignment": "bearish",
                "timeframes": {"4h": "bearish", "1h": "bearish", "15m": "mixed"},
            },
        }
        save_json(REPORTS_DIR / "CHART_ANALYSIS.json", chart_data)
        log("[SIMULATE] Created CHART_ANALYSIS.json")
        return True

    elif stage == "market_analysis":
        # Load candles for condition detection
        candles = load_json(REPORTS_DIR / "CANDLES.json", {})
        condition = detect_market_condition(candles)
        condition_params = get_condition_params(condition)
        
        market_condition = {
            "timestamp": datetime.now().isoformat(),
            "condition": condition,
            "description": condition_params["description"],
            "bias": condition_params["bias"],
            "size_mult": condition_params["size_mult"],
            "stop_mult": condition_params["stop_mult"],
        }
        save_json(REPORTS_DIR / "MARKET_CONDITION.json", market_condition)
        
        trade_finder = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "market_condition": condition,
            "opportunities": [
                {
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "score": 82,
                    "setup": "bearish_smc",
                    "timeframes": ["4h", "1h"],
                    "reasoning": "Bearish CHoCH on 4h, unfilled FVG above price, high confluence",
                    "entry_zone": [77500, 78000],
                    "stop_loss": 78500,
                    "take_profit": 75000,
                },
                {
                    "symbol": "ETHUSDT",
                    "direction": "short",
                    "score": 71,
                    "setup": "mean_reversion",
                    "timeframes": ["4h"],
                    "reasoning": "Price at upper Bollinger Band, RSI overbought on 4h",
                    "entry_zone": [2160, 2180],
                    "stop_loss": 2200,
                    "take_profit": 2080,
                },
            ],
            "lane_counts": {"divergence": 2, "momentum": 0, "mean_reversion": 1, "funding": 0, "catalyst": 0, "confluence": 1},
        }
        save_json(REPORTS_DIR / "TRADE_FINDER_RESULTS.json", trade_finder)

        macro_bias = {
            "timestamp": datetime.now().isoformat(),
            "bias": "bearish",
            "confidence": 0.7,
            "factors": ["Extreme fear sentiment", "BTC dominance high", "Neutral funding"],
        }
        save_json(REPORTS_DIR / "MACRO_BIAS.json", macro_bias)
        log(f"[SIMULATE] Created TRADE_FINDER_RESULTS.json, MACRO_BIAS.json, MARKET_CONDITION.json ({condition})")
        return True

    elif stage == "opportunity_screener":
        screener = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "min_score": 70,
            "macro_bias": "bearish",
            "opportunities": [
                {
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "score": 82,
                    "setup": "bearish_smc",
                    "entry_zone": [77500, 78000],
                    "stop_loss": 78500,
                    "take_profit": 75000,
                    "r_r": 2.5,
                }
            ],
            "filtered_out": 1,
        }
        save_json(REPORTS_DIR / "SCREENER_RESULTS.json", screener)

        watchlist = {
            "timestamp": datetime.now().isoformat(),
            "watchlist_count": 1,
            "watchlist": [
                {
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "current_price": 77186.45,
                    "entry_zone": [77500.0, 78000.0],
                    "stop_loss": 78500.0,
                    "take_profit": 75000.0,
                    "r_r": 2.5,
                    "score": 82.0,
                }
            ],
        }
        save_json(REPORTS_DIR / "WATCHLISTS.json", watchlist)
        log("[SIMULATE] Created SCREENER_RESULTS.json and WATCHLISTS.json")
        return True

    elif stage == "entry_watch":
        # Simulate price near entry zone
        entry_signals = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "watchlist_count": 1,
            "signals_count": 1,
            "signals": [
                {
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "trigger_price": 77550.0,
                    "current_price": 77186.45,
                    "score": 82.0,
                    "setup": "bearish_smc",
                    "reasoning": "Price entered short zone at 77550",
                }
            ],
        }
        save_json(REPORTS_DIR / "ENTRY_SIGNALS.json", entry_signals)

        trigger_state = {
            "timestamp": datetime.now().isoformat(),
            "triggers": [{"symbol": "BTCUSDT", "status": "triggered", "price": 77550.0}],
        }
        save_json(REPORTS_DIR / "TRIGGER_STATE.json", trigger_state)
        log("[SIMULATE] Created ENTRY_SIGNALS.json and TRIGGER_STATE.json")
        return True

    elif stage == "execution":
        trades = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "trades": [
                {
                    "id": f"sim_{int(time.time())}",
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "entry_price": 77550.0,
                    "size": 0.1,
                    "stop_loss": 78500.0,
                    "take_profit": 75000.0,
                    "status": "open",
                    "opened_at": datetime.now().isoformat(),
                    "pnl": 0.0,
                }
            ],
        }
        save_json(REPORTS_DIR / "PAPER_TRADES.json", trades)
        log("[SIMULATE] Created PAPER_TRADES.json with 1 open trade")
        return True

    elif stage == "position_management":
        position = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "positions": [
                {
                    "symbol": "BTCUSDT",
                    "direction": "short",
                    "entry_price": 77550.0,
                    "current_price": 77186.45,
                    "size": 0.1,
                    "unrealized_pnl": 36.4,
                    "status": "open",
                    "stop_loss": 78500.0,
                    "take_profit": 75000.0,
                }
            ],
        }
        save_json(REPORTS_DIR / "POSITION_STATUS.json", position)

        risk = {
            "timestamp": datetime.now().isoformat(),
            "portfolio_value": 10000.0,
            "open_exposure": 775.5,
            "drawdown_pct": 0.36,
            "max_drawdown_pct": 2.0,
            "status": "healthy",
        }
        save_json(REPORTS_DIR / "RISK_REPORT.json", risk)
        log("[SIMULATE] Created POSITION_STATUS.json and RISK_REPORT.json")
        return True

    elif stage == "closeout_review":
        closeouts = {
            "timestamp": datetime.now().isoformat(),
            "simulated": True,
            "closed_trades": [],
            "message": "No trades reached closeout conditions",
        }
        save_json(REPORTS_DIR / "TRADE_CLOSEOUTS.json", closeouts)

        learning = {
            "timestamp": datetime.now().isoformat(),
            "learnings": [
                {
                    "type": "simulation",
                    "message": "Pipeline completed full cycle with simulated data",
                    "stage": "all",
                }
            ],
        }
        save_json(REPORTS_DIR / "LEARNING_QUEUE.json", learning)
        log("[SIMULATE] Created TRADE_CLOSEOUTS.json and LEARNING_QUEUE.json")
        return True

    return True


def load_research_context():
    """Load research context for pipeline integration."""
    path = REPORTS_DIR / "RESEARCH_CONTEXT.json"
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            return json.load(f)
    except:
        return None


def load_json(path, default=None):
    if not os.path.exists(path):
        return default if default is not None else {}
    try:
        with open(path) as f:
            return json.load(f)
    except:
        return default if default is not None else {}


def normalize_direction(d):
    """Normalize direction: short->bearish, long->bullish."""
    if d == "short":
        return "bearish"
    if d == "long":
        return "bullish"
    return d


def calculate_ema(prices, period):
    """Calculate EMA for a list of prices."""
    if len(prices) < period:
        return None
    ema = sum(prices[:period]) / period
    multiplier = 2 / (period + 1)
    for price in prices[period:]:
        ema = (price - ema) * multiplier + ema
    return ema


def calculate_atr(highs, lows, closes, period=14):
    """Calculate Average True Range."""
    if len(highs) < period + 1:
        return None
    trs = []
    for i in range(1, len(closes)):
        high = highs[i] if i < len(highs) else closes[i]
        low = lows[i] if i < len(lows) else closes[i]
        tr = max(high - low, abs(high - closes[i-1]), abs(low - closes[i-1]))
        trs.append(tr)
    return sum(trs[-period:]) / period if trs else None


def calculate_bb_width(closes, period=20):
    """Calculate Bollinger Band width as a measure of volatility."""
    if len(closes) < period:
        return None
    recent = closes[-period:]
    sma = sum(recent) / period
    std = (sum((c - sma) ** 2 for c in recent) / period) ** 0.5
    upper = sma + 2 * std
    lower = sma - 2 * std
    return (upper - lower) / sma if sma > 0 else None


def detect_market_condition(candles_data):
    """Detect current market condition from candle data.
    
    Args:
        candles_data: Dict, can be either:
            - {"close": [...], "high": [...], "low": [...], "volume": [...]} (flat)
            - {"BTCUSDT": {"4h": [{"close": ..., "high": ..., ...}, ...], ...}} (nested)
    
    Returns: 'bull_trend', 'bear_trend', 'ranging', 'volatile', 'low_liquidity', 'unknown'
    """
    try:
        # Handle nested format: {"BTCUSDT": {"4h": [{...}, ...]}}
        if "BTCUSDT" in candles_data or "ETHUSDT" in candles_data:
            # Get first available symbol and timeframe
            symbol_data = next(iter(candles_data.values()))
            if isinstance(symbol_data, dict):
                timeframe_data = next(iter(symbol_data.values()))
            else:
                timeframe_data = symbol_data
            
            if isinstance(timeframe_data, list) and len(timeframe_data) > 0:
                closes = [c.get("close", c.get("close_")) for c in timeframe_data]
                highs = [c.get("high", c.get("high_")) for c in timeframe_data]
                lows = [c.get("low", c.get("low_")) for c in timeframe_data]
                volumes = [c.get("volume", c.get("vol")) for c in timeframe_data]
            else:
                return "unknown"
        else:
            # Flat format
            closes = candles_data.get("close", candles_data.get("closes", []))
            highs = candles_data.get("high", candles_data.get("highs", []))
            lows = candles_data.get("low", candles_data.get("lows", []))
            volumes = candles_data.get("volume", candles_data.get("volumes", []))
        
        if len(closes) < 50:
            return "unknown"
        
        # Calculate EMAs
        ema20 = calculate_ema(closes, 20)
        ema50 = calculate_ema(closes, 50)
        
        if ema20 is None or ema50 is None:
            return "unknown"
        
        current_price = closes[-1]
        ema_trend = "bullish" if ema20 > ema50 else "bearish"
        price_vs_ema = "above" if current_price > ema20 else "below"
        
        # Calculate BB width for ranging detection (measure of volatility compression)
        bb_width = calculate_bb_width(closes, 20)
        bb_sma = 0.05  # Typical BB width is ~5% of price
        bb_ratio = bb_width / bb_sma if bb_width and bb_width > 0 else 1.0
        
        # Volume analysis
        avg_volume = sum(volumes[-20:]) / 20 if len(volumes) >= 20 else sum(volumes) / max(len(volumes), 1)
        current_volume = volumes[-1] if volumes else avg_volume
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0
        
        # Calculate ATR for volatility detection
        atr = calculate_atr(highs, lows, closes, 14)
        # Compare to price for normalized ATR
        atr_pct = (atr / current_price * 100) if atr and current_price > 0 else 0.5
        
        # Determine condition
        if volume_ratio < 0.3:
            return "low_liquidity"
        
        # High ATR% means volatile
        if atr_pct > 3.0:
            return "volatile"
        
        # Tight BB means ranging
        if bb_ratio < 0.5:
            return "ranging"
        
        if ema_trend == "bullish" and price_vs_ema == "above":
            return "bull_trend"
        
        if ema_trend == "bearish" and price_vs_ema == "below":
            return "bear_trend"
        
        # Default to ranging if unclear
        return "ranging"
        
    except Exception as e:
        return "unknown"


def get_condition_params(condition):
    """Get position sizing and stop params for a market condition."""
    params = {
        "bull_trend": {"size_mult": 1.0, "stop_mult": 1.5, "bias": "long", "description": "Long bias, normal size"},
        "bear_trend": {"size_mult": 0.75, "stop_mult": 2.0, "bias": "short", "description": "Short bias, reduced size"},
        "ranging": {"size_mult": 0.5, "stop_mult": 1.0, "bias": "neutral", "description": "Mean reversion, small size"},
        "volatile": {"size_mult": 0.5, "stop_mult": 2.5, "bias": "neutral", "description": "Reduce exposure, wider stops"},
        "low_liquidity": {"size_mult": 0.25, "stop_mult": 3.0, "bias": "neutral", "description": "Skip entries, minimal exposure"},
        "unknown": {"size_mult": 0.5, "stop_mult": 2.0, "bias": "neutral", "description": "Default caution"},
    }
    return params.get(condition, params["unknown"])


def apply_research_boosts(opportunities, research_context):
    """Apply research context boosts to trade opportunities."""
    if not research_context:
        return opportunities
    
    boosted = []
    for opp in opportunities:
        symbol = opp.get("symbol", "")
        direction = opp.get("direction", "")
        score = opp.get("score", 0)
        
        # Normalize direction for comparison
        norm_dir = normalize_direction(direction)
        
        boost = 0
        reasons = []
        
        # Catalyst alignment
        catalysts = research_context.get("catalysts", {})
        if catalysts.get("bias") == norm_dir:
            boost += 10
            reasons.append("Catalyst alignment")
        
        # Pattern match
        patterns = research_context.get("patterns", {})
        if patterns.get("matched_patterns", 0) > 0 and patterns.get("avg_win_rate", 0) > 0.6:
            boost += 8
            reasons.append(f"Pattern match {patterns['avg_win_rate']:.0%}")
        
        # TradingView confluence
        tv = research_context.get("tradingview", {})
        if tv.get("sentiment") == norm_dir:
            boost += 5
            reasons.append("TV sentiment confluence")
        
        # Past playbook check
        past = research_context.get("past_playbooks", {})
        if past.get("win_rate", 0) < 0.4:
            boost -= 10
            reasons.append("Poor historical performance")
        elif past.get("win_rate", 0) > 0.6 and patterns.get("matched_patterns", 0) > 0:
            boost += 5
            reasons.append("Strong historical performance")
        
        new_score = min(100, score + boost)
        opp["original_score"] = score
        opp["score"] = new_score
        opp["research_boost"] = boost
        opp["research_reasons"] = reasons
        boosted.append(opp)
    
    return boosted


def check_stage_outputs(stage):
    """Check if all required outputs exist and are fresh."""
    config = STAGE_CONFIG[stage]
    outputs = config["outputs"]

    issues = []
    for output in outputs:
        path = REPORTS_DIR / output
        if not path.exists():
            issues.append(f"Missing: {output}")
        else:
            age = get_file_age_minutes(path)
            if age > 30:  # Older than 30 minutes is stale
                issues.append(f"Stale ({age:.0f}min): {output}")

    return issues


def diagnose_and_fix(stage, issues, simulate=False):
    """Diagnose issues and spawn fix agents if needed."""
    log(f"DIAGNOSE {stage}: {issues}")

    if simulate:
        log("[SIMULATE] Would fix issues automatically")
        return True

    # Try to fix common issues
    for issue in issues:
        if "Missing" in issue or "Stale" in issue:
            # Re-run the stage script
            log(f"Attempting fix: re-running {stage}")
            if run_stage_script(stage, simulate=False):
                new_issues = check_stage_outputs(stage)
                if not new_issues:
                    log(f"Fix successful for {stage}")
                    return True

    # If auto-fix failed, spawn a dedicated fix agent
    fix_goal = f"Fix pipeline stage '{stage}'. Issues: {issues}. Run the stage script, check outputs, and report back."
    log(f"Spawning fix agent for {stage}")
    return spawn_hermes_agent(stage, fix_goal, simulate=simulate)


def run_pipeline(simulate=False, spawn_agents=False, start_stage=0):
    """Run the full pipeline from start_stage to end."""
    log("=" * 60)
    log(f"PIPELINE START: simulate={simulate}, spawn_agents={spawn_agents}")
    log("=" * 60)

    pipeline_state = {
        "started_at": datetime.now().isoformat(),
        "simulate": simulate,
        "spawn_agents": spawn_agents,
        "stages": {},
    }

    for i, stage in enumerate(STAGES[start_stage:], start=start_stage):
        log(f"\n{'='*60}")
        log(f"STAGE {i+1}/{len(STAGES)}: {stage}")
        log(f"{'='*60}")

        # Load research context before market_analysis
        research_context = None
        if stage == "market_analysis":
            research_context = load_research_context()
            if research_context:
                log(f"Research loaded: catalysts={research_context.get('catalysts',{}).get('bias','none')}, "
                    f"patterns={research_context.get('patterns',{}).get('matched_patterns',0)} matched")
            else:
                log("WARNING: No research context available")

        # Check dependencies (previous stage must be complete)
        if i > 0:
            prev_stage = STAGES[i-1]
            prev_state = pipeline_state["stages"].get(prev_stage, {})
            if not prev_state.get("success", False):
                log(f"BLOCKED: Previous stage '{prev_stage}' failed")
                pipeline_state["stages"][stage] = {"status": "blocked", "reason": f"{prev_stage} failed"}
                break

        # Run the stage
        if spawn_agents:
            goal = f"Execute pipeline stage '{stage}'. Check outputs and report success/failure."
            success = spawn_hermes_agent(stage, goal, simulate=simulate)
        else:
            success = run_stage_script(stage, simulate=simulate)

        # Apply research boosts after market_analysis simulation
        if stage == "market_analysis" and simulate and research_context:
            log("Applying research boosts to opportunities...")
            trade_results = load_json(REPORTS_DIR / "TRADE_FINDER_RESULTS.json", {})
            opportunities = trade_results.get("opportunities", [])
            if opportunities:
                boosted = apply_research_boosts(opportunities, research_context)
                trade_results["opportunities"] = boosted
                trade_results["research_applied"] = True
                save_json(REPORTS_DIR / "TRADE_FINDER_RESULTS.json", trade_results)
                for opp in boosted:
                    log(f"  {opp['symbol']} {opp['direction']}: {opp['original_score']} -> {opp['score']} "
                        f"(boost: {opp['research_boost']:+d}, reasons: {opp['research_reasons']})")

        # Check outputs
        issues = check_stage_outputs(stage)

        if issues:
            log(f"ISSUES FOUND: {issues}")
            if simulate:
                # In simulate mode, auto-fix by regenerating
                log("[SIMULATE] Auto-fixing by regenerating data")
                simulate_stage(stage)
                issues = check_stage_outputs(stage)

            if issues and not simulate:
                # Try to diagnose and fix
                success = diagnose_and_fix(stage, issues, simulate=simulate)
                issues = check_stage_outputs(stage)

        stage_result = {
            "status": "complete" if success and not issues else "failed",
            "success": success and not issues,
            "issues": issues,
            "completed_at": datetime.now().isoformat(),
        }
        pipeline_state["stages"][stage] = stage_result

        if not stage_result["success"]:
            log(f"STAGE FAILED: {stage}")
            if not simulate:
                break  # Stop pipeline on failure in live mode

    # Save pipeline state
    save_json(STATE_DIR / "pipeline_master_state.json", pipeline_state)

    # Summary
    log(f"\n{'='*60}")
    log("PIPELINE SUMMARY")
    log(f"{'='*60}")
    for stage, result in pipeline_state["stages"].items():
        status = "✅" if result["success"] else "❌"
        log(f"  {status} {stage}: {result['status']}")
        if result["issues"]:
            for issue in result["issues"]:
                log(f"      - {issue}")

    all_success = all(r["success"] for r in pipeline_state["stages"].values())
    log(f"\nOverall: {'ALL STAGES PASSED' if all_success else 'SOME STAGES FAILED'}")
    return all_success


def main():
    parser = argparse.ArgumentParser(description="Hermes Pipeline Master Orchestrator")
    parser.add_argument("--mode", choices=["live", "simulate", "diagnose"], default="simulate",
                        help="Run mode: live (real data), simulate (test data), diagnose (find and fix)")
    parser.add_argument("--spawn-agents", action="store_true",
                        help="Spawn Hermes agents for each stage instead of running scripts directly")
    parser.add_argument("--start-stage", type=int, default=0,
                        help="Start from stage N (0=data_collection)")
    args = parser.parse_args()

    simulate = args.mode == "simulate"
    diagnose = args.mode == "diagnose"

    if diagnose:
        log("DIAGNOSE MODE: Running simulation to find issues")
        simulate = True

    success = run_pipeline(
        simulate=simulate,
        spawn_agents=args.spawn_agents,
        start_stage=args.start_stage,
    )

    if diagnose:
        log("\nDIAGNOSIS COMPLETE")
        log("Check pipeline_master_state.json for detailed results")

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
