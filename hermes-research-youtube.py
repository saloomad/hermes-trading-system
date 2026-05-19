#!/usr/bin/env python3
"""
YouTube Channel Video Analyzer
==============================
Scrapes recent videos from specified crypto YouTube channels,
extracts titles and metadata, and saves structured analysis.

Channels analyzed:
- CryptoCred: https://www.youtube.com/@CryptoCred
- Benjamin Cowen: https://www.youtube.com/@BenjaminCowen  
- DataDash: https://www.youtube.com/@DataDash
- Coin Bureau: https://www.youtube.com/@CoinBureau

Output: /root/.hermes/trading/research/youtube/report.json
"""

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

OUTPUT_FILE = Path("/root/.hermes/trading/research/youtube/report.json")
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

CHANNELS = [
    {"name": "CryptoCred", "url": "UCaJR8RuEJIcIH8D9plHU9XA", "handle": "@CryptoCred", "focus": "Bitcoin DCA, HODL, fundamentals"},
    {"name": "Benjamin Cowen", "url": "UCJ5u5uOyN_5MmTMy1ZLTfOA", "handle": "@BenjaminCowen", "focus": "On-chain, macro, cycles"},
    {"name": "DataDash", "url": "UCG4Ow7R92Iaz9c7UR8C_3cA", "handle": "@DataDash", "focus": "Altcoins, DeFi, technicals"},
    {"name": "Coin Bureau", "url": "UCqK_GSMx-2xXN6oEuXmB5LA", "handle": "@CoinBureau", "focus": "Project analysis, regulation"},
]


def get_channel_videos(handle, max_results=5):
    """Get recent video metadata from a YouTube channel using yt-dlp."""
    try:
        result = subprocess.run([
            "yt-dlp", "--flat-playlist", "--print", "%(title)s|%(upload_date)s|%(view_count)s|%(id)s",
            f"https://www.youtube.com/{handle}",
            "--playlist-end", str(max_results),
            "--no-download",
        ], capture_output=True, text=True, timeout=30)
        
        videos = []
        if result.returncode == 0 and result.stdout.strip():
            for line in result.stdout.strip().split("\n"):
                if "|" in line:
                    parts = line.split("|")
                    if len(parts) >= 4:
                        title, upload_date, view_count, video_id = parts[0], parts[1], parts[2], parts[3]
                        try:
                            views = int(view_count) if view_count.isdigit() else 0
                        except:
                            views = 0
                        videos.append({
                            "title": title.strip(),
                            "upload_date": upload_date,
                            "views": views,
                            "video_id": video_id,
                            "url": f"https://youtube.com/watch?v={video_id}"
                        })
        return videos
    except Exception as e:
        return []


def search_for_transcript_title(title):
    """Search web for transcript/summary of a video by title."""
    try:
        query = f"{title} crypto analysis transcript"
        result = subprocess.run([
            "curl", "-s", 
            f"https://api.duckduckgo.com/?q={query}&format=json&no_redirect=1&t=hermes"
        ], capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            data = json.loads(result.stdout)
            abstract = data.get("AbstractText", "")
            if abstract and len(abstract) > 50:
                return abstract[:500]
    except:
        pass
    return None


def analyze_title_for_bias(title):
    """Simple keyword analysis on video title."""
    title_lower = title.lower()
    
    bullish_keywords = ["bull", "long", "buy", "up", "high", "moon", "pump", "breakout", "soar", "rally", "surge"]
    bearish_keywords = ["bear", "short", "sell", "down", "low", "dump", "breakdown", "crash", "plunge", "collapse"]
    neutral_keywords = ["analysis", "update", "review", "overview", "watch", "explained"]
    
    bullish_count = sum(1 for k in bullish_keywords if k in title_lower)
    bearish_count = sum(1 for k in bearish_keywords if k in title_lower)
    neutral_count = sum(1 for k in neutral_keywords if k in title_lower)
    
    if bullish_count > bearish_count and bullish_count > neutral_count:
        return "bullish"
    elif bearish_count > bullish_count and bearish_count > neutral_count:
        return "bearish"
    else:
        return "neutral"


def run():
    """Main execution."""
    timestamp = datetime.now().isoformat()
    
    output = {
        "timestamp": timestamp,
        "channels": [],
        "trading_signals": {"bullish": 0, "bearish": 0, "neutral": 0},
        "overall_sentiment": "neutral",
        "videos_analyzed": 0
    }
    
    print("[YouTube Analyzer] Starting channel analysis...")
    
    for channel in CHANNELS:
        print(f"[YouTube Analyzer] Fetching {channel['name']}...")
        
        videos = get_channel_videos(channel["handle"], max_results=5)
        
        channel_data = {
            "name": channel["name"],
            "focus": channel["focus"],
            "videos": []
        }
        
        for video in videos:
            # Analyze title for bias
            bias = analyze_title_for_bias(video["title"])
            
            video_data = {
                "title": video["title"],
                "upload_date": video.get("upload_date", ""),
                "views": video.get("views", 0),
                "url": video["url"],
                "bias": bias,
                "search_summary": None
            }
            
            # Try to get transcript/summary for high-view videos
            if video.get("views", 0) > 50000:
                summary = search_for_transcript_title(video["title"])
                if summary:
                    video_data["search_summary"] = summary
            
            channel_data["videos"].append(video_data)
            output["videos_analyzed"] += 1
            output["trading_signals"][bias] += 1
            
            print(f"  [{bias.upper():8}] {video['title'][:60]}")
        
        output["channels"].append(channel_data)
    
    # Calculate overall sentiment
    signals = output["trading_signals"]
    total = signals["bullish"] + signals["bearish"] + signals["neutral"]
    if total > 0:
        if signals["bullish"] > signals["bearish"] * 1.5:
            output["overall_sentiment"] = "bullish"
        elif signals["bearish"] > signals["bullish"] * 1.5:
            output["overall_sentiment"] = "bearish"
        else:
            output["overall_sentiment"] = "neutral"
    
    # Save output
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\n[YouTube Analyzer] Done!")
    print(f"  Videos: {output['videos_analyzed']}")
    print(f"  Signals: {signals['bullish']} bullish, {signals['bearish']} bearish, {signals['neutral']} neutral")
    print(f"  Overall: {output['overall_sentiment']}")
    print(f"  Saved: {OUTPUT_FILE}")
    
    return output


if __name__ == "__main__":
    run()
