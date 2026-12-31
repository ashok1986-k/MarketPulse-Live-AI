import React,{useEffect,useState} from 'react';
import {SafeAreaView,Text,View,Button,StyleSheet,ActivityIndicator} from 'react-native';
import {StatusBar} from 'expo-status-bar';
// Replace with your Windows PC's LAN IPv4 address for phone testing.
// Keep the API key on the backend; never put it in this app.
const API='http://192.168.1.10:8000';
export default function App(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 async function load(){setBusy(true);setError('');try{const r=await fetch(`${API}/signal?symbol=EUR/USD&interval=5min`);const j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');setData(j)}catch(e){setError(e.message)}finally{setBusy(false)}}
 useEffect(()=>{load()},[]);
 return <SafeAreaView style={s.page}><StatusBar style="light"/><Text style={s.brand}>MARKETPULSE LIVE</Text><Text style={s.sub}>AI-assisted Forex monitor</Text><View style={s.card}><Text style={s.label}>EUR/USD · 5 MINUTES</Text>{busy?<ActivityIndicator color="#36dc9b"/>:<Text style={[s.signal,{color:data?.signal==='BUY'?'#36dc9b':data?.signal==='SELL'?'#ff737d':'#fff'}]}>{data?.signal||'NO SIGNAL'}</Text>}<Text style={s.text}>RSI: {data?.indicators?.rsi14??'—'}</Text><Text style={s.text}>EMA 9: {data?.indicators?.ema9??'—'}</Text><Text style={s.text}>EMA 21: {data?.indicators?.ema21??'—'}</Text>{error?<Text style={s.error}>{error}</Text>:null}<Button title="Refresh signal" onPress={load}/></View><Text style={s.note}>Educational indicator only. Not a prediction or guarantee. Paper trade first. No Quotex order execution.</Text></SafeAreaView>
}
const s=StyleSheet.create({page:{flex:1,backgroundColor:'#080d18',padding:24,paddingTop:60},brand:{color:'#36dc9b',fontSize:24,fontWeight:'bold'},sub:{color:'#9aabc1',marginTop:6},card:{backgroundColor:'#111b2a',borderRadius:16,padding:22,marginTop:32,gap:14},label:{color:'#9aabc1'},signal:{fontSize:38,fontWeight:'bold'},text:{color:'#e8eef8',fontSize:16},error:{color:'#ff737d'},note:{color:'#9aabc1',lineHeight:22,marginTop:24}});
