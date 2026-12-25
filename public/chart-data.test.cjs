const test=require("node:test");
const assert=require("node:assert/strict");
const {normalizeCandles}=require("./chart-data.js");
function payload(n=40){return {candles:Array.from({length:n},(_,i)=>({time:1700000000+i*3600,open:100+i,high:102+i,low:99+i,close:101+i,volume:10+i}))};}
test("normalizes valid closed candle payload",()=>{
 const result=normalizeCandles(payload());
 assert.equal(result.length,40);
 assert.deepEqual(Object.keys(result[0]),["time","open","high","low","close","volume"]);
 assert.equal(result[0].time,1700000000);
});
test("rejects missing, short and oversized candle arrays",()=>{
 assert.throws(()=>normalizeCandles(null),/Not enough/);
 assert.throws(()=>normalizeCandles(payload(29)),/Not enough/);
 assert.throws(()=>normalizeCandles(payload(201)),/Too many/);
});
test("rejects invalid prices, ranges, volume and timestamps",()=>{
 for(const [field,value] of [["open",0],["volume",-1],["time",-1],["time",1.5],["high",98],["low",103]]){
  const data=payload();data.candles[0][field]=value;
  assert.throws(()=>normalizeCandles(data));
 }
});
test("rejects non-finite and non-numeric candle fields",()=>{
 const data=payload();data.candles[0].close="not-a-number";
 assert.throws(()=>normalizeCandles(data));
});
test("requires strictly increasing unique timestamps",()=>{
 const data=payload();data.candles[2].time=data.candles[1].time;
 assert.throws(()=>normalizeCandles(data),/strictly increasing/);
 const reversed=payload();reversed.candles.reverse();
 assert.throws(()=>normalizeCandles(reversed),/strictly increasing/);
});
