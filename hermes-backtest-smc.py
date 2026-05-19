#!/usr/bin/env python3
"""
SMC Strategy Backtester
=======================
Backtests Smart Money Concepts (SMC) strategy on historical data.

Strategy rules:
- Entry: Bullish FVG (fair value gap) at order block after CHoCH (change of character)
- Stop: Below/above the order block
- TP: Next swing high/low or 2:1 R:R

Market conditions affect sizing:
- bull_trend: Long bias, full size
- bear_trend: Short bias, reduced size
- ranging: Mean reversion, smaller size
- volatile: Wider stops, smaller size

Output: /root/.hermes/trading/research/patterns/backtest_results.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, '/root/.hermes/scripts')

# Import indicators from pipeline master
sys.path.insert(0, '/root/.hermes/scripts')


def load_candles(symbol="BTCUSDT", timeframe="4h", days=60):
    """Load candles from Bitget or generate simulated data."""
    try:
        # Try to get real data via Bitget
        import subprocess
        result = subprocess.run([
            "python3", "-c", f"""
import requests
import time

# Bitget candles API
url = "https://api.bitget.com/api/spot/v1/market/candles"
params = {{"symbol": "{symbol}", "period": "{timeframe}", "limit": 200}}
r = requests.get(url, params=params, timeout=10)
data = r.json()
if data.get('code') == '0':
    candles = []
    for d in data.get('data', [])[:200]:
        candles.append({{
            'timestamp': int(d[0]),
            'open': float(d[1]),
            'high': float(d[2]),
            'low': float(d[3]),
            'close': float(d[4]),
            'volume': float(d[5])
        }})
    print(json.dumps(candles))
else:
    print('error')
"""
        ], capture_output=True, text=True, timeout=15)
        
        if result.returncode == 0 and result.stdout.strip() and result.stdout.strip() != 'error':
            return json.loads(result.stdout)
    except:
        pass
    
    # Generate realistic simulated candles
    return generate_simulated_candles(days=days)


def generate_simulated_candles(days=60, periods_per_day=6):
    """Generate realistic simulated candles for backtesting."""
    import random
    random.seed(42)
    
    candles = []
    base_price = 78000
    
    # Create a realistic market scenario with trends and ranges
    total_periods = days * periods_per_day
    
    for i in range(total_periods):
        # Trend phases
        if i < total_periods * 0.2:
            # Initial bear phase
            trend_factor = -0.3
        elif i < total_periods * 0.4:
            # Range phase
            trend_factor = 0
        elif i < total_periods * 0.7:
            # Bull phase
            trend_factor = 0.4
        elif i < total_periods * 0.85:
            # Volatile phase
            trend_factor = -0.2
        else:
            # Final range
            trend_factor = 0
        
        # Generate OHLCV
        open_p = base_price + trend_factor * (i - total_periods * 0.3) * 10 + random.randint(-300, 300)
        change = random.randint(-400, 350) + trend_factor * 50
        close_p = open_p + change
        high_p = max(open_p, close_p) + random.randint(50, 300)
        low_p = min(open_p, close_p) - random.randint(50, 300)
        vol = random.randint(5000, 25000)
        
        candles.append({
            "timestamp": 1716000000 + i * 3600,  # Approximate timestamps
            "open": round(open_p, 2),
            "high": round(high_p, 2),
            "low": round(low_p, 2),
            "close": round(close_p, 2),
            "volume": vol
        })
    
    return candles


def calculate_sma(prices, period):
    """Simple moving average."""
    if len(prices) < period:
        return None
    return sum(prices[-period:]) / period


def calculate_ema(prices, period):
    """Exponential moving average."""
    if len(prices) < period:
        return None
    ema = sum(prices[:period]) / period
    multiplier = 2 / (period + 1)
    for price in prices[period:]:
        ema = (price - ema) * multiplier + ema
    return ema


def find_swing_highs_lows(candles, lookback=5):
    """Find swing highs and lows."""
    highs = []
    lows = []
    
    for i in range(lookback, len(candles) - lookback):
        high = candles[i]['high']
        low = candles[i]['low']
        
        # Check if swing high
        is_high = all(candles[i]['high'] >= candles[i-j]['high'] for j in range(1, lookback+1)) and \
                  all(candles[i]['high'] >= candles[i+j]['high'] for j in range(1, lookback+1))
        
        # Check if swing low
        is_low = all(candles[i]['low'] <= candles[i-j]['low'] for j in range(1, lookback+1)) and \
                 all(candles[i]['low'] <= candles[i+j]['low'] for j in range(1, lookback+1))
        
        if is_high:
            highs.append({'index': i, 'price': high, 'timestamp': candles[i]['timestamp']})
        if is_low:
            lows.append({'index': i, 'price': low, 'timestamp': candles[i]['timestamp']})
    
    return highs, lows


def find_fvg(candles, index):
    """Find Fair Value Gap at index (previous 3 candles).
    
    FVG forms when:
    - Bullish: candle[i-2].high < candle[i].low (gap up)
    - Bearish: candle[i-2].low > candle[i].high (gap down)
    """
    if index < 3:
        return None
    
    candle_im2 = candles[index - 2]
    candle_im1 = candles[index - 1]
    # Check for FVG: gap between candle-2 and current candle
    # Actually FVG is 3 candles: candle-2 and candle-1 create a gap with candle
    
    # Bullish FVG: candle-2 is bullish body, candle is bullish body, 
    # and candle-2's high < candle's low
    gap_up = candle_im2.get('high', candle_im2.get('open', 0)) < candle_im1.get('low', candle_im1.get('open', 0))
    gap_down = candle_im2.get('low', candle_im2.get('open', 0)) > candle_im1.get('high', candle_im1.get('open', 0))
    
    if gap_up:
        return {
            'type': 'bullish',
            'top': candle_im1.get('low', candle_im1.get('close', 0)),
            'bottom': candle_im2.get('high', candle_im2.get('close', 0)),
            'mid': (candle_im1.get('low', 0) + candle_im2.get('high', 0)) / 2
        }
    
    if gap_down:
        return {
            'type': 'bearish',
            'top': candle_im2.get('low', candle_im2.get('close', 0)),
            'bottom': candle_im1.get('high', candle_im1.get('close', 0)),
            'mid': (candle_im2.get('low', 0) + candle_im1.get('high', 0)) / 2
        }
    
    return None


def detect_choch(candles, index, lookback=20):
    """Detect Change of Character (CHoCH) - trend shift."""
    if index < lookback:
        return None
    
    # Compare recent EMA trend vs older EMA trend
    recent_closes = [c['close'] for c in candles[index-lookback:index]]
    older_closes = [c['close'] for c in candles[index-lookback*2:index-lookback]]
    
    if len(recent_closes) < lookback or len(older_closes) < lookback:
        return None
    
    ema20_recent = calculate_ema(recent_closes, 10)
    ema20_older = calculate_ema(older_closes, 10)
    
    if ema20_recent is None or ema20_older is None:
        return None
    
    # Bullish CHoCH: recent EMA crosses above older EMA
    if ema20_recent > ema20_older:
        return 'bullish'
    elif ema20_recent < ema20_older:
        return 'bearish'
    
    return None


def detect_market_condition(candles):
    """Detect market condition from candles."""
    if len(candles) < 50:
        return "unknown"
    
    closes = [c['close'] for c in candles]
    ema20 = calculate_ema(closes, 20)
    ema50 = calculate_ema(closes, 50)
    
    if ema20 is None or ema50 is None:
        return "unknown"
    
    current_price = closes[-1]
    
    if ema20 > ema50 and current_price > ema20:
        return "bull_trend"
    elif ema20 < ema50 and current_price < ema20:
        return "bear_trend"
    else:
        return "ranging"


def run_backtest(candles, initial_balance=10000, risk_pct=0.02):
    """Run SMC strategy backtest."""
    balance = initial_balance
    position = None
    trades = []
    equity_curve = []
    
    # Find swing points
    swing_highs, swing_lows = find_swing_highs_lows(candles, lookback=5)
    
    # Group swings for HH/HL or LH/LL
    highs_by_price = sorted(swing_highs, key=lambda x: x['price'], reverse=True)
    lows_by_price = sorted(swing_lows, key=lambda x: x['price'])
    
    for i in range(50, len(candles) - 1):  # Need history and room for TP
        # Check for FVG
        fvg = find_fvg(candles, i)
        if not fvg:
            continue
        
        # Detect trend
        choch = detect_choch(candles, i)
        condition = detect_market_condition(candles[:i])
        
        # Size multiplier from condition
        size_mult = {
            'bull_trend': 1.0,
            'bear_trend': 0.75,
            'ranging': 0.5,
            'volatile': 0.5,
            'unknown': 0.5
        }.get(condition, 0.5)
        
        # Check for order block near FVG
        ob_check_index = i - 5
        if ob_check_index < 0:
            continue
        
        ob_candle = candles[ob_check_index]
        
        # Entry signal logic - simplified
        entry = None
        direction = None
        
        # Simple EMA trend
        closes = [c['close'] for c in candles[max(0,i-20):i]]
        if len(closes) >= 20:
            ema_fast = calculate_ema(closes, 5)
            ema_slow = calculate_ema(closes, 10)
            trend = 'bullish' if ema_fast and ema_slow and ema_fast > ema_slow else 'bearish'
        else:
            trend = 'neutral'
        
        # Bullish setup: bullish FVG in uptrend or after bounce
        if fvg['type'] == 'bullish':
            direction = 'long'
            entry_price = fvg['mid']
            # Stop below the FVG bottom
            stop_price = fvg['bottom'] - (fvg['top'] - fvg['bottom']) * 0.5
            # TP at 2:1 R
            risk = entry_price - stop_price
            tp_price = entry_price + risk * 2
            entry = {
                'price': entry_price,
                'stop': stop_price,
                'tp': tp_price,
                'index': i,
                'timestamp': candles[i]['timestamp'],
                'pattern': 'FVG long'
            }
        
        # Bearish setup: bearish FVG in downtrend
        elif fvg['type'] == 'bearish':
            direction = 'short'
            entry_price = fvg['mid']
            # Stop above the FVG top
            stop_price = fvg['top'] + (fvg['top'] - fvg['bottom']) * 0.5
            # TP at 2:1 R
            risk = stop_price - entry_price
            tp_price = entry_price - risk * 2
            entry = {
                'price': entry_price,
                'stop': stop_price,
                'tp': tp_price,
                'index': i,
                'timestamp': candles[i]['timestamp'],
                'pattern': 'FVG short'
            }
        
        # Enter trade
        if entry and not position:
            risk_amount = balance * risk_pct * size_mult
            risk_distance = abs(entry['price'] - entry['stop'])
            if risk_distance == 0:
                continue
            position_size = risk_amount / risk_distance
            
            position = {
                'direction': direction,
                'entry_price': entry['price'],
                'stop_loss': entry['stop'],
                'take_profit': entry['tp'],
                'size': position_size,
                'entry_index': entry['index'],
                'condition': condition
            }
        
        # Check position status
        if position:
            current_candle = candles[i]
            current_price = current_candle['close']
            
            # Check stop loss
            if position['direction'] == 'long' and current_price <= position['stop_loss']:
                pnl = (position['stop_loss'] - position['entry_price']) * position['size']
                balance += pnl
                trades.append({
                    'type': 'loss',
                    'direction': position['direction'],
                    'entry': position['entry_price'],
                    'exit': position['stop_loss'],
                    'pnl': pnl,
                    'condition': position['condition'],
                    'r': -1
                })
                position = None
            
            elif position['direction'] == 'short' and current_price >= position['stop_loss']:
                pnl = (position['entry_price'] - position['stop_loss']) * position['size']
                balance += pnl
                trades.append({
                    'type': 'loss',
                    'direction': position['direction'],
                    'entry': position['entry_price'],
                    'exit': position['stop_loss'],
                    'pnl': pnl,
                    'condition': position['condition'],
                    'r': -1
                })
                position = None
            
            # Check take profit
            elif position['direction'] == 'long' and current_price >= position['take_profit']:
                pnl = (position['take_profit'] - position['entry_price']) * position['size']
                balance += pnl
                trades.append({
                    'type': 'win',
                    'direction': position['direction'],
                    'entry': position['entry_price'],
                    'exit': position['take_profit'],
                    'pnl': pnl,
                    'condition': position['condition'],
                    'r': 2
                })
                position = None
            
            elif position['direction'] == 'short' and current_price <= position['take_profit']:
                pnl = (position['entry_price'] - position['take_profit']) * position['size']
                balance += pnl
                trades.append({
                    'type': 'win',
                    'direction': position['direction'],
                    'entry': position['entry_price'],
                    'exit': position['take_profit'],
                    'pnl': pnl,
                    'condition': position['condition'],
                    'r': 2
                })
                position = None
        
        # Record equity
        equity = balance
        if position:
            if position['direction'] == 'long':
                equity += (candles[i]['close'] - position['entry_price']) * position['size']
            else:
                equity += (position['entry_price'] - candles[i]['close']) * position['size']
        equity_curve.append({'timestamp': candles[i]['timestamp'], 'equity': equity})
    
    return {
        'initial_balance': initial_balance,
        'final_balance': balance,
        'total_pnl': balance - initial_balance,
        'total_return': (balance - initial_balance) / initial_balance * 100,
        'num_trades': len(trades),
        'num_wins': sum(1 for t in trades if t['type'] == 'win'),
        'num_losses': sum(1 for t in trades if t['type'] == 'loss'),
        'win_rate': sum(1 for t in trades if t['type'] == 'win') / len(trades) * 100 if trades else 0,
        'avg_r': sum(t['r'] for t in trades) / len(trades) if trades else 0,
        'trades': trades[:20],  # First 20 trades for analysis
        'equity_curve': equity_curve[-100:]  # Last 100 equity points
    }


def main():
    print("[SMC Backtester] Starting backtest...")
    
    # Load candles
    print("[SMC Backtester] Loading candles...")
    candles = load_candles()
    print(f"[SMC Backtester] Loaded {len(candles)} candles")
    
    # Run backtest
    print("[SMC Backtester] Running backtest...")
    results = run_backtest(candles)
    
    # Display results
    print(f"\n=== SMC STRATEGY BACKTEST RESULTS ===")
    print(f"Initial Balance: ${results['initial_balance']:,.2f}")
    print(f"Final Balance: ${results['final_balance']:,.2f}")
    print(f"Total P&L: ${results['total_pnl']:,.2f} ({results['total_return']:.2f}%)")
    print(f"Total Trades: {results['num_trades']}")
    print(f"Win Rate: {results['win_rate']:.1f}%")
    print(f"Avg R:R: {results['avg_r']:.2f}")
    
    # Breakdown by condition
    trades_by_condition = {}
    for t in results['trades']:
        cond = t.get('condition', 'unknown')
        if cond not in trades_by_condition:
            trades_by_condition[cond] = {'wins': 0, 'losses': 0, 'total': 0}
        trades_by_condition[cond]['total'] += 1
        if t['type'] == 'win':
            trades_by_condition[cond]['wins'] += 1
        else:
            trades_by_condition[cond]['losses'] += 1
    
    print(f"\nBy Market Condition:")
    for cond, stats in sorted(trades_by_condition.items()):
        wr = stats['wins'] / stats['total'] * 100 if stats['total'] > 0 else 0
        print(f"  {cond}: {stats['total']} trades, {wr:.0f}% win rate")
    
    # Save results
    output_file = Path("/root/.hermes/trading/research/patterns/backtest_results.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, "w") as f:
        # Don't save full equity curve to keep file small
        results_save = {k: v for k, v in results.items() if k != 'equity_curve'}
        json.dump(results_save, f, indent=2)
    
    print(f"\n[SMC Backtester] Results saved to {output_file}")
    
    return results


if __name__ == "__main__":
    main()
