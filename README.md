# AI Crypto Signals

A mobile-first public crypto signal dashboard with:
- No user API keys and no exchange trading permissions.
- Public exchange market data through CCXT.
- A JSON archive of the latest known state for each signal.
- PWA support (installable from the browser).
- Signal lifecycle states: WAITING, ENTRY HIT, TARGET HIT, STOP LOSS, EXPIRED.
- No fabricated signals: the starter scanner emits a signal only when its configured checks pass.

## Important limitations
- Public exchange endpoints can rate-limit, fail, or change. The scanner is configured for ten CCXT venues: Binance, Bybit, OKX (formerly OKEx), Bitget, KuCoin, Gate, MEXC, HTX, BingX and Poloniex. Actual country access, account eligibility, spot-pair availability and endpoint support vary by exchange and may change; configuration does not mean every service is legally or reliably available in Pakistan.
- The scanner currently uses public spot USDT market data only; it does not connect user accounts or execute trades. It scans at most 15 liquid symbols per configured exchange per run, and gracefully skips venues whose public ticker/OHLCV methods are unavailable.
- GitHub Actions scheduled jobs are best-effort, not guaranteed to run exactly every 5 minutes or 24/7.
- The scanner is a technical prototype, not a validated profitable strategy.
- `history.json` stores the latest known state per signal ID; `signal_events.json` separately records observed lifecycle transitions. The event ledger is append-only in scanner logic, but is not tamper-proof storage.
- The dashboard includes a TradingView Lightweight Charts candlestick view. Its first server-side public spot candle adapters are Binance, Bybit and OKX; chart access is limited to the listed symbols and timeframes, and availability depends on each public endpoint and the user's network. Signal cards can be filtered by originating exchange. The other seven scanner venues are not yet enabled in the chart.
- Signals are informational, not trade execution. Users should verify prices, fees and risk independently. No profit or accuracy is guaranteed.

## Project structure
- `public/`: PWA frontend.
- `public/modules.js`: central feature registry; modules have stable IDs, availability states and runtime visibility controls. New modules are registered centrally and can be developed independently.
- `public/modules.test.cjs`: tests for feature IDs, availability and registry behavior.
- `scanner/scan.py`: market scanner and signal lifecycle updater.
- `scanner/indicators.py`: locally calculated, free technical-indicator library used in signal snapshots.
- `public/data/`: live and historical JSON records.
- `.github/workflows/scan.yml`: scheduled scanner and automatic data commits. GitHub schedule events run only from the repository's default branch; the feature branch is not a live scheduled feed. Scheduled runs are best-effort, and a manual run can update tracked signal data.
- `.github/workflows/tests.yml`: safe unit tests; does not run the live scanner or modify signal data.
- `wrangler.toml`: Cloudflare Pages configuration.
- `functions/api/ohlcv.js`: validated public OHLCV API adapters for Binance, Bybit and OKX.
- `functions/api/ohlcv.test.mjs`: offline tests for candle normalization and API validation.

## Deployment
Cloudflare Pages is the intended default:
- Build command: leave blank.
- Build output directory: `public`.
- Root directory: `/`.

After deployment, open the Pages URL on Android Chrome and choose **Add to Home screen** / **Install app**.

## Scanner configuration
Edit `scanner/scan.py`:
- `EXCHANGES`: ten configured public exchanges to scan (Binance, Bybit, OKX, Bitget, KuCoin, Gate.io, MEXC, HTX, BingX and Poloniex).
- `MAX_SYMBOLS_PER_EXCHANGE`: maximum markets per exchange per run.
- `TIMEFRAME`: candle timeframe.
- `MIN_QUOTE_VOLUME_USDT`: minimum 24h quote volume filter.
- `MIN_RR`: minimum risk/reward ratio.

The scanner may correctly produce zero signals when market conditions do not pass its checks. Do not loosen filters just to increase signal count.

## Free technical indicators

The scanner calculates a free indicator snapshot from closed public OHLCV candles for each new candidate signal. The initial library includes SMA, EMA, RSI, MACD, Bollinger Bands, ATR, Stochastic, ADX, VWAP, OBV and Ichimoku components. Calculations run locally with the project's open-source Python dependencies; no paid indicator API is required.

Indicator values are supporting market context, not guarantees or automatic trade instructions. The current prototype signal rules have not yet been validated against a broad historical dataset. The user-facing chart supports BTC, ETH, BNB, SOL, XRP, ADA and DOGE USDT spot pairs and 15m, 1h, 4h, 1d and 1w intervals. Users can toggle free SMA, EMA, Bollinger Bands, VWAP, RSI, MACD, Stochastic, ATR, ADX, OBV and Ichimoku readings. Lightweight Charts is the chart renderer; indicators are calculated by our own client-side code. This is not TradingView's proprietary Advanced Charts or full Trading Platform. Drawing tools, saved layouts and a backend AI explanation service are not implemented yet. The Pages Function at `/api/ohlcv` validates exchange, symbol, timeframe, OHLCV ranges and closed-candle timestamps before returning chart data. Its adapter tests use mocked upstream responses; they do not prove continuous live availability of any exchange endpoint. The chart also includes a transparent rule-based indicator-confluence summary, nearby swing support/resistance estimates and volatility cautions. This summary is not an AI model, not a validated predictive strategy and does not issue a trade recommendation.

## Data safety
- If an existing JSON data file is malformed or has an invalid structure, the scanner stops rather than silently replacing it with an empty default.
- The event ledger records transitions observed between scans; polling can miss brief intraperiod price touches. It is not an exchange execution record.
- Event records are append-only by application logic, not cryptographically protected against repository administrators or forced history rewrites.


Scanner input safety: candidate generation rejects non-finite or non-positive prices, malformed OHLCV rows, negative volume, impossible candle ranges, duplicate or out-of-order timestamps, and timestamped ticker prices older than five minutes. Exchanges that omit ticker timestamps remain compatible, but their freshness cannot be independently verified. Invalid or non-finite quote-volume values are ignored. These checks are covered by the scanner unit tests.


## Modular feature foundation

The frontend now has a central feature registry for the current Signals and AI Trading View sections and planned independent modules (Free Earning, Academy, Coin Analyst, Liquidity, News, AI Assistant, Calculator/Ledger, Community, Whale/Wallet Trackers, learning, entertainment and Trading Bot). Planned modules remain disabled and are not presented as finished features. The registry currently controls frontend visibility at runtime; persistent admin controls, accounts/permissions and backend module APIs are future work. Each module should be implemented and tested independently before it is enabled.


## Release status

This repository is still under development on `feature/mvp-foundation`. It has not been merged into `main` or publicly deployed. Automated tests cover scanner validation, frontend modules, technical analysis, service-worker behavior, PWA assets and market-data API normalization. These offline tests do not replace live exchange checks, browser/device testing or a monitored three-day acceptance period. Public deployment and launch require explicit approval.

The planned modules listed above are not part of the current MVP. They must not be described as available until separately implemented, tested and enabled.
