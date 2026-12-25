# موبائل اور ویب ڈپلائمنٹ گائیڈ

## موجودہ پروجیکٹ

- GitHub repository: https://github.com/greathero114-cyber/AI-Crypto-Signals
- ترقیاتی برانچ: `feature/mvp-foundation`
- بنیادی ویب فائلیں: `public/`
- Cloudflare Pages کی آؤٹ پٹ ڈائریکٹری: `public`
- Build command درکار نہیں۔

## اہم حفاظتی نوٹس

1. یہ ابھی ترقیاتی برانچ ہے؛ اسے `main` میں ضم یا عوامی طور پر deploy نہیں کیا گیا۔
2. `AI Crypto Signals Scanner` کو دستی طور پر چلانے سے پہلے اس کے نتائج اور logs کا جائزہ ضروری ہے۔ یہ workflow سگنل ڈیٹا فائلوں کو اپ ڈیٹ اور commit کر سکتا ہے۔
3. چارٹ صرف Binance، Bybit اور OKX کے محدود public spot endpoints استعمال کرتا ہے۔ ہر وقت دستیابی کی ضمانت نہیں۔
4. تجزیہ rule-based ہے، AI ماڈل نہیں۔ ایپ خودکار ٹریڈ نہیں کرتی اور منافع کی ضمانت نہیں دیتی۔
5. عوامی لانچ سے پہلے مسلسل تین دن کی جانچ، تمام اہم ٹیسٹ، اور واضح منظوری ضروری ہے۔

## Cloudflare Pages پر بعد میں تعیناتی

منظوری کے بعد Cloudflare Pages میں اسی GitHub repository کو connect کریں، مطلوبہ branch منتخب کریں، Build command خالی رکھیں اور Build output directory `public` مقرر کریں۔ Preview URL پر موبائل اور desktop دونوں پر جانچ کریں۔

## Android پر انسٹال کرنا

Preview یا منظور شدہ ویب سائٹ Android Chrome میں کھولیں، براؤزر مینو سے **Install app** یا **Add to Home screen** منتخب کریں۔
