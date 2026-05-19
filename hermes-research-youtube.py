#!/usr/bin/env python3
"""
YouTube Crypto Channel Analyzer
===============================
Analyzes YouTube videos from crypto channels for trading strategies and setups.

Uses youtube-transcript-api when available, falls back to web search for
transcript summaries when IP is blocked.

Output: /root/.hermes/trading/research/youtube/analysis.json
"""

import json
import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path("/root/.hermes/trading/research/youtube")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# YouTube channels to analyze
CHANNELS = [
    {"name": "CryptoCred", "handle": "@CryptoCred", "focus": "Bitcoin fundamentals, DCA, HODL"},
    {"name": "Benjamin Cowen", "handle": "@BenjaminCowen", "focus": "On-chain, macro, cycles"},
    {"name": "DataDash", "handle": "@DataDash", "focus": "Altcoins, DeFi, technicals"},
    {"name": "Coin Bureau", "handle": "@CoinBureau", "focus": "Project analysis, DeFi"},
]


def fetch_transcript(video_url):
    """Try to fetch transcript using youtube-transcript-api."""
    try:
        result = subprocess.run([
            "python3", "-m", "youtube_transcript_api",
            video_url
        ], capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0 and result.stdout.strip():
            return {"success": True, "transcript": result.stdout, "method": "transcript_api"}
    except Exception as e:
        pass
    
    return {"success": False, "error": str(e), "method": "transcript_api"}


def search_youtube(query):
    """Search YouTube for videos using curl."""
    import urllib.parse
    
    search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
    
    try:
        result = subprocess.run([
            "curl", "-s", search_url,
            "-H", "User-Agent: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        ], capture_output=True, text=True, timeout=15)
        
        if result.returncode == 0:
            # Extract video IDs
            import re
            video_ids = re.findall(r'"/watch\?v=([^"]{11})"', result.stdout)
            return list(set(video_ids))[:5]
    except:
        pass
    
    return []


def web_search_for_transcript(video_title, query):
    """Fallback: search the web for transcript or summary."""
    import subprocess
    
    # Search for the video title + "transcript" or "summary"
    search_queries = [
        f"{video_title} trading strategy summary",
        f"{video_title} crypto analysis",
        f"{query} site:reddit.com OR site:twitter.com OR site:x.com"
    ]
    
    results = []
    for q in search_queries[:2]:
        try:
            r = subprocess.run([
                "curl", "-s", 
                f"https://api.duckduckgo.com/?q={q}&format=json&no_redirect=1"
            ], capture_output=True, text=True, timeout=10)
            
            if r.returncode == 0 and r.stdout.strip():
                try:
                    data = json.loads(r.stdout)
                    if data.get("AbstractText"):
                        results.append({
                            "query": q,
                            "summary": data["AbstractText"][:500],
                            "source": data.get("Heading", "unknown")
                        })
                except:
                    pass
        except:
            pass
    
    return results


def get_channel_videos(channel_handle):
    """Get recent videos from a channel."""
    import re
    
    url = f"https://www.youtube.com/{channel_handle}/videos"
    
    try:
        result = subprocess.run([
            "curl", "-s", url,
            "-H", "User-Agent: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        ], capture_output=True, text=True, timeout=15)
        
        if result.returncode == 0:
            # Try to extract video titles and IDs
            content = result.stdout
            
            # Look for video metadata patterns
            videos = []
            
            # Simple pattern matching for video data
            video_ids = re.findall(r'"videoId":"([^"]{11})"', content)
            titles = re.findall(r'"title":"([^"]{5,100})"', content)
            
            for i, vid in enumerate(video_ids[:5]):
                title = titles[i] if i < len(titles) else f"Video {vid}"
                # Clean title
                title = title.replace("\\n", " ").replace("\\", "")
                videos.append({
                    "id": vid,
                    "title": title,
                    "url": f"https://youtube.com/watch?v={vid}"
                })
            
            return videos
    except Exception as e:
        pass
    
    return []


def analyze_video_for_trading_content(video_url, video_title):
    """Analyze a single video for trading content."""
    # Try transcript first
    transcript_result = fetch_transcript(video_url)
    
    analysis = {
        "url": video_url,
        "title": video_title,
        "transcript_available": transcript_result["success"],
        "analysis": {}
    }
    
    if transcript_result["success"]:
        transcript = transcript_result["transcript"]
        
        # Simple keyword analysis for trading signals
        keywords = {
            "bullish": ["bull", "long", "buy", "up", "high", "moon", "pump", "breakout"],
            "bearish": ["bear", "short", "sell", "down", "low", "dump", "breakdown"],
            "technical": ["resistance", "support", "rsi", "macd", "ema", "sma", "bollinger"],
            "onchain": ["exchange", "wallet", " inflow", "outflow", "whale", " accumulation"],
            "fundamental": ["adoption", "regulation", "institution", "etf", "halving", "supply"]
        }
        
        transcript_lower = transcript.lower()
        
        for category, words in keywords.items():
            count = sum(1 for w in words if w in transcript_lower)
            if count > 0:
                analysis["analysis"][category] = {
                    "keyword_count": count,
                    "signals": [w for w in words if w in transcript_lower]
                }
        
        analysis["transcript_length"] = len(transcript)
        analysis["method"] = "transcript_api"
    
    else:
        # Fall back to web search for summary
        search_results = web_search_for_transcript(video_title, video_title.split()[0])
        if search_results:
            analysis["web_search_results"] = search_results
            analysis["method"] = "web_search"
        else:
            analysis["method"] = "no_data"
    
    return analysis


def run():
    """Main execution."""
    timestamp = datetime.now().isoformat()
    
    output = {
        "timestamp": timestamp,
        "channels": [],
        "videos_analyzed": 0,
        "trading_signals": {"bullish": 0, "bearish": 0, "neutral": 0}
    }
    
    print("[YouTube Analyzer] Starting channel analysis...")
    
    for channel in CHANNELS:
        print(f"[YouTube Analyzer] Analyzing {channel['name']}...")
        
        channel_data = {
            "name": channel["name"],
            "handle": channel["handle"],
            "focus": channel["focus"],
            "videos": []
        }
        
        # Get recent videos
        videos = get_channel_videos(channel["handle"])
        
        for video in videos[:3]:  # Analyze top 3 videos per channel
            print(f"  Analyzing: {video['title'][:50]}...")
            
            analysis = analyze_video_for_trading_content(
                video["url"],
                video["title"]
            )
            
            channel_data["videos"].append(analysis)
            output["videos_analyzed"] += 1
            
            # Tally signals
            if analysis["analysis"]:
                cat = analysis["analysis"]
                if cat.get("bullish", {}).get("keyword_count", 0) > cat.get("bearish", {}).get("keyword_count", 0):
                    output["trading_signals"]["bullish"] += 1
                elif cat.get("bearish", {}).get("keyword_count", 0) > cat.get("bullish", {}).get("keyword_count", 0):
                    output["trading_signals"]["bearish"] += 1
                else:
                    output["trading_signals"]["neutral"] += 1
        
        output["channels"].append(channel_data)
    
    # Determine overall sentiment
    signals = output["trading_signals"]
    total = signals["bullish"] + signals["bearish"] + signals["neutral"]
    if total > 0:
        if signals["bullish"] > signals["bearish"] * 1.5:
            output["overall_sentiment"] = "bullish"
        elif signals["bearish"] > signals["bullish"] * 1.5:
            output["overall_sentiment"] = "bearish"
        else:
            output["overall_sentiment"] = "neutral"
    else:
        output["overall_sentiment"] = "unknown"
    
    # Save output
    output_file = OUTPUT_DIR / "analysis.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"[YouTube Analyzer] Analyzed {output['videos_analyzed']} videos")
    print(f"[YouTube Analyzer] Overall sentiment: {output['overall_sentiment']}")
    print(f"[YouTube Analyzer] Saved to {output_file}")
    
    return output


if __name__ == "__main__":
    run()
