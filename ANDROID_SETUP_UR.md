# موبائل سے سیٹ اپ (اردو)

1. GitHub پر `ai-crypto-signals` نام کی نئی repository بنائیں۔
2. اس ZIP کے تمام فولڈرز اور فائلیں repository میں اپ لوڈ کریں۔
3. Repository میں Settings → Actions → General کھولیں اور workflow کو contents لکھنے کی اجازت دیں۔
4. Actions میں جا کر `AI Crypto Signals Scanner` کو دستی طور پر Run کریں۔
5. Cloudflare Pages میں GitHub repository جوڑیں، Build output directory `public` رکھیں اور deploy کریں۔
6. Android Chrome میں ویب سائٹ کھولیں، مینو سے Install app یا Add to Home screen منتخب کریں۔

اہم: GitHub Actions کا schedule بہترین کوشش ہے، مقررہ سیکنڈ یا مکمل 24/7 ضمانت نہیں۔ پہلے دستی run سے لاگز چیک کریں۔ اگر API/data source عارضی طور پر دستیاب نہ ہو تو ایپ فرضی سگنل نہیں دکھائے گی۔