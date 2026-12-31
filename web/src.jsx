import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
const API = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000';
function App(){
 const [symbol,setSymbol]=useState('EUR/USD'), [interval,setInterval]=useState('5min');
 const [quote,setQuote]=useState(null), [signal,setSignal]=useState(null), [error,setError]=useState('');
 async function refresh(){
  setError('');
  try{
   const [q,s]=await Promise.all([
    fetch(`${API}/quote?symbol=${encodeURIComponent(symbol)}`).then(r=>r.json()),
    fetch(`${API}/signal?symbol=${encodeURIComponent(symbol)}&interval=${interval}`).then(r=>r.json())
   ]);
   if(q.detail) throw Error(q.detail); if(s.detail) throw Error(s.detail);
   setQuote(q.data); setSignal(s);
  }catch(e){setError(e.message)}
 }
 useEffect(()=>{refresh()},[symbol,interval]);
 return <main><header><div><small>MARKETPULSE</small><h1>Live AI Trading Desk</h1><p>Forex monitoring · Paper-trading first</p></div><span className="pill">DATA: TWELVE DATA</span></header>
 <section className="controls"><select value={symbol} onChange={e=>setSymbol(e.target.value)}><option>EUR/USD</option><option>GBP/USD</option><option>USD/JPY</option><option>AUD/USD</option><option>USD/CAD</option></select><select value={interval} onChange={e=>setInterval(e.target.value)}><option value="1min">1 minute</option><option value="5min">5 minutes</option></select><button onClick={refresh}>Refresh</button></section>
 {error&&<p className="error">{error}</p>}
 <section className="grid"><article><h2>Market quote</h2><p className="big">{quote?.close || '—'}</p><p>{quote?.datetime || 'Waiting for data'}</p><small>Provider: Twelve Data</small></article>
 <article><h2>Rule-based signal</h2><p className={`big ${signal?.signal==='BUY'?'green':signal?.signal==='SELL'?'red':''}`}>{signal?.signal || '—'}</p><p>RSI: {signal?.indicators?.rsi14 ?? '—'}</p><p>EMA 9: {signal?.indicators?.ema9 ?? '—'} · EMA 21: {signal?.indicators?.ema21 ?? '—'}</p>{signal?.reasons?.map(x=><small key={x}>{x}<br/></small>)}</article></section>
 <footer>Signals are educational indicators, not financial advice. No Quotex execution is included. Verify data freshness and use paper trading only.</footer></main>
}
createRoot(document.getElementById('root')).render(<App/>);
