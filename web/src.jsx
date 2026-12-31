import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
const API = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000';

function formatIst(epochSeconds) {
 if (!epochSeconds) return 'Time unavailable';
 const date = new Date(Number(epochSeconds) * 1000);
 if (Number.isNaN(date.getTime())) return 'Time unavailable';
 return new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true
 }).format(date) + ' IST';
}

function formatLocalIst(value) {
 if (!value) return 'Time unavailable';
 const date = new Date(value);
 if (Number.isNaN(date.getTime())) return value + ' (provider time)';
 return new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true
 }).format(date) + ' IST';
}

async function getJson(path, label) {
 const response = await fetch(`${API}${path}`);
 let body;
 try { body = await response.json(); }
 catch { throw new Error(`${label}: server returned HTTP ${response.status} with an unreadable response`); }
 if (!response.ok) {
  const detail = typeof body?.detail === 'string' ? body.detail : JSON.stringify(body);
  throw new Error(`${label}: HTTP ${response.status} — ${detail}`);
 }
 if (body?.detail) throw new Error(`${label}: ${body.detail}`);
 return body;
}

function App(){
 const [symbol,setSymbol]=useState('EUR/USD'), [interval,setInterval]=useState('5min');
 const [quote,setQuote]=useState(null), [signal,setSignal]=useState(null), [error,setError]=useState('');
 const [signalGeneratedAt,setSignalGeneratedAt]=useState(null);
 async function refresh(){
  setError('');
  const results = await Promise.allSettled([
   getJson(`/quote?symbol=${encodeURIComponent(symbol)}`, 'Quote request'),
   getJson(`/signal?symbol=${encodeURIComponent(symbol)}&interval=${interval}`, 'Signal request')
  ]);
  const errors = [];
  if (results[0].status === 'fulfilled') setQuote(results[0].value.data);
  else errors.push(results[0].reason?.message || 'Quote request failed');
  if (results[1].status === 'fulfilled') {
   setSignal(results[1].value);
   setSignalGeneratedAt(Date.now());
  } else errors.push(results[1].reason?.message || 'Signal request failed');
  setError(errors.join(' | '));
 }
 useEffect(()=>{refresh()},[symbol,interval]);
 return <main><header><div><small>MARKETPULSE</small><h1>Live AI Trading Desk</h1><p>Forex monitoring · Paper-trading first · All times in IST</p></div><span className="pill">DATA: TWELVE DATA</span></header>
 <section className="controls"><select value={symbol} onChange={e=>setSymbol(e.target.value)}><option>EUR/USD</option><option>GBP/USD</option><option>USD/JPY</option><option>AUD/USD</option><option>USD/CAD</option></select><select value={interval} onChange={e=>setInterval(e.target.value)}><option value="1min">1 minute</option><option value="5min">5 minutes</option></select><button onClick={refresh}>Refresh</button></section>
 {error&&<p className="error">{error}</p>}
 <section className="grid"><article><h2>Market quote</h2><p className="big">{quote?.close || '—'}</p><p>Last quote: {quote?.last_quote_at ? formatIst(quote.last_quote_at) : (quote?.datetime || 'Waiting for data')}</p><small>Provider: Twelve Data</small></article>
 <article><h2>Rule-based signal</h2><p className={`big ${signal?.signal==='BUY'?'green':signal?.signal==='SELL'?'red':''}`}>{signal?.signal || '—'}</p><p>RSI: {signal?.indicators?.rsi14 ?? '—'}</p><p>EMA 9: {signal?.indicators?.ema9 ?? '—'} · EMA 21: {signal?.indicators?.ema21 ?? '—'}</p><p>Candle time: {signal?.candle_time || '—'} (IST)</p><p>Signal checked: {signalGeneratedAt ? formatIst(signalGeneratedAt / 1000) : '—'}</p>{signal?.reasons?.map(x=><small key={x}>{x}<br/></small>)}</article></section>
 <footer>Signals are educational indicators, not a prediction or guarantee. No Quotex execution is included. Verify data freshness and use paper trading only.</footer></main>
}
createRoot(document.getElementById('root')).render(<App/>);
