# Hermes Trading System — Integrated Architecture

## Overview

Three orchestration options working together:
- **Option A (Master Script)**: Core trading pipeline — active coordinator
- **Option B (Kanban)**: Independent research agents — feed into pipeline
- **Option C (Cron Jobs)**: Fallback health checks + fast monitoring

## System Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           RESEARCH LAYER (Kanban)                           │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐       │
│  │   YouTube    │ │ TradingView  │ │  Catalysts   │ │   Patterns   │       │
│  │   Analyzer   │ │   Ideas      │ │   Research   │ │  Librarian   │       │
│  └──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘       │
│         └─────────────────┴─────────────────┴─────────────────┘              │
│                              ↓                                               │
│                    ┌─────────────────┐                                       │
│                    │ Research Aggreg │                                       │
│                    │   (combines)    │                                       │
│                    └────────┬────────┘                                       │
└─────────────────────────────┼────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                         TRADING PIPELINE (Master)                           │
│                                                                              │
│  data_collection → chart_analysis → market_analysis → opportunity_screener   │
│       ↓                                                                        │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│  │   Prices    │ → │    SMC      │ → │  Research   │ → │   Score     │   │
│  │   Candles   │    │ Multi-TF    │    │   Context   │    │  Filter     │   │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘   │
│                              ↑                                               │
│                    ┌─────────────────┐                                       │
│                    │ Research Feeds  │ ←── from Research Layer                │
│                    │ (catalysts,     │                                       │
│                    │  patterns, bias)│                                       │
│                    └─────────────────┘                                       │
│                              ↓                                               │
│  entry_watch → execution → position_management → closeout_review            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────────────┐
│                      FALLBACK LAYER (Cron Jobs)                             │
│  • Health monitor (every 10 min)                                            │
│  • Fast price check (every minute)                                          │
│  • Model routing quota check (every 15 min)                                 │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Option A: Master Script (Core Pipeline)

**File**: `/root/.hermes/scripts/hermes_pipeline_master.py`
**Schedule**: Every 5 minutes via cron
**Purpose**: Active coordinator that runs all stages sequentially

### Stages

| # | Stage | Script | Skills | Timeout |
|---|-------|--------|--------|---------|
| 1 | data_collection | `hermes-pipeline-data_collection.sh` | market-analysis-collection | 120s |
| 2 | chart_analysis | `hermes-pipeline-chart_analysis.sh` | tradingview-mcp, technical-analysis | 180s |
| 3 | market_analysis | `hermes-pipeline-market_analysis.sh` | divergence-scanner, macro-analyst | 300s |
| 4 | opportunity_screener | `hermes-pipeline-opportunity_screener.sh` | model-routing | 60s |
| 5 | entry_watch | `hermes-pipeline-entry_watch.sh` | entry-watch | 60s |
| 6 | execution | `hermes-pipeline-execution.sh` | go-trader | 60s |
| 7 | position_management | `hermes-pipeline-position_management.sh` | chimera-paper-watch | 60s |
| 8 | closeout_review | `hermes-pipeline-closeout_review.sh` | chimera-learning-system | 120s |

### Features
- Checks previous stage before advancing
- Validates outputs exist and are fresh
- Auto-fix: re-runs failed stages or spawns fix agents
- Simulation mode for testing
- Full state tracking in JSON
- **Research integration**: boosts scores based on catalyst/pattern/tradingview confluence

### Market Condition Handling

| Condition | Indicators | Pipeline Behavior |
|-----------|------------|-----------------|
| **Bull Trend** | EMA20 > EMA50, HH/HL pattern, bullish macro | Long bias, tighter stops, larger size |
| **Bear Trend** | EMA20 < EMA50, LH/LL pattern, bearish macro | Short bias, wider stops, smaller size |
| **Ranging** | ATR < 20-day avg, tight BB squeeze | Mean reversion plays, breakout confirmation required |
| **Volatile** | ATR > 2x 20-day avg | Reduce size, widen stops, fewer entries |
| **Low Liquidity** | Volume < 30% 20-day avg, spread widening | Skip entries, no new positions |

## Option B: Kanban (Research Agents)

**File**: `/root/.hermes/scripts/hermes_pipeline_kanban.py`
**Purpose**: Independent research tasks that feed into pipeline

### Research Tasks

| Task | Profile | Skills | Schedule | Output |
|------|---------|--------|----------|--------|
| YouTube Analysis | default | youtube-content | Every 6h | `research/youtube/` |
| TradingView Ideas | chart-analyzer | tradingview-mcp | Every 6h | `research/tradingview/` |
| Catalyst Research | default | news-briefing, macro-calendar | Every 4h | `research/catalysts/` |
| Pattern Librarian | default | web, search | Every 8h | `research/patterns/` |
| Past Playbook Review | default | chimera-learning-system | Every 12h | `research/past_playbooks/` |

### How Research Feeds Into Pipeline

1. Kanban tasks run independently on their own schedules
2. Each task writes findings to `/root/.hermes/trading/research/<topic>/`
3. Master script's `market_analysis` stage reads research outputs
4. Research context is merged into trade signals:
   - Catalyst alignment boosts score
   - Pattern match validates setup
   - Past playbook performance adjusts confidence

### Research Aggregator

**File**: `/root/.hermes/scripts/hermes_research_aggregator.py`

Combines all research into a single `RESEARCH_CONTEXT.json`:
```json
{
  "timestamp": "2026-05-19T21:45:00",
  "catalysts": { "bias": "bearish", "events": [...] },
  "patterns": { "matched": [...], "confidence": 0.8 },
  "youtube": { "strategies": [...] },
  "tradingview": { "top_ideas": [...] },
  "past_playbooks": { "win_rate": 0.65, "lessons": [...] }
}
```

## Option C: Cron Jobs (Fallback)

**Purpose**: Health monitoring and fast checks when master is down

| Job | Schedule | Purpose |
|-----|----------|---------|
| hermes-pipeline-health-monitor | */10 * * * * | Check all stages freshness |
| hermes-trading-fast-check | * * * * * | Fast price check for entries |
| hermes-model-routing-quota | */15 * * * * | Check API quotas |

## Data Flow

```
Stage 1: Data Collection
  Input:  None
  Output: CANDLES.json, MARKET_CONTEXT.json, DERIVATIVES.json

Stage 2: Chart Analysis
  Input:  CANDLES.json
  Output: CHART_ANALYSIS.json (SMC, multi-TF, swing)

Stage 3: Market Analysis
  Input:  CANDLES.json, CHART_ANALYSIS.json, RESEARCH_CONTEXT.json
  Output: TRADE_FINDER_RESULTS.json, MACRO_BIAS.json

Stage 4: Opportunity Screener
  Input:  TRADE_FINDER_RESULTS.json, MACRO_BIAS.json
  Output: SCREENER_RESULTS.json, WATCHLISTS.json

Stage 5: Entry Watch
  Input:  WATCHLISTS.json
  Output: ENTRY_SIGNALS.json, TRIGGER_STATE.json

Stage 6: Execution
  Input:  ENTRY_SIGNALS.json
  Output: PAPER_TRADES.json

Stage 7: Position Management
  Input:  PAPER_TRADES.json
  Output: POSITION_STATUS.json, RISK_REPORT.json

Stage 8: Closeout & Review
  Input:  POSITION_STATUS.json
  Output: TRADE_CLOSEOUTS.json, LEARNING_QUEUE.json
```

## Research Integration Points

### 1. Catalyst Boost
If catalyst research shows bearish macro and technical analysis shows bearish SMC:
- Score boost: +10 points
- Confidence: high

### 2. Pattern Validation
If pattern librarian found a matching pattern with 70%+ win rate:
- Validate setup alignment
- Adjust position size based on pattern R:R

### 3. TradingView Confluence
If TradingView ideas align with internal signals:
- Confirmation boost: +5 points
- Note community sentiment

### 4. Past Playbook Adjustment
If similar setup had poor performance historically:
- Reduce score
- Tighten stop loss
- Or skip entirely

## State Files

```
/root/.hermes/trading/.pipeline/state/
├── pipeline_master_state.json      # Master script state
├── data_collection.json           # Stage 1 state
├── chart_analysis.json            # Stage 2 state
├── market_analysis.json           # Stage 3 state
├── opportunity_screener.json      # Stage 4 state
├── entry_watch.json              # Stage 5 state
├── execution.json                # Stage 6 state
├── position_management.json       # Stage 7 state
└── closeout_review.json          # Stage 8 state

/root/.hermes/trading/research/
├── strategies/                   # Strategy research output
├── catalysts/                    # Catalyst reports
├── patterns/                    # Pattern playbooks
├── tradingview/                  # TV ideas
└── past_playbooks/              # Historical review
```

## Error Handling

### Stage Failure
1. Master detects missing/stale outputs
2. Attempts auto-fix (re-run script)
3. If auto-fix fails, spawns Hermes fix agent
4. If fix agent fails, marks stage blocked
5. Pipeline stops at blocked stage
6. Health monitor alerts on blocked stages

### Research Stale
1. Master checks research file age
2. If older than threshold, logs warning
3. Does NOT block pipeline (research is additive)
4. Kanban dispatcher will spawn new research task

## Simulation Mode

Test the full pipeline with simulated data:
```bash
python3 /root/.hermes/scripts/hermes_pipeline_master.py --mode simulate
```

Generates:
- Fake market data
- Fake chart analysis
- Fake trade signals
- Fake executions
- Verifies all stages complete

## Market Conditions & Adaptive Behavior

The pipeline adapts to market conditions detected from data:

### Bull Trend Detection
```
Criteria: EMA20 > EMA50 AND price > EMA20 AND macro_bullish
Pipeline: Long bias, entry on pullbacks to EMA20, TP at recent highs
Size: 1.0x base
```

### Bear Trend Detection
```
Criteria: EMA20 < EMA50 AND price < EMA20 AND macro_bearish
Pipeline: Short bias, entry on rallies to EMA20, TP at recent lows
Size: 0.75x base (higher volatility)
```

### Ranging Market
```
Criteria: ATR < 20-day SMA(ATR) AND BB_width < 0.5 * 20-day avg
Pipeline: Mean reversion, buy support sell resistance
Size: 0.5x base (uncertainty)
```

### High Volatility
```
Criteria: ATR > 2x 20-day SMA(ATR) OR funding > 0.1%
Pipeline: Reduced size, wider stops, require stronger confluence
Size: 0.5x base
```

## Files

| File | Purpose |
|------|---------|
| `/root/.hermes/scripts/hermes_pipeline_master.py` | Master orchestrator |
| `/root/.hermes/scripts/hermes_pipeline_kanban.py` | Kanban task manager |
| `/root/.hermes/scripts/hermes_research_aggregator.py` | Research combiner |
| `/root/.hermes/trading/ARCHITECTURE.md` | This document |
| `/root/.hermes/trading/AGENTS.md` | Agent profiles |
| `/root/.hermes/trading/PIPELINE_ORCHESTRATION.md` | Orchestration details |

## YouTube Channels (Crypto Education Sources)

| Channel | Focus | URL |
|---------|-------|-----|
| CryptoCred | Bitcoin fundamentals, DCA, HODL | youtube.com/@CryptoCred |
| Coin Bureau | Project analysis, DeFi | youtube.com/@CoinBureau |
| Benjamin Cowen | On-chain, macro, cycles | youtube.com/@BenjaminCowen |
| DataDash | Altcoins, DeFi, technicals | youtube.com/@DataDash |

## TradingView Strategy Sources

| Indicator | Author | Description |
|-----------|--------|-------------|
| SMC (Smart Money Concepts) | LuxAlgo | Order blocks, FVGs, liquidity |
| Volume Profile | TradingView | POC, VAH, VAL zones |
| Elliot Wave | TradingView | Wave counting |
| RSI Divergence | TradingView | Regular/hidden divergences |
