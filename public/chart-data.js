(function(root){
  "use strict";
  function normalizeCandles(payload, minimum=30) {
    if(!payload||!Array.isArray(payload.candles)||payload.candles.length<minimum)throw new Error("Not enough closed candles were returned");
    if(payload.candles.length>200)throw new Error("Too many candles were returned");
    const candles=payload.candles.map(row=>{
      if(!row||typeof row!=="object")throw new Error("Invalid candle row");
      const time=Number(row.time),open=Number(row.open),high=Number(row.high),low=Number(row.low),close=Number(row.close),volume=Number(row.volume);
      if(![time,open,high,low,close,volume].every(Number.isFinite)||!Number.isSafeInteger(time)||time<=0||Math.min(open,high,low,close)<=0||volume<0||high<Math.max(open,close,low)||low>Math.min(open,close,high))throw new Error("Invalid candle data received");
      return {time,open,high,low,close,volume};
    });
    for(let i=1;i<candles.length;i++)if(candles[i].time<=candles[i-1].time)throw new Error("Candle timestamps are not strictly increasing");
    return candles;
  }
  const api=Object.freeze({normalizeCandles});
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  if(root)root.AICryptoChartData=api;
})(typeof window!=="undefined"?window:null);
