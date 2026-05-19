# Hermes Trading System — Master Runbook

## Quick Start

### 1. Run Full Pipeline Simulation
```bash
cd /root/.hermes/trading
python3 /root/.hermes/scripts/hermes_pipeline_master.py --mode simulate
```

### 2. Run with Live Data
```bash
python3 /root/.hermes/scripts/hermes_pipeline_master.py --mode live
```

### 3. Diagnose and Fix Issues
```bash
python3 /root/.hermes/scripts/hermes_pipeline_master.py --mode diagnose
```

### 4. Check Research Context
```bash
python3 /root/.hermes/scripts/hermes_research_aggregator.py --check-stale
```

### 5. View Pipeline Status
```bash
cat /root/.hermes/trading/.pipeline/state/pipeline_master_state.json
```

## Architecture Summary

### Three Options Working Together

| Option | Purpose | File |
|--------|---------|------|
| **A — Master Script** | Core pipeline coordination | `hermes_pipeline_master.py` |
| **B — Kanban** | Independent research agents | `hermes_pipeline_kanban.py` |
| **C — Cron Jobs** | Fallback health monitoring | 10 cron jobs |

### Pipeline Stages (8)

1. **Data Collection** — Fetch prices, candles, market context
2. **Chart Analysis** — SMC, multi-timeframe, swing structure
3. **Market Analysis** — Divergence, macro, sentiment + RESEARCH BOOSTS
4. **Opportunity Screener** — Filter by score, build watchlist
5. **Entry Watch** — Monitor for entry triggers
6. **Execution** — Paper trade execution
7. **Position Management** — Stops, targets, P&L tracking
8. **Closeout & Review** — Trade reviews, learning capture

### Research Integration

Research from Kanban tasks feeds into Stage 3 (Market Analysis):
- **Catalyst alignment** → +10 score boost
- **Pattern match (70%+ win rate)** → +8 score boost
- **TradingView confluence** → +5 score boost
- **Poor past performance** → -10 score penalty

### Research Agents (Kanban)

| Agent | Schedule | Output |
|-------|----------|--------|
| YouTube Analyzer | Every 6h | `research/youtube/` |
| TradingView Ideas | Every 6h | `research/tradingview/` |
| Catalyst Research | Every 4h | `research/catalysts/` |
| Pattern Librarian | Every 8h | `research/patterns/` |
| Past Playbook Review | Every 12h | `research/past_playbooks/` |

## Files

| File | Purpose |
|------|---------|
| `/root/.hermes/scripts/hermes_pipeline_master.py` | Master orchestrator |
| `/root/.hermes/scripts/hermes_research_aggregator.py` | Research combiner |
| `/root/.hermes/scripts/hermes_pipeline_kanban.py` | Kanban dispatcher |
| `/root/.hermes/trading/ARCHITECTURE.md` | Full architecture doc |
| `/root/.hermes/trading/AGENTS.md` | Agent profiles |
| `/root/.hermes/trading/PIPELINE_ORCHESTRATION.md` | Orchestration details |
| `/root/.hermes/trading/docs/MASTER_RUNBOOK.md` | This file |

## Simulation Results

Tested 2026-05-19:
- All 8 stages passed
- Research boosts applied: BTCUSDT 82→90, ETHUSDT 71→79
- Simulated trade: BTCUSDT short @ 77550, R:R 2.68
- Pipeline state saved to `pipeline_master_state.json`

## Cron Jobs Active

39 total cron jobs including:
- 1 master pipeline coordinator
- 10 trading pipeline stages
- 4 research agents
- 9 learning/continuity jobs
- 15 other existing jobs
