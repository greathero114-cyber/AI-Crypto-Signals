(function(root){
  "use strict";
  const definitions=[
    {id:"signals",name:"Crypto Signals",status:"available",enabled:true,element:"signals"},
    {id:"tradingView",name:"AI Trading View",status:"available",enabled:true,element:"tradingView"},
    {id:"freeEarning",name:"Free Earning",status:"planned",enabled:false},
    {id:"academy",name:"Trading Academy",status:"planned",enabled:false},
    {id:"coinAnalyst",name:"AI Coin Analyst",status:"planned",enabled:false},
    {id:"liquidity",name:"Liquidity Tools",status:"planned",enabled:false},
    {id:"marketNews",name:"Market News",status:"planned",enabled:false},
    {id:"aiAssistant",name:"AI Assistant",status:"planned",enabled:false},
    {id:"calculator",name:"AI Calculator & Ledger",status:"planned",enabled:false},
    {id:"community",name:"Community",status:"planned",enabled:false},
    {id:"whaleTracker",name:"Whale Tracker",status:"planned",enabled:false},
    {id:"walletTracker",name:"Wallet Tracker",status:"planned",enabled:false},
    {id:"englishTeacher",name:"English Learning",status:"planned",enabled:false},
    {id:"mehndiAcademy",name:"Mehndi Academy",status:"planned",enabled:false},
    {id:"games",name:"Games",status:"planned",enabled:false},
    {id:"entertainment",name:"Licensed Entertainment",status:"planned",enabled:false},
    {id:"tradingBot",name:"Trading Bot",status:"planned",enabled:false}
  ];
  const state=new Map(definitions.map(item=>[item.id,{...item}]));
  const listeners=new Set();
  function get(id){const item=state.get(id);return item?Object.freeze({...item}):null;}
  function getAll(){return definitions.map(item=>get(item.id));}
  function apply(scope){
    if(!scope||typeof scope.querySelectorAll!=="function")return;
    scope.querySelectorAll("[data-feature]").forEach(element=>{
      const item=get(element.dataset.feature);
      if(item)element.hidden=!item.enabled;
    });
  }
  function setEnabled(id,enabled){
    if(typeof enabled!=="boolean"||!state.has(id))return false;
    const current=state.get(id);
    if(current.status!=="available"&&!enabled)return false;
    if(current.status!=="available"&&enabled)return false;
    state.set(id,{...current,enabled});
    listeners.forEach(listener=>listener(get(id)));
    return true;
  }
  function subscribe(listener){
    if(typeof listener!=="function")throw new TypeError("Listener must be a function");
    listeners.add(listener);
    return ()=>listeners.delete(listener);
  }
  const api=Object.freeze({get,getAll,apply,setEnabled,subscribe});
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  if(root)root.AICryptoModules=api;
})(typeof window!=="undefined"?window:null);
