# SolTail Atlas

> **Solana Long-Tail Liquidity Structure, Launchpad Survival & Sector Narrative Rotation Research Studio — with Drop-In Live SVG Chart Embeds and Automated Data Stories.**
>
> **Data by [CoinGecko API](https://www.coingecko.com/en/api)** · Built for the **Superteam Earn × CoinGecko "Long Tail" Hackathon on Solana (Analytics, Data & Media Track)**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python >= 3.10](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Runtime%20Deps-0%20(Stdlib)-10B981.svg)](pyproject.toml)
[![Data by CoinGecko API](https://img.shields.io/badge/Data%20by-CoinGecko%20API-8DC63F.svg)](https://www.coingecko.com/en/api)

---

## The Bar Is Insight — Why SolTail Atlas?

Most crypto dashboards dump raw price tables without answering what the market structure actually means. **SolTail Atlas** turns live CoinGecko + Solana RPC telemetry into **original, shareable research**:

1. **Solana Sector Narrative Rotation Matrix**: Market-cap weighted 24h & 7d performance across four Solana narratives (**DeFi & DEX**, **Meme & Culture**, **LST & Core Infra**, **DePIN & AI**) measured directly against the **SOL L1 benchmark** to surface exact rotation alpha and volume-to-mcap velocity.
2. **DEX Liquidity Structure & Herfindahl-Hirschman Index (HHI)**: Aggregates live Solana DEX reserves and 24h volume by venue (`raydium`, `orca`, `meteora`, `pumpswap`, `pump-fun`, etc.) to compute the **HHI liquidity concentration index (`0–10,000`)** and **capital efficiency (`24h Vol / Reserve`)**.
3. **Launchpad Liquidity Survival Funnel + Solana RPC Hygiene**: Buckets live Solana pools by age cohort (`<6h Fresh`, `6h–24h Day-1`, `1d–7d Week-1`, `>7d Established`) against `$10K`, `$50K`, and `$250K` reserve floors, paired with a single-batch Solana Mainnet RPC audit showing what percentage of surviving pools have revoked **both** `mintAuthority` and `freezeAuthority`.
4. **Drop-In Live SVG Embeds & Automated Data-Story Publisher**: Serves responsive, zero-JS standalone SVG charts (`/embed/*.svg` and `/embed/card`) that writers can embed directly into **Substack, Notion, GitHub READMEs, Mirror, or blogs**, plus one-command export of a static **HTML Research Newsletter**, **Markdown Article**, and **6-post X Data Story Thread**.

---

## Screenshots (Rendered from Live CoinGecko & Solana Mainnet RPC Data)

### 1. Editorial Research Studio — Executive Insights & Sector Narrative Rotation
![SolTail Atlas Editorial Overview and Sector Rotation](docs/screenshots/01-atlas-sector-rotation.png)

### 2. DEX Venue Liquidity Structure (HHI Concentration) & Capital Efficiency
![DEX Liquidity Structure and HHI](docs/screenshots/02-atlas-dex-hhi.png)

### 3. Launchpad Survival Funnel & Solana Mainnet RPC Authority Hygiene Audit
![Launchpad Survival Funnel and RPC Hygiene](docs/screenshots/03-atlas-survival-hygiene.png)

### 4. Automated Data Story Publisher — HTML Newsletter, Live SVG Embeds & 6-Post X Thread
![Automated Data Story Publisher and Embeds](docs/screenshots/04-atlas-publisher-embeds.png)

---

## Quickstart (Zero `pip install`, `$0`, Runs in 1 Command)

> **Prerequisites**: Python `>= 3.10`. Uses **100% Python standard library** at runtime—no third-party packages, no database, no paid API key required.

```bash
# 1. Clone the repository
git clone https://github.com/95xp4qk8y5-code/soltail-atlas.git
cd soltail-atlas

# 2. Optional: copy .env.example to add a CoinGecko Analyst/Pro API key
cp .env.example .env

# 3. Run the automated unit, SVG XML, publisher & HTTP server test suite
python3 -m unittest discover -s tests -v

# 4. Launch the interactive Editorial Research Studio & Live SVG Embed Server
python3 -m soltail_atlas serve
# Open http://127.0.0.1:8787
```

### CLI & Live Verification Commands

```bash
# Run the live CoinGecko + Solana Mainnet RPC integration test
SOLTAIL_ATLAS_LIVE=1 python3 -m unittest tests/test_live.py -v

# Print executive takeaways + X thread preview directly in terminal
python3 -m soltail_atlas demo --token JUP

# Export a complete static publication bundle (newsletter.html, article.md, x_thread.txt, 4 SVGs, data.json)
python3 -m soltail_atlas publish --token JUP --out output/edition

# Print full Markdown research dispatch (or add --json for raw dataset)
python3 -m soltail_atlas study --token JUP
```

### Drop-In Live Chart Embeds for Writers

Once `python3 -m soltail_atlas serve` is running (locally or deployed to any Python host):

```html
<!-- Embed responsive live SVG chart directly -->
<img src="http://127.0.0.1:8787/embed/sector-rotation.svg" alt="Solana Sector Rotation — Data by CoinGecko API" />

<!-- Or embed as an iframe card -->
<iframe src="http://127.0.0.1:8787/embed/card?chart=survival-funnel" width="780" height="430" frameborder="0"></iframe>
```

Available live SVG endpoints:
- `/embed/sector-rotation.svg` — 7d & 24h Market-Cap Weighted Solana Sector Rotation vs SOL
- `/embed/dex-liquidity.svg` — DEX Venue Liquidity Share, Volume & HHI Concentration
- `/embed/survival-funnel.svg` — Launchpad Cohort Survival Funnel (`$10K / $50K / $250K`) + RPC Hygiene
- `/embed/token-card.svg?token=JUP` — Live 24h 1h-OHLCV Token Card for `JUP`, `BONK`, `WIF`, `JTO`, `RAY`, or `SOL`

---

## How CoinGecko API is Used

CoinGecko API drives every analytical model and published chart in SolTail Atlas (`soltail_atlas/providers.py`):

1. **Batch Sector Market Ingestion**: Calls CoinGecko `/api/v3/coins/markets` (`price_change_percentage=24h,7d`) across `SOL` and 16 flagship Solana tokens across 4 ecosystem narratives in a single call to compute market-cap weighted sector returns, 7d rotation alpha vs SOL, and volume-to-mcap velocity.
2. **Solana On-Chain DEX Pool Cohorts**: Pulls live Solana `trending_pools` and `new_pools` via CoinGecko Onchain (`pro-api.coingecko.com/api/v3/onchain` when `COINGECKO_API_KEY` is configured, or zero-key public GeckoTerminal v2 mirror out-of-the-box) to compute DEX HHI liquidity concentration, venue capital efficiency, and age-cohort survival funnels.
3. **Live Embeddable Token OHLCV**: Queries `/networks/solana/tokens/{mint}?include=top_pools` and `/networks/solana/pools/{pool}/ohlcv/hour?limit=24` to render live embeddable SVG research cards.
4. **Security & Attribution**: API keys are scrubbed (`REDACTED`) from citation logs and never committed. Every SVG chart, HTML newsletter, Markdown dispatch, HTTP header (`X-Data-Attribution`), and X thread carries explicit **`Data by CoinGecko API`** attribution.

---

## How Solana is Used

SolTail Atlas pairs CoinGecko market telemetry with direct **Solana Mainnet-Beta JSON-RPC** verification (`soltail_atlas/providers.py`):

1. **Single-Batch On-Chain Hygiene Audit (`getMultipleAccounts`)**: Audits up to 16 top pool base token mints in one atomic JSON-RPC `jsonParsed` call, inspecting `mintAuthority`, `freezeAuthority`, and SPL Token vs Token-2022 (`TokenzQd...`) program ownership.
2. **Slot-Anchored Reproducibility**: Every dataset, SVG chart, newsletter edition, and X thread embeds the exact verified Solana Mainnet `slot` alongside a canonical `SHA-256` dataset checksum so readers can independently audit every statistic.

---

## Accessibility

Every metric card, SVG chart, and editorial badge combines explicit text status indicators (`[OK]`, `[WARN]`, `[HIGH]`) with direct numeric labels so insights remain readable regardless of color vision.

---

## License

MIT License — see [LICENSE](LICENSE).  
All market and DEX data: **Data by [CoinGecko API](https://www.coingecko.com/en/api)**.
