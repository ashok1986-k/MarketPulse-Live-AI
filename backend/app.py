import os, math, time, asyncio
from typing import Optional
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

load_dotenv()
API_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
BASE = os.getenv("TWELVE_DATA_BASE_URL", "https://api.twelvedata.com").rstrip("/")
app = FastAPI(title="MarketPulse Live API", version="0.2.0")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
# Runtime toggle controlled through Telegram commands. Defaults ON to preserve the existing alert schedule.
TELEGRAM_ALERTS_ENABLED = os.getenv("TELEGRAM_ALERTS_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
_TELEGRAM_UPDATE_OFFSET = 0

async def telegram_command_listener():
    global TELEGRAM_ALERTS_ENABLED, _TELEGRAM_UPDATE_OFFSET
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
    while True:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(url, params={"offset": _TELEGRAM_UPDATE_OFFSET, "timeout": 20, "allowed_updates": '["message"]'})
            payload = response.json()
            if response.status_code == 200 and payload.get("ok"):
                for update in payload.get("result", []):
                    _TELEGRAM_UPDATE_OFFSET = max(_TELEGRAM_UPDATE_OFFSET, int(update["update_id"]) + 1)
                    message = update.get("message", {})
                    chat_id = str(message.get("chat", {}).get("id", ""))
                    if chat_id != TELEGRAM_CHAT_ID:
                        continue
                    command = (message.get("text") or "").strip().split()[0].split("@")[0].lower() if (message.get("text") or "").strip() else ""
                    if command == "/stop":
                        TELEGRAM_ALERTS_ENABLED = False
                        await send_telegram_message("MarketPulse alerts: OFF. No more automatic signals will be sent.")
                    elif command == "/start":
                        TELEGRAM_ALERTS_ENABLED = True
                        await send_telegram_message("MarketPulse alerts: ON. 5-minute Forex signals are enabled.")
                    elif command == "/status":
                        state = "ON" if TELEGRAM_ALERTS_ENABLED else "OFF"
                        await send_telegram_message(f"MarketPulse alerts are {state}.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
        await asyncio.sleep(2)

@app.on_event("startup")
async def start_telegram_command_listener():
    app.state.telegram_listener = asyncio.create_task(telegram_command_listener())

@app.on_event("shutdown")
async def stop_telegram_command_listener():
    task = getattr(app.state, "telegram_listener", None)
    if task:
        task.cancel()

async def send_telegram_message(message: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        raise HTTPException(503, "Telegram is not configured. Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in Render.")
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message})
        result = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Could not contact Telegram. Check the bot token and try again.")
    if response.status_code != 200 or not result.get("ok"):
        # Do not expose the token or full Telegram request URL in errors/logs.
        description = result.get("description", "Telegram rejected the message")
        raise HTTPException(502, f"Telegram error: {description}")
    return {"sent": True}

@app.get("/telegram/status")
def telegram_status():
    return {"configured": bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID), "alerts_enabled": TELEGRAM_ALERTS_ENABLED}

@app.post("/telegram/test")
async def telegram_test():
    await send_telegram_message("MarketPulse Live AI: Telegram connection test successful. Alerts are not automated yet.")
    return {"ok": True, "message": "Test message sent to Telegram."}


AUTO_JOB_SECRET = os.getenv("AUTO_JOB_SECRET", "").strip()
_LAST_TELEGRAM_ALERT = {}

@app.post("/auto/telegram-check")
async def auto_telegram_check(x_auto_job_secret: str = Header(default="")):
    if not AUTO_JOB_SECRET or x_auto_job_secret != AUTO_JOB_SECRET:
        raise HTTPException(401, "Unauthorized")
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        raise HTTPException(503, "Telegram is not configured")
    if not TELEGRAM_ALERTS_ENABLED:
        return {"ok": True, "sent": False, "reason": "Telegram alerts are OFF. Send /start to the bot to resume."}

    # GitHub Actions is scheduled for minute 3, 8, 13, ... UTC (about 2 minutes before each 5-minute candle).
    # Skip late runs rather than sending after the intended entry minute.
    now = datetime.now(timezone.utc)
    if now.minute % 5 != 3:
        return {"ok": True, "sent": False, "reason": "Outside the two-minute-before alert window"}
    if now.second > 45:
        return {"ok": True, "sent": False, "reason": "Scheduler arrived too late; alert skipped"}

    symbols = ["EUR/USD", "GBP/USD", "USD/JPY"]
    results = []
    for symbol in symbols:
        payload = await candles(symbol, "5min", 100)
        values = payload["values"]
        if len(values) < 23:
            results.append({"symbol": symbol, "sent": False, "reason": "Not enough candle history"})
            continue

        # Twelve Data returns newest first. Exclude the newest potentially-forming candle.
        closed_values = values[1:]
        rows = list(reversed(closed_values))
        closes = [float(item["close"]) for item in rows]
        fast, slow, momentum = ema(closes, 9), ema(closes, 21), rsi(closes)
        if fast is None or slow is None or momentum is None:
            results.append({"symbol": symbol, "sent": False, "reason": "Indicator history unavailable"})
            continue

        direction = "WAIT"
        reasons = []
        if fast > slow and momentum >= 50:
            direction = "BUY"
            reasons = ["EMA 9 above EMA 21", "RSI at or above 50"]
        elif fast < slow and momentum <= 50:
            direction = "SELL"
            reasons = ["EMA 9 below EMA 21", "RSI at or below 50"]

        candle_time = closed_values[0].get("datetime", "unknown")
        alert_key = f"{symbol}|5min|{candle_time}"
        if _LAST_TELEGRAM_ALERT.get(symbol) == alert_key:
            results.append({"symbol": symbol, "sent": False, "reason": "Duplicate candle alert suppressed"})
            continue

        entry_time = (now + timedelta(minutes=2)).astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M")
        message = f"{symbol} - {direction} {entry_time}\\n5 mins signal"
        await send_telegram_message(message)
        _LAST_TELEGRAM_ALERT[symbol] = alert_key
        results.append({"symbol": symbol, "sent": True, "signal": direction, "closed_candle": candle_time})

    return {"ok": True, "results": results}

app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=False, allow_methods=["*"], allow_headers=["*"]
)

# In-memory cache: reduces repeat provider calls per running backend instance.
# Fresh for 60 seconds; stale data may be served for up to 15 minutes during provider throttling.
_PROVIDER_CACHE = {}
CACHE_TTL_SECONDS = 60
STALE_MAX_SECONDS = 900

async def td_get(path: str, params: dict):
    if not API_KEY or API_KEY == "PASTE_YOUR_KEY_HERE":
        raise HTTPException(503, "Twelve Data key is not configured in backend/.env")
    clean_params = dict(params)
    cache_key = (path, tuple(sorted((str(k), str(v)) for k, v in clean_params.items())))
    now = time.time()
    cached = _PROVIDER_CACHE.get(cache_key)
    if cached and now - cached["time"] <= CACHE_TTL_SECONDS:
        return cached["data"]

    request_params = {**clean_params, "apikey": API_KEY}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{BASE}/{path}", params=request_params)
    except httpx.HTTPError:
        if cached and now - cached["time"] <= STALE_MAX_SECONDS:
            return cached["data"]
        raise HTTPException(503, "Twelve Data is temporarily unreachable; no cached data is available")

    if resp.status_code != 200:
        if cached and now - cached["time"] <= STALE_MAX_SECONDS:
            return cached["data"]
        if resp.status_code == 429:
            raise HTTPException(429, "Twelve Data Basic plan rate limit reached. Wait for the provider limit to reset; no recent cached data is available.")
        raise HTTPException(resp.status_code, f"Twelve Data provider returned HTTP {resp.status_code}")

    try:
        data = resp.json()
    except ValueError:
        raise HTTPException(502, "Twelve Data returned an invalid response")
    if isinstance(data, dict) and data.get("status") == "error":
        if cached and now - cached["time"] <= STALE_MAX_SECONDS:
            return cached["data"]
        raise HTTPException(502, data.get("message", "Twelve Data provider error"))
    _PROVIDER_CACHE[cache_key] = {"time": now, "data": data}
    return data

@app.get("/health")
def health():
    return {"ok": True, "provider_configured": bool(API_KEY and API_KEY != "PASTE_YOUR_KEY_HERE"),
            "cache_ttl_seconds": CACHE_TTL_SECONDS, "stale_cache_seconds": STALE_MAX_SECONDS}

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
