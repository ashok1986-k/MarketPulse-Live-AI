# MarketPulse Live AI — free-first starter

This is a starter project, not a finished or profitable trading system. It includes:
- FastAPI backend with Twelve Data quote and candle endpoints
- Basic transparent RSI/EMA signal calculation (educational heuristic, not a prediction)
- React web dashboard
- Expo React Native Android starter
- Paper-trade placeholder and API-key handling through backend environment variables

## Requirements
- Windows 10/11
- Python 3.11+ (use a supported stable Python; Python 3.15 may not yet be supported by every dependency)
- Node.js LTS and npm
- Expo Go on Android for preview (APK build is a separate step)

## 1. Backend
Open PowerShell in `backend`:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and add your Twelve Data key locally. Never commit .env.
uvicorn app:app --reload
```
Backend: http://127.0.0.1:8000
Health: http://127.0.0.1:8000/health

## 2. Web dashboard
Open a second PowerShell in `web`:
```powershell
npm install
Copy-Item .env.example .env
npm run dev
```
Open the URL printed by Vite (usually http://localhost:5173).

## 3. Android preview
Open a third PowerShell in `mobile`:
```powershell
npm install
npx expo start
```
Install Expo Go on Android and scan the QR code. For a phone to reach the PC backend, edit `mobile/App.js` and replace `http://192.168.1.10:8000` with your PC's LAN IPv4 address. Both devices must be on the same Wi-Fi. Also allow Python through Windows Firewall for private networks.

## API key safety
Put the Twelve Data key only in `backend/.env` as `TWELVE_DATA_API_KEY=...`.
Do not paste it into chat, React, Expo, GitHub, or a screenshot.
Do not commit `.env`.

## Important limitations
- Twelve Data quotas, symbols, intervals and streaming availability depend on your subscription.
- This starter uses REST polling; it is not a tick-by-tick streaming engine.
- OTC prices are not assumed to be available from Twelve Data. OTC instruments remain unsupported unless you have a legitimate data source.
- There is no Quotex order execution. Do not automate Quotex through unofficial APIs or browser workarounds.
- Signals are educational heuristics, not financial advice or guarantees. Test with paper trading only.
- Free hosting/build services have limits. A local web dashboard and Expo Go preview can be started without buying Emergent credits.
