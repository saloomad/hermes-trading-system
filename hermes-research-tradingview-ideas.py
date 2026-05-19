#!/usr/bin/env python3
"""
TradingView Ideas Scraper
========================
Scrapes top TradingView ideas and converts them into structured trade setups.

Uses tvremix (cloud MCP) when quota available, falls back to tradingview-jackson
for basic chart analysis.

Output: /root/.hermes/trading/research/tradingview/ideas.json
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Add Hermes scripts to path
sys.path.insert(0, '/root/.hermes/scripts')

TVREMIX_LIMIT_FILE = os.path.expanduser("~/.tvremix_usage.json")
OUTPUT_DIR = Path("/root/.hermes/trading/research/tradingview")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def check_tvremix_quota():
    """Check remaining tvremix calls."""
    try:
        if os.path.exists(TVREMIX_LIMIT_FILE):
            with open(TVREMIX_LIMIT_FILE) as f:
                data = json.load(f)
            # Get total used across both keys
            sd_used = data.get("used_today_sd", 0)
            md_used = data.get("used_today_md", 0)
            total_used = sd_used + md_used
            return max(0, 30 - total_used)
    except:
        pass
    return 0


def get_tradingview_ideas_via_tvremix():
    """Get TradingView ideas using tvremix API."""
    import subprocess
    
    # Use rank_symbol_setups to get top setups - this is the closest to "ideas"
    # since tvremix doesn't have a direct "ideas" endpoint
    result = subprocess.run([
        "python3", "-c", """
import subprocess, json
result = subprocess.run([
    "mcporter", "call", "tvremix.rank_symbol_setups",
    "--args", '{"symbols": ["BTCUSDT", "ETHUSDT", "SOLUSDT"], "focus": "momentum", "top_n": 5}'
], capture_output=True, text=True, timeout=30)
print(result.stdout)
"""
    ], capture_output=True, text=True, timeout=35)
    
    if result.returncode == 0 and result.stdout.strip():
        try:
            return json.loads(result.stdout)
        except:
            return None
    return None


def get_smc_analysis(symbol, timeframe="4h"):
    """Get SMC analysis for a symbol using tvremix."""
    import subprocess
    
    result = subprocess.run([
        "python3", "-c", f"""
import subprocess, json
r = subprocess.run([
    "mcporter", "call", "tvremix.analyze_smc_tool",
    "--args", '{{"symbol": "BINANCE:{symbol}", "interval": "{timeframe}", "count": 300}}'
], capture_output=True, text=True, timeout=30)
print(r.stdout)
"""
    ], capture_output=True, text=True, timeout=35)
    
    if result.returncode == 0 and result.stdout.strip():
        try:
            return json.loads(result.stdout)
        except:
            return None
    return None


def get_multi_timeframe(symbol):
    """Get multi-timeframe analysis."""
    import subprocess
    
    result = subprocess.run([
        "python3", "-c", f"""
import subprocess, json
r = subprocess.run([
    "mcporter", "call", "tvremix.analyze_multi_timeframe",
    "--args", '{{"symbol": "BINANCE:{symbol}"}}'
], capture_output=True, text=True, timeout=30)
print(r.stdout)
"""
    ], capture_output=True, text=True, timeout=35)
    
    if result.returncode == 0 and result.stdout.strip():
        try:
            return json.loads(result.stdout)
        except:
            return None
    return None


def analyze_default_watchlist():
    """Analyze default watchlist when tvremix exhausted."""
    import subprocess
    
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    results = []
    
    for symbol in symbols:
        # Use tradingview-jackson for basic chart analysis
        r = subprocess.run([
            "mcporter", "call", "tradingview-jackson.chart_set_symbol",
            "--symbol", symbol
        ], capture_output=True, text=True, timeout=10)
        
        if r.returncode == 0:
            # Get quote data
            qr = subprocess.run([
                "mcporter", "call", "tradingview-jackson.quote_get"
            ], capture_output=True, text=True, timeout=10)
            
            if qr.returncode == 0:
                try:
                    quote_data = json.loads(qr.stdout)
                    results.append({
                        "symbol": symbol,
                        "price": quote_data.get("last", 0),
                        "volume": quote_data.get("volume", 0),
                        "method": "tradingview-jackson"
                    })
                except:
                    pass
    
    return results


def run():
    """Main execution."""
    timestamp = datetime.now().isoformat()
    quota = check_tvremix_quota()
    
    output = {
        "timestamp": timestamp,
        "quota_remaining": quota,
        "ideas": [],
        "top_setups": [],
        "analysis": []
    }
    
    print(f"[TradingView Ideas] Quota remaining: {quota}")
    
    if quota >= 3:
        # We have tvremix quota - get setups
        print("[TradingView Ideas] Using tvremix for ranking...")
        
        # Get top setups
        setups = get_tradingview_ideas_via_tvremix()
        if setups:
            output["top_setups"] = setups
            print(f"[TradingView Ideas] Found {len(setups.get('results', []))} setups")
        
        # Get SMC analysis for top symbols
        for symbol in ["BTCUSDT", "ETHUSDT", "SOLUSDT"]:
            smc = get_smc_analysis(symbol)
            if smc:
                output["analysis"].append({
                    "symbol": symbol,
                    "type": "smc",
                    "data": smc
                })
                print(f"[TradingView Ideas] SMC analysis for {symbol}")
    
    elif quota == 0:
        # tvremix exhausted - use tradingview-jackson
        print("[TradingView Ideas] tvremix exhausted - using tradingview-jackson...")
        
        results = analyze_default_watchlist()
        output["analysis"] = results
        output["fallback"] = True
        print(f"[TradingView Ideas] Analyzed {len(results)} symbols via jackson")
    
    # Save output
    output_file = OUTPUT_DIR / "ideas.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"[TradingView Ideas] Saved to {output_file}")
    return output


if __name__ == "__main__":
    run()
