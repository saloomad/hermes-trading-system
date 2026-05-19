# Hermes Trading System — Agent Architecture

## Research Agents (Persistent Profiles)

| Agent | Profile | Model | Schedule | Purpose |
|-------|---------|-------|----------|---------|
| **strategy-researcher** | strategy-researcher | MiniMax M2.7 | Every 6h | Find backtested strategies |
| **catalyst-researcher** | catalyst-researcher | MiniMax M2.7 | Every 4h | Macro events, news, catalysts |
| **pattern-librarian** | pattern-librarian | MiniMax M2.7 | Every 8h | Pattern playbooks from YouTube/forums |
| **chart-analyzer** | chart-analyzer | Kimi k2.6 | Every 6h | TradingView ideas, SMC analysis |

## Trading Pipeline Agents (Cron Jobs with Skills)

| Stage | Cron | Skills Used | Purpose |
|-------|------|-------------|---------|
| **Data Collection** | */5 * * * * | market-analysis-collection, technical-analysis | Fetch prices, candles |
| **Chart Analysis** | */15 * * * * | tradingview-mcp, technical-analysis | SMC, multi-TF, swing |
| **Market Analysis** | */15 * * * * | divergence-scanner, macro-analyst, sentiment-analyst | Divergences, macro, funding |
| **Opportunity Screener** | */15 * * * * | model-routing | Filter by score |
| **Entry Watch** | */5 * * * * | entry-watch | Monitor triggers |
| **Execution** | * * * * * | go-trader, chimera-trade-lifecycle-operator | Paper trade execution |
| **Position Management** | */5 * * * * | chimera-paper-watch, risk-engine | Stops, targets, P&L |
| **Closeout & Review** | */30 * * * * | chimera-learning-system, trade-judge | Reviews, learnings |
| **Health Monitor** | */10 * * * * | chimera-pipeline-observability-operator | Check all stages |
| **Learning & Optimization** | 0 * * * * | chimera-learning-system | Apply improvements |

## Key Differences from OpenClaw

| OpenClaw | Hermes Equivalent |
|----------|-------------------|
| SOUL.md | AGENTS.md + Skills |
| Lobster | Scripts + JSON state files |
| Task Flow | Cron jobs + State files |
| Hooks | Shell hooks + Webhooks |
| `/goal` | `prompt` in cron job |
| Agent spawning | `delegate_task` or `hermes chat -q` |

## How Goals Work

Each cron job has its own **isolated goal** via the `prompt` parameter. They chain via JSON state files on disk — not via parent/child goal hierarchy.

Research agents use **profiles** with isolated configs, memory, and skills. Each profile has its own AGENTS.md (like SOUL.md) defining identity, objective, rules, and progress tracking.
