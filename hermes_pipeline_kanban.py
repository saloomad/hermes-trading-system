#!/usr/bin/env python3
"""
Hermes Pipeline Kanban Dispatcher
=================================
OPTION B: Kanban board management for pipeline coordination.

This script creates and manages Kanban tasks for:
1. Independent research tasks (YouTube, TradingView, catalysts, patterns)
2. Pipeline stage tasks (data collection, chart analysis, etc.)

Usage:
    python3 hermes_pipeline_kanban.py create-research-tasks
    python3 hermes_pipeline_kanban.py create-pipeline-tasks
    python3 hermes_pipeline_kanban.py dispatch-all
    python3 hermes_pipeline_kanban.py status
"""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RESEARCH_DIR = Path("/root/.hermes/trading/research")
OUTPUT_DIR = Path("/root/.hermes/trading/reports/auto")


def run_hermes(args, timeout=30):
    """Run hermes CLI command and return output."""
    try:
        result = subprocess.run(
            ["hermes"] + args,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "Timeout", -1


def create_research_tasks():
    """Create independent research Kanban tasks."""
    tasks = [
        {
            "title": "Research: YouTube Channel Analysis",
            "body": "Scrape recent videos from CryptoCred, Benjamin Cowen, DataDash, Coin Bureau. Analyze titles for bias, extract trading signals. Save to /root/.hermes/trading/research/youtube/report.json",
            "assignee": "default",
            "skills": ["youtube-content"],
            "max_runtime": 180,
        },
        {
            "title": "Research: TradingView Ideas",
            "body": "Scrape top TradingView ideas for BTCUSDT, ETHUSDT using tvremix. Analyze sentiment, extract setups. Save to /root/.hermes/trading/research/tradingview/report.json",
            "assignee": "chart-analyzer",
            "skills": ["tradingview-mcp"],
            "max_runtime": 120,
        },
        {
            "title": "Research: Macro Catalysts",
            "body": "Identify upcoming macro events, news catalysts, funding rate shifts. Check economic calendar. Save to /root/.hermes/trading/research/catalysts/report.json",
            "assignee": "default",
            "skills": ["macro-analyst", "news-briefing"],
            "max_runtime": 180,
        },
        {
            "title": "Research: Pattern Playbooks",
            "body": "Review recent price action for pattern setups (double top, H&S, FVG, CHoCH). Match against historical playbooks. Save to /root/.hermes/trading/research/patterns/report.json",
            "assignee": "default",
            "skills": ["technical-analysis"],
            "max_runtime": 120,
        },
        {
            "title": "Research: Past Playbook Review",
            "body": "Review closed trades, analyze win/loss patterns, extract lessons. Save performance data to /root/.hermes/trading/research/past_playbooks/report.json",
            "assignee": "default",
            "skills": ["chimera-learning-system"],
            "max_runtime": 120,
        },
    ]
    
    created = []
    for task in tasks:
        print(f"Creating task: {task['title']}...")
        stdout, stderr, code = run_hermes([
            "kanban", "add",
            "--title", task["title"],
            "--body", task["body"],
            "--assignee", task["assignee"],
            "--skills", ",".join(task["skills"]),
        ])
        
        if code == 0:
            print(f"  ✓ Created")
            created.append(task["title"])
        else:
            print(f"  ✗ Failed: {stderr[:100] if stderr else stdout[:100]}")
    
    return created


def create_pipeline_tasks():
    """Create pipeline stage Kanban tasks."""
    # First cancel existing pipeline tasks
    stdout, _, _ = run_hermes(["kanban", "list"])
    
    tasks = [
        {
            "title": "Pipeline: Data Collection",
            "body": "Fetch market data: prices, candles, fear/greed, dominance. Output to reports/auto/MARKET_CONTEXT.json and CANDLES.json",
            "assignee": "default",
            "skills": ["market-analysis-collection"],
            "max_runtime": 120,
        },
        {
            "title": "Pipeline: Chart Analysis",
            "body": "Run SMC analysis on BTC, ETH, SOL charts. Multi-TF analysis. Output to reports/auto/CHART_ANALYSIS.json",
            "assignee": "chart-analyzer",
            "skills": ["tradingview-mcp", "technical-analysis"],
            "max_runtime": 180,
        },
        {
            "title": "Pipeline: Market Analysis",
            "body": "Run divergence scanner, macro analyst, opportunity finder. Apply research boosts. Output to reports/auto/TRADE_FINDER_RESULTS.json",
            "assignee": "default",
            "skills": ["divergence-scanner", "macro-analyst"],
            "max_runtime": 300,
        },
        {
            "title": "Pipeline: Execution",
            "body": "Execute paper trades based on entry signals. Output to reports/auto/PAPER_TRADES.json",
            "assignee": "default",
            "skills": ["go-trader"],
            "max_runtime": 60,
        },
    ]
    
    created = []
    for task in tasks:
        print(f"Creating task: {task['title']}...")
        stdout, stderr, code = run_hermes([
            "kanban", "add",
            "--title", task["title"],
            "--body", task["body"],
            "--assignee", task["assignee"],
            "--skills", ",".join(task["skills"]),
        ])
        
        if code == 0:
            print(f"  ✓ Created")
            created.append(task["title"])
        else:
            print(f"  ✗ Failed: {stderr[:100] if stderr else stdout[:100]}")
    
    return created


def show_status():
    """Show status of all pipeline/research tasks."""
    stdout, _, code = run_hermes(["kanban", "list"])
    
    if code != 0:
        print(f"Error: {stdout}")
        return
    
    print("=== KANBAN STATUS ===")
    print(stdout)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\nCommands:")
        print("  create-research-tasks  - Create independent research tasks")
        print("  create-pipeline-tasks - Create pipeline stage tasks")
        print("  status                - Show task status")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "create-research-tasks":
        created = create_research_tasks()
        print(f"\n✓ Created {len(created)} research tasks")
    elif cmd == "create-pipeline-tasks":
        created = create_pipeline_tasks()
        print(f"\n✓ Created {len(created)} pipeline tasks")
    elif cmd == "status":
        show_status()
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
