(function(root){
  "use strict";
  function finite(v){return typeof v==="number"&&Number.isFinite(v);}
  function analyze(candles, indicators){
    if(!Array.isArray(candles)||candles.length<60||!indicators)throw new Error("At least 60 closed candles and indicator values are required");
    for(let i=0;i<candles.length;i++){
      const candle=candles[i];
      if(!candle||typeof candle!=="object")throw new Error("Candle data is invalid");
      const values=[candle.open,candle.high,candle.low,candle.close,candle.volume];
      if(!values.every(finite)||Math.min(candle.open,candle.high,candle.low,candle.close)<=0||candle.volume<0
        ||candle.high<Math.max(candle.open,candle.close,candle.low)||candle.low>Math.min(candle.open,candle.close,candle.high)){
        throw new Error("Candle OHLCV values are invalid");
      }
    }
    const price=candles[candles.length-1].close;
    if(!finite(price)||price<=0)throw new Error("Latest candle price is invalid");
    const s=indicators, bullish=[], bearish=[], neutral=[];
    function compare(label,a,b){if(!finite(a)||!finite(b)){neutral.push(label+": insufficient data");return;}if(a>b)bullish.push(label);else if(a<b)bearish.push(label);else neutral.push(label+": neutral");}
    compare("Price vs EMA 20",price,s.ema20);
    compare("EMA 20 vs SMA 20",s.ema20,s.sma20);
    if(finite(s.rsi14)){if(s.rsi14>=55&&s.rsi14<70)bullish.push("RSI momentum positive");else if(s.rsi14<=45&&s.rsi14>30)bearish.push("RSI momentum negative");else if(s.rsi14>=70)neutral.push("RSI elevated; overbought risk");else if(s.rsi14<=30)neutral.push("RSI depressed; oversold risk");else neutral.push("RSI near middle range");}else neutral.push("RSI: insufficient data");
    if(finite(s.macdHistogram)){if(s.macdHistogram>0)bullish.push("MACD histogram positive");else if(s.macdHistogram<0)bearish.push("MACD histogram negative");else neutral.push("MACD histogram flat");}
    if(finite(s.plusDI)&&finite(s.minusDI)){if(s.plusDI>s.minusDI)bullish.push("Positive directional movement leads");else if(s.minusDI>s.plusDI)bearish.push("Negative directional movement leads");else neutral.push("Directional movement balanced");}
    const strength=finite(s.adx14)&&s.adx14>=25?"Trend strength elevated":finite(s.adx14)?"Trend strength weak or developing":"ADX unavailable";
    const score=bullish.length-bearish.length;
    const bias=score>=2?"Bullish":score<=-2?"Bearish":"Mixed / Neutral";
    const recent=candles.slice(-80), supports=[],resistances=[];
    for(let i=1;i<recent.length-1;i++){
      const x=recent[i];
      if(x.low<=recent[i-1].low&&x.low<=recent[i+1].low&&x.low<price)supports.push(x.low);
      if(x.high>=recent[i-1].high&&x.high>=recent[i+1].high&&x.high>price)resistances.push(x.high);
    }
    const support=supports.length?Math.max(...supports):null;
    const resistance=resistances.length?Math.min(...resistances):null;
    const atr=finite(s.atr14)?s.atr14:null;
    const risks=[];
    if(finite(s.rsi14)&&(s.rsi14>=70||s.rsi14<=30))risks.push("RSI is at an extreme; reversal or continuation risk is elevated.");
    if(atr&&price&&atr/price>0.03)risks.push("Recent ATR is high relative to price; volatility risk is elevated.");
    if(!supports.length||!resistances.length)risks.push("A nearby swing support or resistance could not be identified from this sample.");
    if(bias==="Mixed / Neutral")risks.push("Indicators are mixed; this analysis does not justify a directional signal by itself.");
    return {bias,score,bullish,bearish,neutral,strength,support,resistance,atr,risks,price,candles_used:candles.length,method:"Rule-based indicator confluence; not a predictive AI model"};
  }
  const api={analyze};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  if(root)root.CryptoTechnicalAnalysis=api;
})(typeof window!=="undefined"?window:null);
