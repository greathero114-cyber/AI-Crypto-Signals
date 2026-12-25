const $ = (id) => document.getElementById(id);
if (window.AICryptoModules) window.AICryptoModules.apply(document);
let allSignals = [];
let signalEvents = [];
let currentFilter = "active";
let currentExchangeFilter = "all";
const signalFilters = window.AICryptoSignalFilters;

function fmt(value) {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  return Number.isFinite(n) ? n.toLocaleString(undefined,{maximumFractionDigits:8}) : String(value);
}
function dateFmt(v) {
  if (!v) return "Not available";
  const d = new Date(v);
  return Number.isNaN(d.getTime()) ? "Not available" : d.toLocaleString();
}
function drawChart(signal) {
  // Until real OHLCV chart candles are wired in, show only honest signal levels.
  const canvas = document.createElement("canvas");
  canvas.className = "chart"; canvas.width = 900; canvas.height = 310;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle="#0b1220";ctx.fillRect(0,0,900,310);
  for(let y=35;y<300;y+=52){ctx.strokeStyle="#1d2a40";ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();}
  ctx.fillStyle="#91a0b8";ctx.font="bold 16px sans-serif";
  ctx.fillText("SIGNAL LEVEL MAP · NOT A LIVE CANDLE CHART",20,27);
  const levels=[["ENTRY",signal.entry,"#77a7ff"],["STOP LOSS",signal.stop_loss,"#ff6478"],...(signal.targets||[]).slice(0,4).map((t,i)=>["TP"+(i+1),t.price,"#2bc995"])];
  const shown=levels.filter(x=>x[1]!=null);
  shown.forEach(([label,val,color],i)=>{
    const y=65+i*(210/Math.max(1,shown.length));
    ctx.setLineDash([9,7]);ctx.strokeStyle=color;ctx.lineWidth=2;
    ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(900,y);ctx.stroke();ctx.setLineDash([]);
    ctx.fillStyle=color;ctx.font="bold 20px sans-serif";ctx.fillText(label+"  "+fmt(val),20,y-9);
  });
  return canvas;
}
function card(s){
  const el=document.createElement("article");el.className="signal-card";
  const head=document.createElement("div");head.className="signal-head";
  const left=document.createElement("div");
  const coin=document.createElement("div");coin.className="coin";coin.textContent=s.symbol||"Unknown";
  const meta=document.createElement("div");meta.className="meta";
  meta.textContent=`${s.exchange||"Exchange"} · ${s.timeframe||"—"} · ${dateFmt(s.created_at)}`;
  left.append(coin,meta);
  const side=document.createElement("span");side.className="side "+(s.side==="SHORT"?"short":"");side.textContent=s.side||"SIGNAL";
  head.append(left,side);el.append(head,drawChart(s));
  const levels=document.createElement("div");levels.className="levels";
  const entryHit=!!s.entry_hit;
  levels.append(level("Entry",s.entry,entryHit?"✓ Entry hit":"Waiting",entryHit?"hit":""));
  levels.append(level("Stop Loss",s.stop_loss,s.status==="STOP_LOSS"?"✓ Hit":"Risk level","stop"));
  (s.targets||[]).forEach((t,i)=>levels.append(level("TP"+(i+1),t.price,t.hit?"✓ Target hit":"Waiting",t.hit?"hit":"")));
  el.append(levels);
  const foot=document.createElement("div");foot.className="signal-foot";
  const status=document.createElement("span");status.textContent=String(s.status||"ACTIVE").replaceAll("_"," ");
  const updated=document.createElement("span");updated.textContent=`Updated ${dateFmt(s.updated_at||s.created_at)}`;
  foot.append(status,updated);
  el.append(foot);
  const relatedEvents=signalEvents.filter(event=>event.signal_id===s.id).slice().sort((a,b)=>new Date(b.occurred_at)-new Date(a.occurred_at));
  if(relatedEvents.length){
    const details=document.createElement("details");details.className="event-history";
    const summary=document.createElement("summary");summary.textContent="Signal history · "+relatedEvents.length+" events";
    const list=document.createElement("ol");list.className="event-list";
    relatedEvents.forEach(event=>{
      const item=document.createElement("li");
      const title=document.createElement("strong");title.textContent=String(event.event_type||"UPDATE").replaceAll("_"," ");
      const time=document.createElement("time");time.dateTime=event.occurred_at||"";time.textContent=dateFmt(event.occurred_at);
      item.append(title,time);
      if(event.previous_status||event.new_status){
        const change=document.createElement("span");change.textContent=(event.previous_status||"—")+" → "+(event.new_status||event.status||"—");item.append(change);
      }else if(event.target_index){
        const target=document.createElement("span");target.textContent="Target "+event.target_index+": "+fmt(event.target_price);item.append(target);
      }
      list.append(item);
    });
    details.append(summary,list);el.append(details);
  }
  return el;
}
function level(label,value,status,extra){
  const d=document.createElement("div");d.className="level "+extra;
  const a=document.createElement("span");a.textContent=label;
  const b=document.createElement("strong");b.textContent=fmt(value)+" · "+status;
  d.append(a,b);return d;
}
function render(){
  const root=$("signals");root.innerHTML="";
  let list=signalFilters?signalFilters.filterSignals(allSignals,currentFilter,currentExchangeFilter):allSignals;
  if(!list.length){root.innerHTML='<div class="empty"><h2>No signals to show</h2><p>No verified signals are currently available for this view. We will not invent trades to fill the screen.</p></div>';return;}
  list.slice().sort((a,b)=>new Date(b.updated_at||b.created_at)-new Date(a.updated_at||a.created_at)).forEach(s=>root.append(card(s)));
}
async function load(){
  try{
    const [live,history]=await Promise.all([
      fetch("./data/signals.json",{cache:"no-store"}),
      fetch("./data/history.json",{cache:"no-store"})
    ]);
    if(!live.ok||!history.ok)throw new Error("Signal data unavailable");
    const a=await live.json(),b=await history.json();
    try{
      const eventResponse=await fetch("./data/signal_events.json",{cache:"no-store"});
      if(eventResponse.ok){const eventData=await eventResponse.json();signalEvents=Array.isArray(eventData.events)?eventData.events:[];}
      else signalEvents=[];
    }catch(_){signalEvents=[];}
    const merged=new Map();
    [...(b.signals||[]),...(a.signals||[])].forEach(s=>merged.set(s.id,s));
    allSignals=[...merged.values()];
    const exchangeSelect=$("exchangeFilter");
    if(exchangeSelect){
      const selected=exchangeSelect.value||currentExchangeFilter;
      const exchanges=signalFilters?signalFilters.availableExchanges(allSignals):[...new Set(allSignals.map(s=>s.exchange).filter(Boolean))].sort();
      exchangeSelect.replaceChildren();
      const allOption=document.createElement("option");allOption.value="all";allOption.textContent="All exchanges";exchangeSelect.append(allOption);
      exchanges.forEach(exchange=>{const option=document.createElement("option");option.value=exchange;option.textContent=exchange;exchangeSelect.append(option);});
      exchangeSelect.value=exchanges.includes(selected)?selected:"all";currentExchangeFilter=exchangeSelect.value;
    }
    $("updatedAt").textContent=dateFmt(a.updated_at);
    $("totalSignals").textContent=allSignals.length;
    $("targetsHit").textContent=allSignals.reduce((n,s)=>n+(s.targets||[]).filter(t=>t.hit).length,0);
    $("stoppedOut").textContent=allSignals.filter(s=>s.status==="STOP_LOSS").length;
    $("entriesHit").textContent=allSignals.filter(s=>s.entry_hit).length;
    $("engineStatus").textContent=a.updated_at?"Data feed available":"Waiting for first scan";
    $("engineStatus").style.color=a.updated_at?"#5de3b0":"#f4c96b";
    render();
  }catch(e){
    $("engineStatus").textContent="Data unavailable";
    $("signals").innerHTML='<div class="empty"><h2>Data feed not available</h2><p>The scanner has not published data yet, or the data source is temporarily unavailable. Existing archived data will remain in the repository.</p></div>';
  }
}

let tvChart = null;
let tvCandleSeries = null;
let tvCandles = [];
let tvIndicatorSeries = {};
let tvLastSnapshot = null;
let tvResizeObserver = null;

function tvNumber(value, digits=4) {
  return Number.isFinite(value) ? value.toLocaleString(undefined,{maximumFractionDigits:digits}) : "Not enough data";
}
function tvEma(values, period) {
  const out=[]; const alpha=2/(period+1); let previous;
  values.forEach((value,index)=>{previous=index===0?value:value*alpha+previous*(1-alpha);out.push(previous);});
  return out;
}
function tvSma(values, period) {
  return values.map((_,i)=>i+1<period?null:values.slice(i-period+1,i+1).reduce((a,b)=>a+b,0)/period);
}
function tvIndicators(rows) {
  const close=rows.map(x=>x.close), high=rows.map(x=>x.high), low=rows.map(x=>x.low), volume=rows.map(x=>x.volume);
  const sma=tvSma(close,20), ema=tvEma(close,20);
  const mean=sma, std=close.map((_,i)=>{if(i<19)return null;const v=close.slice(i-19,i+1),m=mean[i];return Math.sqrt(v.reduce((a,x)=>a+(x-m)**2,0)/20);});
  const upper=mean.map((x,i)=>x===null?null:x+2*std[i]), lower=mean.map((x,i)=>x===null?null:x-2*std[i]);
  const changes=close.map((x,i)=>i?x-close[i-1]:0);
  const gains=changes.map(x=>Math.max(0,x)), losses=changes.map(x=>Math.max(0,-x));
  const avgGain=tvEma(gains.map(x=>x/14),14), avgLoss=tvEma(losses.map(x=>x/14),14);
  const rsi=close.map((_,i)=>avgLoss[i]===0?(avgGain[i]===0?50:100):100-100/(1+avgGain[i]/avgLoss[i]));
  const ema12=tvEma(close,12), ema26=tvEma(close,26), macd=close.map((_,i)=>ema12[i]-ema26[i]), macdSignal=tvEma(macd,9);
  const stoch=close.map((x,i)=>{if(i<13)return null;const lo=Math.min(...low.slice(i-13,i+1)),hi=Math.max(...high.slice(i-13,i+1));return hi===lo?50:100*(x-lo)/(hi-lo);});
  const tr=close.map((x,i)=>i===0?high[i]-low[i]:Math.max(high[i]-low[i],Math.abs(high[i]-close[i-1]),Math.abs(low[i]-close[i-1])));
  const atr=tvEma(tr,14);
  const vwap=[];let cumulativePV=0,cumulativeVol=0;
  rows.forEach((r)=>{const typical=(r.high+r.low+r.close)/3;cumulativePV+=typical*r.volume;cumulativeVol+=r.volume;vwap.push(cumulativeVol?cumulativePV/cumulativeVol:null);});
  const obv=[];let running=0;changes.forEach((change,i)=>{if(i&&change>0)running+=volume[i];else if(i&&change<0)running-=volume[i];obv.push(running);});
  const upMove=high.map((x,i)=>i?x-high[i-1]:0), downMove=low.map((x,i)=>i?low[i-1]-x:0);
  const plusDM=upMove.map((x,i)=>x>downMove[i]&&x>0?x:0), minusDM=downMove.map((x,i)=>x>upMove[i]&&x>0?x:0);
  const plusDI=plusDM.map((x,i)=>tr[i]?(tvEma(plusDM,14)[i]/atr[i])*100:null);
  const minusDI=minusDM.map((x,i)=>tr[i]?(tvEma(minusDM,14)[i]/atr[i])*100:null);
  const dx=plusDI.map((x,i)=>x===null||minusDI[i]===null||x+minusDI[i]===0?null:100*Math.abs(x-minusDI[i])/(x+minusDI[i]));
  const adx=tvEma(dx.map(x=>x===null?0:x),14);
  const tenkan=close.map((_,i)=>i<8?null:(Math.max(...high.slice(i-8,i+1))+Math.min(...low.slice(i-8,i+1)))/2);
  const kijun=close.map((_,i)=>i<25?null:(Math.max(...high.slice(i-25,i+1))+Math.min(...low.slice(i-25,i+1)))/2);
  const last=close.length-1;
  return {sma,ema,upper,mean,lower,rsi,macd,macdSignal,stoch,atr,vwap,obv,tenkan,kijun,adx,
    snapshot:{price:close[last],sma20:sma[last],ema20:ema[last],rsi14:rsi[last],macd:macd[last],macdSignal:macdSignal[last],macdHistogram:macd[last]-macdSignal[last],bbUpper:upper[last],bbMiddle:mean[last],bbLower:lower[last],stoch14:stoch[last],atr14:atr[last],adx14:adx[last],plusDI:plusDI[last],minusDI:minusDI[last],vwap:vwap[last],obv:obv[last],ichimokuTenkan:tenkan[last],ichimokuKijun:kijun[last]}};
}
function tvLineData(values, rows) {
  return values.map((value,i)=>value===null||!Number.isFinite(value)?null:{time:rows[i].time,value}).filter(Boolean);
}
function tvInitChart() {
  const root=$("tvChart");
  if(!root||!window.LightweightCharts){$("tvStatus").textContent="Chart library could not load. Check your internet connection.";return false;}
  if(tvChart)return true;
  tvChart=LightweightCharts.createChart(root,{width:root.clientWidth||320,height:360,
    layout:{background:{type:"solid",color:"#0b1220"},textColor:"#aab8ce"},
    grid:{vertLines:{color:"#1c2a40"},horzLines:{color:"#1c2a40"}},
    rightPriceScale:{borderColor:"#26364e"},timeScale:{borderColor:"#26364e",timeVisible:true,secondsVisible:false},
    crosshair:{vertLine:{color:"#627a9f"},horzLine:{color:"#627a9f"}},
    attributionLogo:true});
  tvCandleSeries=tvChart.addSeries(LightweightCharts.CandlestickSeries,{upColor:"#25c58a",downColor:"#ff6376",borderVisible:false,wickUpColor:"#25c58a",wickDownColor:"#ff6376"});
  if(window.ResizeObserver){tvResizeObserver=new ResizeObserver(entries=>{for(const entry of entries){if(tvChart)tvChart.applyOptions({width:Math.max(300,Math.floor(entry.contentRect.width))});}});tvResizeObserver.observe(root);}
  else window.addEventListener("resize",()=>tvChart&&tvChart.applyOptions({width:root.clientWidth||320}));
  return true;
}
function tvSetLine(id, values, color, rows, title) {
  const checked=document.querySelector('[data-indicator="'+id+'"]');
  if(!checked||!checked.checked||!tvChart){if(tvIndicatorSeries[id]){tvChart.removeSeries(tvIndicatorSeries[id]);delete tvIndicatorSeries[id];}return;}
  if(!tvIndicatorSeries[id])tvIndicatorSeries[id]=tvChart.addSeries(LightweightCharts.LineSeries,{color,lineWidth:2,priceLineVisible:false,lastValueVisible:true,title});
  tvIndicatorSeries[id].setData(tvLineData(values,rows));
}
function tvRenderReadings(snapshot) {
  const root=$("tvReadings");root.replaceChildren();
  const groups=[
    ["sma", [["SMA 20",snapshot.sma20]]],["ema", [["EMA 20",snapshot.ema20]]],
    ["rsi", [["RSI 14",snapshot.rsi14]]],
    ["macd", [["MACD",snapshot.macd],["MACD signal",snapshot.macdSignal],["MACD histogram",snapshot.macdHistogram]]],
    ["bollinger", [["BB upper",snapshot.bbUpper],["BB middle",snapshot.bbMiddle],["BB lower",snapshot.bbLower]]],
    ["stochastic", [["Stochastic %K",snapshot.stoch14]]],["atr", [["ATR 14",snapshot.atr14]]],
    ["adx", [["ADX 14",snapshot.adx14],["+DI",snapshot.plusDI],["-DI",snapshot.minusDI]]],
    ["vwap", [["VWAP",snapshot.vwap]]],["obv", [["OBV",snapshot.obv]]],
    ["ichimoku", [["Ichimoku Tenkan",snapshot.ichimokuTenkan],["Ichimoku Kijun",snapshot.ichimokuKijun]]]
  ];
  const selected=[["Price",snapshot.price]];
  groups.forEach(([id,items])=>{const control=document.querySelector('[data-indicator="'+id+'"]');if(control&&control.checked)selected.push(...items);});
  selected.forEach(([label,value])=>{const item=document.createElement("div");item.className="indicator-value";const name=document.createElement("span");name.textContent=label;const val=document.createElement("strong");val.textContent=tvNumber(value,6);item.append(name,val);root.append(item);});
}
function tvRenderAnalysis(result) {
  const root=$("tvAnalysis");if(!root)return;root.replaceChildren();
  const bias=document.createElement("div");bias.className="analysis-bias "+(result.bias==="Bullish"?"bullish":result.bias==="Bearish"?"bearish":"neutral");bias.textContent=result.bias+" · evidence score "+(result.score>0?"+":"")+result.score;root.append(bias);
  const strength=document.createElement("p");strength.className="analysis-strength";strength.textContent=result.strength+" · "+result.candles_used+" closed candles";root.append(strength);
  const levels=document.createElement("div");levels.className="analysis-levels";
  [["Recent swing support",result.support],["Recent swing resistance",result.resistance],["ATR 14",result.atr]].forEach(([label,value])=>{const item=document.createElement("div");item.className="analysis-level";const name=document.createElement("span");name.textContent=label;const val=document.createElement("strong");val.textContent=tvNumber(value,6);item.append(name,val);levels.append(item);});root.append(levels);
  [["Bullish evidence",result.bullish],["Bearish evidence",result.bearish],["Neutral / caution",result.neutral],["Risks and limitations",result.risks]].forEach(([label,items])=>{const section=document.createElement("div");section.className="analysis-list";const title=document.createElement("strong");title.textContent=label;const list=document.createElement("ul");(items.length?items:["None identified in available data"]).forEach(value=>{const li=document.createElement("li");li.textContent=value;list.append(li);});section.append(title,list);root.append(section);});
  const method=document.createElement("p");method.className="analysis-method";method.textContent=result.method;root.append(method);
}
function tvApplyIndicators() {
  if(!tvChart||!tvCandles.length)return;
  const data=tvIndicators(tvCandles);tvLastSnapshot=data.snapshot;
  tvSetLine("sma",data.sma,"#f5c96a",tvCandles,"SMA 20");
  tvSetLine("ema",data.ema,"#7ea7ff",tvCandles,"EMA 20");
  tvSetLine("bollinger",data.upper,"#b38cff",tvCandles,"BB upper");
  tvSetLine("vwap",data.vwap,"#35d5c0",tvCandles,"VWAP");
  tvSetLine("ichimoku",data.tenkan,"#ff9c6e",tvCandles,"Ichimoku Tenkan");
  tvRenderReadings(data.snapshot);
  try{tvRenderAnalysis(window.CryptoTechnicalAnalysis.analyze(tvCandles,data.snapshot));}catch(error){const panel=$("tvAnalysis");if(panel)panel.textContent="Analysis unavailable: "+error.message;}
}
async function tvLoad() {
  if(!tvInitChart())return;
  const exchange=$("tvExchange").value, symbol=$("tvSymbol").value, interval=$("tvInterval").value, status=$("tvStatus");
  status.textContent="Loading "+exchange.toUpperCase()+" · "+symbol+" · "+interval+" closed public candles…";
  $("tvRefresh").disabled=true;
  try{
    const query=new URLSearchParams({exchange,symbol,interval,limit:"200"});
    const response=await fetch("/api/ohlcv?"+query.toString(),{cache:"no-store"});
    const payload=await response.json();
    if(!response.ok)throw new Error(payload.error||("Market data HTTP "+response.status));
    if(!Array.isArray(payload.candles)||payload.candles.length<30)throw new Error("Not enough closed candles were returned");
    tvCandles=payload.candles.map(row=>({time:Number(row.time),open:Number(row.open),high:Number(row.high),low:Number(row.low),close:Number(row.close),volume:Number(row.volume)}));
    if(tvCandles.some(x=>![x.time,x.open,x.high,x.low,x.close,x.volume].every(Number.isFinite)||x.time<=0||Math.min(x.open,x.high,x.low,x.close)<=0||x.volume<0||x.high<Math.max(x.open,x.close,x.low)||x.low>Math.min(x.open,x.close,x.high)))throw new Error("Invalid candle data received");
    for(let i=1;i<tvCandles.length;i++)if(tvCandles[i].time<=tvCandles[i-1].time)throw new Error("Candle timestamps are not strictly increasing");
    tvCandleSeries.setData(tvCandles);
    tvApplyIndicators();
    tvChart.timeScale().fitContent();
    status.textContent=exchange.toUpperCase()+" · "+symbol+" · "+interval+" · "+tvCandles.length+" closed candles · public spot data";
  }catch(error){status.textContent="Chart data unavailable: "+error.message+". Try again later."; }
  finally{$("tvRefresh").disabled=false;}
}
document.querySelectorAll("[data-indicator]").forEach(input=>input.addEventListener("change",tvApplyIndicators));
if($("tvRefresh"))$("tvRefresh").addEventListener("click",tvLoad);
if($("tvSymbol"))$("tvSymbol").addEventListener("change",tvLoad);
if($("tvExchange"))$("tvExchange").addEventListener("change",tvLoad);
if($("tvInterval"))$("tvInterval").addEventListener("change",tvLoad);
if($("tvChart"))tvLoad();

if($("exchangeFilter"))$("exchangeFilter").addEventListener("change",event=>{currentExchangeFilter=event.target.value;render();});
document.querySelectorAll(".tab").forEach(btn=>btn.addEventListener("click",()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));
  btn.classList.add("active");currentFilter=btn.dataset.filter;render();
}));
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js").catch(()=>{}));
load();setInterval(load,60000);
