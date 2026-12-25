const test=require('node:test');
const assert=require('node:assert/strict');
const {analyze}=require('./analysis.js');
function candles(n=80){return Array.from({length:n},(_,i)=>{const close=100+i*.1;return {open:close-.1,high:close+.5,low:close-.5,close,volume:1000};});}
test('combines indicator evidence into bullish bias without promising a trade',()=>{
 const result=analyze(candles(),{ema20:108,sma20:107,rsi14:60,macdHistogram:1,plusDI:30,minusDI:10,adx14:28,atr14:1});
 assert.equal(result.bias,'Bullish');assert.ok(result.bullish.length>=4);assert.match(result.method,/Rule-based/);
});
test('mixed indicators produce neutral bias and a caution',()=>{
 const result=analyze(candles(),{ema20:108,sma20:109,rsi14:50,macdHistogram:1,plusDI:30,minusDI:20,adx14:12,atr14:.5});
 assert.equal(result.bias,'Mixed / Neutral');assert.ok(result.risks.some(x=>x.includes('mixed')));
});
test('finds nearest confirmed swing support and resistance',()=>{
 const data=candles();data[70].low=105;data[71].low=106;data[72].low=107;data[74].high=120;data[75].high=119;data[76].high=118;
 const result=analyze(data,{ema20:108,sma20:107,rsi14:50,macdHistogram:0,plusDI:10,minusDI:10,adx14:15,atr14:1});
 assert.ok(result.support!==null);assert.ok(result.resistance!==null);
});
test('rejects too little or invalid market data',()=>{
 assert.throws(()=>analyze(candles(10),{}));
 const data=candles();data[79].close=NaN;assert.throws(()=>analyze(data,{}));
});

test('rejects malformed OHLCV anywhere in the analysis window',()=>{
 const data=candles();data[12].high=data[12].low-1;
 assert.throws(()=>analyze(data,{ema20:108,sma20:107,rsi14:60,macdHistogram:1,plusDI:30,minusDI:10,adx14:28,atr14:1}),/OHLCV/);
 const negativeVolume=candles();negativeVolume[20].volume=-1;
 assert.throws(()=>analyze(negativeVolume,{ema20:108,sma20:107,rsi14:60,macdHistogram:1,plusDI:30,minusDI:10,adx14:28,atr14:1}),/OHLCV/);
});
