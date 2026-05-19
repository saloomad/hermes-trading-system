# Pipeline Orchestration Options

## Current Problem: Passive Pipeline

The existing pipeline uses **separate cron jobs** with JSON state files. Each job checks if the previous stage completed, then runs. This is:
- **Passive** — no active coordinator
- **Dumb** — can't adapt to failures
- **No heartbeat** — stages don't know if others are alive
- **No auto-fix** — if a stage fails, it just skips

## Solution: Active Orchestration

### OPTION A: Master Script (hermes_pipeline_master.py) — RECOMMENDED

**How it works:**
```
Master script runs (cron every 5 min)
    ↓
For each stage in sequence:
    1. Check if previous stage succeeded
    2. Run stage script OR spawn Hermes agent
    3. Check outputs exist and are fresh
    4. If issues → diagnose and fix (re-run or spawn fix agent)
    5. If success → advance to next stage
    6. Save pipeline state
```

**Features:**
- Active coordination — master decides when to advance
- Auto-fix — detects missing/stale outputs, re-runs or spawns fix agents
- Simulation mode — generates test data, runs full pipeline, finds issues
- Agent spawning — can spawn Hermes instances for complex stages
- State tracking — saves full pipeline state to JSON

**Usage:**
```bash
# Simulate with test data (finds issues)
python3 hermes_pipeline_master.py --mode simulate

# Live run with real data
python3 hermes_pipeline_master.py --mode live

# Diagnose and auto-fix
python3 hermes_pipeline_master.py --mode diagnose

# Spawn agents for each stage (uses more quota)
python3 hermes_pipeline_master.py --mode live --spawn-agents
```

**Simulated Trade Generated:**
```
BTCUSDT short @ 77550
Stop: 78500 | Target: 75000
R:R: 2.68 | Score: 82
Status: open
```

**Pros:** Simple, reliable, full control
**Cons:** Master script is single point of failure

---

### OPTION B: Kanban Dispatcher (hermes_pipeline_kanban.py)

**How it works:**
```
Create tasks on kanban board with parent-child links
    ↓
Hermes dispatcher (runs in gateway) reclaims stale, promotes ready, spawns workers
    ↓
Worker claims task → runs in isolated workspace → reports complete
    ↓
Child task becomes ready when parent completes
```

**Features:**
- Durable SQLite-backed task board
- Atomic task claiming (no double execution)
- Parent-child dependencies (stage ordering)
- Worker profiles (different agents per stage)
- Auto-retry on failure (configurable)
- Timeout handling (SIGTERM then SIGKILL)

**Task States:**
- `triage` → `todo` → `ready` → `running` → `complete` / `blocked`

**Usage:**
```bash
# Create pipeline tasks
python3 hermes_pipeline_kanban.py --create

# Run dispatcher (one pass)
python3 hermes_pipeline_kanban.py --dispatch

# Check status
python3 hermes_pipeline_kanban.py --status
```

**Pros:** Durable, handles restarts, built-in retry
**Cons:** More complex, dispatcher runs in gateway (must be running)

---

### OPTION C: Cron Jobs with Master Check (Current)

**How it works:**
```
9 separate cron jobs, each with own schedule
    ↓
Each job checks previous stage state file
    ↓
If ready → run → write state file
    ↓
Next job picks it up on its next tick
```

**Pros:** Simple, no single point of failure, each stage independent
**Cons:** Passive, no coordination, no auto-fix, delays between stages

---

## Recommendation

**Use OPTION A (Master Script) as primary** — it gives you:
1. Active coordination
2. Auto-fix on failures
3. Simulation mode for testing
4. Agent spawning for complex stages
5. Full visibility into pipeline state

**Use OPTION B (Kanban) for complex multi-day projects** — when you need:
1. Durable state across restarts
2. Multiple workers in parallel
3. Task dependencies beyond linear pipeline

**Keep OPTION C (Cron Jobs) as fallback** — for basic monitoring when master is down.

## How `/goal` Fits

`/goal` is an **in-session slash command**, not for cron jobs. In the master script architecture:

- The **master script's prompt IS the goal** — "Run trading pipeline, check all stages, fix issues, generate signals"
- Each **spawned agent gets its own goal** via the prompt parameter
- The **system prompt** can include a standing goal that persists across turns

To set a standing goal in an interactive session:
```
/goal Run the trading pipeline continuously: collect data, analyze charts, find opportunities, execute trades, manage positions, review performance. Fix any issues automatically.
```

This goal persists across turns until you `/goal clear`.

## Files

| File | Purpose |
|------|---------|
| `/root/.hermes/scripts/hermes_pipeline_master.py` | Master orchestrator (Option A) |
| `/root/.hermes/scripts/hermes_pipeline_kanban.py` | Kanban dispatcher (Option B) |
| `/root/.hermes/trading/.pipeline/state/pipeline_master_state.json` | Pipeline state |
| `/root/.hermes/trading/reports/auto/*.json` | Stage outputs |
