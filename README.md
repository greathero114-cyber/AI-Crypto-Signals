# AI Crypto Signals

A mobile-first, installable public crypto signal dashboard with:
- No user API keys and no exchange trading permissions.
- Public exchange market data through CCXT.
- A persistent JSON signal archive committed by GitHub Actions.
- PWA support (installable from the browser).
- Explicit signal lifecycle states: WAITING, ENTRY HIT, TARGET HIT, STOP LOSS, EXPIRED.
- No fabricated signals: the starter scanner only emits a signal when all configured checks pass.

## Important limitations
- This starter uses public exchange endpoints. Public endpoints can rate-limit, fail, or change.
- GitHub Actions scheduled jobs are best-effort, not guaranteed to run exactly every 5 minutes or 24/7.
- CoinMarketCap is not required for the initial scanner. Its public/keyless endpoints and terms must be verified before adding it as a data source.
- The initial strategy is a conservative technical prototype, not a proven profitable strategy.
- Signals are informational, not trade execution. Users should verify prices and risk independently.

## Project structure
- `public/`: PWA frontend.
- `scanner/scan.py`: market scanner and signal lifecycle updater.
- `public/data/`: live and historical JSON records (created on first run and served with the app).
- `.github/workflows/scan.yml`: scheduled scanner and automatic archive commit.
- `wrangler.toml`: optional Cloudflare Pages configuration.

## Start using it
1. Create a GitHub repository named `ai-crypto-signals`.
2. Upload all files from this project.
3. In GitHub, open **Settings → Actions → General** and allow GitHub Actions to create and approve pull requests / write repository contents (workflow needs Contents: Read and write).
4. Enable Actions if prompted, then run **Actions → AI Crypto Signals Scanner → Run workflow** once.
5. Connect the repository to Cloudflare Pages:
   - Build command: leave blank
   - Build output directory: `public`
   - Root directory: `/`
6. After deployment, open the Pages URL on Android Chrome → menu → **Add to Home screen** / **Install app**.

## GitHub Pages alternative
If you prefer GitHub Pages instead of Cloudflare Pages, publish the `public/` folder using a deployment workflow. Cloudflare Pages is the intended default here.

## Scanner configuration
Edit `scanner/scan.py`:
- `EXCHANGES`: public exchanges to scan.
- `MAX_SYMBOLS_PER_EXCHANGE`: maximum markets per exchange per run.
- `TIMEFRAME`: candle timeframe.
- `MIN_QUOTE_VOLUME_USDT`: minimum 24h quote volume filter.
- `MIN_RR`: minimum risk/reward ratio.

The first version intentionally creates very few or zero signals until market conditions pass its checks. Do not loosen filters merely to increase signal count.
