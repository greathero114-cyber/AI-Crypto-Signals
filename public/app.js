const $ = (id) => document.getElementById(id);
let allSignals = [];
let signalEvents = [];
let currentFilter = "active";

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
  let list=allSignals;
  if(currentFilter==="active")list=list.filter(s=>!["STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED"].includes(s.status));
  if(currentFilter==="closed")list=list.filter(s=>["STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED"].includes(s.status));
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
document.querySelectorAll(".tab").forEach(btn=>btn.addEventListener("click",()=>{
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));
  btn.classList.add("active");currentFilter=btn.dataset.filter;render();
}));
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js").catch(()=>{}));
load();setInterval(load,60000);
