import os, math
from typing import Optional
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()
API_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
BASE = os.getenv("TWELVE_DATA_BASE_URL", "https://api.twelvedata.com").rstrip("/")
app = FastAPI(title="MarketPulse Live API", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=False, allow_methods=["*"], allow_headers=["*"]
)

async def td_get(path: str, params: dict):
    if not API_KEY or API_KEY == "PASTE_YOUR_KEY_HERE":
        raise HTTPException(503, "Twelve Data key is not configured in backend/.env")
    params = {**params, "apikey": API_KEY}
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(f"{BASE}/{path}", params=params)
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, "Market data provider request failed")
    data = resp.json()
    if isinstance(data, dict) and data.get("status") == "error":
        raise HTTPException(502, data.get("message", "Market data provider error"))
    return data

@app.get("/health")
def health():
    return {"ok": True, "provider_configured": bool(API_KEY and API_KEY != "PASTE_YOUR_KEY_HERE")}

@app.get("/quote")
async def quote(symbol: str = Query("EUR/USD", min_length=3, max_length=20)):
    data = await td_get("quote", {"symbol": symbol})
    return {"source": "Twelve Data", "symbol": symbol, "data": data}

@app.get("/candles")
async def candles(symbol: str = "EUR/USD", interval: str = "5min", outputsize: int = 100):
    if interval not in {"1min", "5min"}:
        raise HTTPException(400, "Only 1min and 5min intervals are enabled in this starter")
    data = await td_get("time_series", {
        "symbol": symbol, "interval": interval,
        "outputsize": max(20, min(outputsize, 500)), "format": "JSON"
    })
    values = data.get("values", [])
    if not values:
        raise HTTPException(502, "No candle data returned")
    return {"source": "Twelve Data", "symbol": symbol, "interval": interval,
            "last_updated": values[0].get("datetime"), "values": values}

def ema(values, period):
    if len(values) < period: return None
    k = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = value * k + result * (1-k)
    return result

def rsi(values, period=14):
    if len(values) <= period: return None
    gains, losses = [], []
    for a, b in zip(values[-period-1:-1], values[-period:]):
        diff = b-a
        gains.append(max(diff, 0)); losses.append(max(-diff, 0))
    avg_gain = sum(gains)/period; avg_loss = sum(losses)/period
    if avg_loss == 0: return 100.0
    return 100 - (100/(1 + avg_gain/avg_loss))

@app.get("/signal")
async def signal(symbol: str = "EUR/USD", interval: str = "5min"):
    payload = await candles(symbol, interval, 100)
    rows = list(reversed(payload["values"]))
    closes = [float(x["close"]) for x in rows]
    fast, slow, momentum = ema(closes, 9), ema(closes, 21), rsi(closes)
    if fast is None or slow is None or momentum is None:
        raise HTTPException(422, "Not enough candle history to calculate indicators")
    # Simple educational rule. Not a validated predictive model.
    direction = "WAIT"
    reasons = []
    if fast > slow and momentum >= 50:
        direction = "BUY"; reasons = ["EMA 9 above EMA 21", "RSI at or above 50"]
    elif fast < slow and momentum <= 50:
        direction = "SELL"; reasons = ["EMA 9 below EMA 21", "RSI at or below 50"]
    return {
        "symbol": symbol, "interval": interval, "signal": direction,
        "indicators": {"ema9": round(fast, 6), "ema21": round(slow, 6), "rsi14": round(momentum, 2)},
        "reasons": reasons, "candle_time": payload["last_updated"],
        "source": payload["source"],
        "warning": "Educational heuristic only; not a prediction or guarantee. Paper trade first."
    }
