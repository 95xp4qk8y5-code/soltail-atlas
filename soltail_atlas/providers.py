from __future__ import annotations

import hashlib
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import FEATURED_SOLANA_MINTS, SOLANA_SECTORS, AtlasConfig


@dataclass
class SourceCitation:
    id: str
    source: str
    endpoint: str
    http_status: int
    fetched_at: str
    sha256: str
    slot: int | None = None


class AtlasDataProvider:
    """Zero-dependency HTTP provider for CoinGecko API (public or Pro) and Solana Mainnet RPC."""

    def __init__(self, config: AtlasConfig) -> None:
        self.config = config
        self._cache: dict[str, tuple[float, Any, SourceCitation]] = {}
        self._ttl_sec = 90.0
        self._ssl = ssl.create_default_context()
        self._last_onchain_ts = 0.0

    def _headers(self, is_core: bool) -> dict[str, str]:
        h = {
            "Accept": "application/json",
            "User-Agent": "SolTailAtlas/1.0 (+https://github.com/95xp4qk8y5-code/soltail-atlas)",
        }
        if self.config.coingecko_api_key:
            if self.config.coingecko_api_tier == "pro":
                h["x-cg-pro-api-key"] = self.config.coingecko_api_key
            elif is_core and self.config.coingecko_api_tier == "demo":
                h["x-cg-demo-api-key"] = self.config.coingecko_api_key
        return h

    def _get_json(self, url: str, source: str, cid: str, is_core: bool) -> tuple[Any, SourceCitation]:
        now = time.time()
        if url in self._cache:
            exp, data, cite = self._cache[url]
            if exp > now:
                return data, cite

        last_err: Exception | None = None
        for attempt in range(4):
            if not is_core and self.config.mode == "live-public":
                delta = time.time() - self._last_onchain_ts
                if delta < 0.55:
                    time.sleep(0.55 - delta)
                self._last_onchain_ts = time.time()

            req = urllib.request.Request(url, headers=self._headers(is_core))
            try:
                with urllib.request.urlopen(req, timeout=15, context=self._ssl) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                    data = json.loads(raw)
                    cite = SourceCitation(
                        id=cid,
                        source=source,
                        endpoint=_sanitize_url(url),
                        http_status=resp.status,
                        fetched_at=datetime.now(timezone.utc).isoformat(),
                        sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    )
                    self._cache[url] = (time.time() + self._ttl_sec, data, cite)
                    return data, cite
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code == 429 and attempt < 3:
                    retry_after = float(exc.headers.get("Retry-After", "0") or 0)
                    time.sleep(min(retry_after, 8.0) if retry_after > 0 else 2.0 * (attempt + 1))
                    continue
                raise
            except Exception as exc:
                last_err = exc
                if attempt < 3:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise
        assert last_err is not None
        raise last_err

    def _solana_rpc(self, method: str, params: list[Any], cid: str) -> tuple[Any, SourceCitation]:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
        req = urllib.request.Request(
            self.config.solana_rpc_url,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "SolTailAtlas/1.0"},
        )
        with urllib.request.urlopen(req, timeout=15, context=self._ssl) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw)
            if "error" in parsed:
                raise RuntimeError(f"Solana RPC {method} error: {parsed['error']}")
            result = parsed.get("result")
            slot = None
            if isinstance(result, dict) and isinstance(result.get("context"), dict):
                slot = result["context"].get("slot")
            elif isinstance(result, int):
                slot = result
            cite = SourceCitation(
                id=cid,
                source="Solana RPC Mainnet",
                endpoint=f"{self.config.solana_rpc_url}#{method}",
                http_status=resp.status,
                fetched_at=datetime.now(timezone.utc).isoformat(),
                sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                slot=slot,
            )
            return result, cite

    def fetch_study_inputs(self, featured_symbol: str = "JUP") -> dict[str, Any]:
        if self.config.offline:
            return build_offline_inputs(featured_symbol)

        citations: list[SourceCitation] = []

        # 1. Batch CoinGecko /coins/markets for SOL + all 16 sector coins in ONE call
        all_ids = ["solana"] + [coin["id"] for coins in SOLANA_SECTORS.values() for coin in coins]
        markets_url = (
            f"{self.config.core_base_url}/coins/markets?vs_currency=usd"
            f"&ids={urllib.parse.quote(','.join(all_ids))}"
            f"&order=market_cap_desc&per_page=50&page=1&sparkline=false&price_change_percentage=24h,7d"
        )
        markets_raw, c_mkt = self._get_json(markets_url, "CoinGecko API", "CG-01", is_core=True)
        citations.append(c_mkt)

        # 2. Solana trending pools & newly created pools from CoinGecko Onchain
        trending_url = f"{self.config.onchain_base_url}/networks/solana/trending_pools?page=1"
        trending_raw, c_tr = self._get_json(trending_url, "CoinGecko Onchain (GeckoTerminal)", "CG-02", is_core=False)
        citations.append(c_tr)

        new_url = f"{self.config.onchain_base_url}/networks/solana/new_pools?page=1"
        new_raw, c_new = self._get_json(new_url, "CoinGecko Onchain (GeckoTerminal)", "CG-03", is_core=False)
        citations.append(c_new)

        pools = _dedupe_pools(_parse_pools(trending_raw) + _parse_pools(new_raw))

        # 3. Featured token OHLCV card (default JUP)
        feat_sym = featured_symbol.upper()
        feat_mint = FEATURED_SOLANA_MINTS.get(feat_sym, FEATURED_SOLANA_MINTS["JUP"])
        feat_token_url = f"{self.config.onchain_base_url}/networks/solana/tokens/{feat_mint}?include=top_pools"
        feat_raw, c_ft = self._get_json(feat_token_url, "CoinGecko Onchain (GeckoTerminal)", "CG-04", is_core=False)
        citations.append(c_ft)

        feat_attrs = (feat_raw.get("data") or {}).get("attributes") or {}
        included = feat_raw.get("included") or []
        top_pool = included[0] if included else None
        ohlcv_list: list[dict[str, float]] = []
        top_pool_name = ""
        if top_pool:
            p_addr = (top_pool.get("attributes") or {}).get("address", "")
            top_pool_name = (top_pool.get("attributes") or {}).get("name", "")
            if p_addr:
                try:
                    ohlcv_url = f"{self.config.onchain_base_url}/networks/solana/pools/{p_addr}/ohlcv/hour?limit=24"
                    ohlcv_raw, c_oh = self._get_json(
                        ohlcv_url, "CoinGecko Onchain (GeckoTerminal)", "CG-05", is_core=False
                    )
                    citations.append(c_oh)
                    rows = ((ohlcv_raw.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
                    for r in reversed(rows):
                        ohlcv_list.append(
                            {
                                "timestamp": float(r[0]),
                                "open": float(r[1]),
                                "high": float(r[2]),
                                "low": float(r[3]),
                                "close": float(r[4]),
                                "volume": float(r[5]),
                            }
                        )
                except Exception:
                    pass

        # 4. Single-batch Solana Mainnet RPC getMultipleAccounts for Mint/Freeze Hygiene Audit!
        candidate_mints: list[str] = []
        seen_mints: set[str] = set()
        for p in sorted(pools, key=lambda x: x["reserve_usd"], reverse=True):
            m = p.get("base_mint", "")
            if m and m not in seen_mints and len(m) >= 32:
                seen_mints.add(m)
                candidate_mints.append(m)
            if len(candidate_mints) >= 16:
                break

        rpc_slot = 0
        hygiene_map: dict[str, dict[str, Any]] = {}
        if candidate_mints:
            batch_res, c_sol = self._solana_rpc(
                "getMultipleAccounts",
                [candidate_mints, {"encoding": "jsonParsed"}],
                "SOL-01",
            )
            citations.append(c_sol)
            rpc_slot = int((batch_res.get("context") or {}).get("slot") or 0)
            values = batch_res.get("value") or []
            for mint, acc in zip(candidate_mints, values):
                if not acc:
                    continue
                info = (((acc.get("data") or {}).get("parsed") or {}).get("info")) or {}
                hygiene_map[mint] = {
                    "program": "Token-2022"
                    if acc.get("owner") == "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
                    else "SPL Token",
                    "mint_authority_revoked": info.get("mintAuthority") is None,
                    "freeze_authority_revoked": info.get("freezeAuthority") is None,
                    "decimals": info.get("decimals"),
                }

        return {
            "mode": self.config.mode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "solana_slot": rpc_slot,
            "markets": markets_raw if isinstance(markets_raw, list) else [],
            "pools": pools,
            "hygiene_by_mint": hygiene_map,
            "featured": {
                "symbol": str(feat_attrs.get("symbol") or feat_sym),
                "name": str(feat_attrs.get("name") or feat_sym),
                "mint": feat_mint,
                "price_usd": _to_float(feat_attrs.get("price_usd")),
                "reserve_usd": _to_float(feat_attrs.get("total_reserve_in_usd")),
                "volume_24h_usd": _to_float((feat_attrs.get("volume_usd") or {}).get("h24")),
                "fdv_usd": _to_float(feat_attrs.get("fdv_usd")),
                "top_pool_name": top_pool_name,
                "ohlcv_1h": ohlcv_list,
            },
            "citations": [asdict(c) for c in citations],
        }


def _sanitize_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    qs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    clean_qs = [
        (k, "REDACTED" if any(s in k.lower() for s in ("key", "token", "secret")) else v)
        for k, v in qs
    ]
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(clean_qs), parsed.fragment)
    )


def _to_float(v: Any) -> float:
    try:
        return float(v) if v is not None and v != "" else 0.0
    except (ValueError, TypeError):
        return 0.0


def _parse_pools(raw: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in raw.get("data") or []:
        attrs = item.get("attributes") or {}
        rels = item.get("relationships") or {}
        base_id = ((rels.get("base_token") or {}).get("data") or {}).get("id", "")
        dex_id = ((rels.get("dex") or {}).get("data") or {}).get("id", "unknown")
        base_mint = base_id[len("solana_") :] if base_id.startswith("solana_") else base_id
        tx24 = ((attrs.get("transactions") or {}).get("h24")) or {}
        out.append(
            {
                "address": str(attrs.get("address") or ""),
                "name": str(attrs.get("name") or "Unknown"),
                "dex": str(dex_id),
                "base_mint": base_mint,
                "price_usd": _to_float(attrs.get("base_token_price_usd")),
                "reserve_usd": _to_float(attrs.get("reserve_in_usd")),
                "fdv_usd": _to_float(attrs.get("fdv_usd")),
                "volume_24h_usd": _to_float((attrs.get("volume_usd") or {}).get("h24")),
                "price_change_24h_pct": _to_float((attrs.get("price_change_percentage") or {}).get("h24")),
                "buys_24h": int(tx24.get("buys") or 0),
                "sells_24h": int(tx24.get("sells") or 0),
                "created_at": attrs.get("pool_created_at"),
            }
        )
    return out


def _dedupe_pools(pools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    res: list[dict[str, Any]] = []
    for p in pools:
        addr = p.get("address", "")
        if addr and addr not in seen:
            seen.add(addr)
            res.append(p)
    return res


def build_offline_inputs(featured_symbol: str = "JUP") -> dict[str, Any]:
    """Deterministic offline study dataset for CI/tests & offline demos."""
    now = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)
    markets = [
        {"id": "solana", "symbol": "sol", "name": "Solana", "current_price": 54.10, "market_cap": 27_100_000_000, "total_volume": 9_400_000_000, "price_change_percentage_24h": -12.4, "price_change_percentage_7d_in_currency": -8.2},
        {"id": "jupiter-exchange-solana", "symbol": "jup", "name": "Jupiter", "current_price": 0.1736, "market_cap": 576_000_000, "total_volume": 62_900_000, "price_change_percentage_24h": -14.8, "price_change_percentage_7d_in_currency": -4.1},
        {"id": "raydium", "symbol": "ray", "name": "Raydium", "current_price": 1.62, "market_cap": 470_000_000, "total_volume": 58_000_000, "price_change_percentage_24h": -9.5, "price_change_percentage_7d_in_currency": 3.4},
        {"id": "orca", "symbol": "orca", "name": "Orca", "current_price": 1.48, "market_cap": 82_000_000, "total_volume": 14_200_000, "price_change_percentage_24h": -6.2, "price_change_percentage_7d_in_currency": 5.1},
        {"id": "kamino", "symbol": "kmno", "name": "Kamino", "current_price": 0.095, "market_cap": 128_000_000, "total_volume": 19_500_000, "price_change_percentage_24h": -7.1, "price_change_percentage_7d_in_currency": 2.8},
        {"id": "bonk", "symbol": "bonk", "name": "Bonk", "current_price": 0.00000164, "market_cap": 1_120_000_000, "total_volume": 140_000_000, "price_change_percentage_24h": -17.1, "price_change_percentage_7d_in_currency": -15.4},
        {"id": "dogwifcoin", "symbol": "wif", "name": "dogwifhat", "current_price": 0.64, "market_cap": 640_000_000, "total_volume": 195_000_000, "price_change_percentage_24h": -19.8, "price_change_percentage_7d_in_currency": -18.2},
        {"id": "popcat", "symbol": "popcat", "name": "Popcat", "current_price": 0.31, "market_cap": 304_000_000, "total_volume": 72_000_000, "price_change_percentage_24h": -16.0, "price_change_percentage_7d_in_currency": -11.9},
        {"id": "cat-in-a-dogs-world", "symbol": "mew", "name": "MEW", "current_price": 0.0029, "market_cap": 258_000_000, "total_volume": 48_000_000, "price_change_percentage_24h": -14.2, "price_change_percentage_7d_in_currency": -10.5},
        {"id": "jito-governance-token", "symbol": "jto", "name": "Jito", "current_price": 1.84, "market_cap": 540_000_000, "total_volume": 51_000_000, "price_change_percentage_24h": -8.1, "price_change_percentage_7d_in_currency": 4.2},
        {"id": "jito-staked-sol", "symbol": "jitosol", "name": "Jito Staked SOL", "current_price": 62.80, "market_cap": 910_000_000, "total_volume": 38_000_000, "price_change_percentage_24h": -11.9, "price_change_percentage_7d_in_currency": -7.8},
        {"id": "pyth-network", "symbol": "pyth", "name": "Pyth Network", "current_price": 0.19, "market_cap": 690_000_000, "total_volume": 44_000_000, "price_change_percentage_24h": -10.4, "price_change_percentage_7d_in_currency": -1.5},
        {"id": "wormhole", "symbol": "w", "name": "Wormhole", "current_price": 0.14, "market_cap": 395_000_000, "total_volume": 35_000_000, "price_change_percentage_24h": -13.0, "price_change_percentage_7d_in_currency": -5.6},
        {"id": "render-token", "symbol": "render", "name": "Render", "current_price": 4.12, "market_cap": 2_130_000_000, "total_volume": 168_000_000, "price_change_percentage_24h": -4.2, "price_change_percentage_7d_in_currency": 9.6},
        {"id": "helium", "symbol": "hnt", "name": "Helium", "current_price": 3.85, "market_cap": 680_000_000, "total_volume": 29_000_000, "price_change_percentage_24h": -2.8, "price_change_percentage_7d_in_currency": 7.4},
        {"id": "io", "symbol": "io", "name": "io.net", "current_price": 1.12, "market_cap": 152_000_000, "total_volume": 41_000_000, "price_change_percentage_24h": -5.9, "price_change_percentage_7d_in_currency": 6.1},
        {"id": "grass", "symbol": "grass", "name": "Grass", "current_price": 1.44, "market_cap": 350_000_000, "total_volume": 55_000_000, "price_change_percentage_24h": -1.9, "price_change_percentage_7d_in_currency": 11.8},
    ]

    pools = [
        {"address": "PoolRay1", "name": "SOL / USDC", "dex": "raydium", "base_mint": FEATURED_SOLANA_MINTS["SOL"], "price_usd": 54.10, "reserve_usd": 4_820_000, "fdv_usd": 31_000_000_000, "volume_24h_usd": 19_400_000, "price_change_24h_pct": -12.4, "buys_24h": 14200, "sells_24h": 16100, "created_at": (now - timedelta(days=420)).isoformat()},
        {"address": "PoolOrca1", "name": "JUP / SOL", "dex": "orca", "base_mint": FEATURED_SOLANA_MINTS["JUP"], "price_usd": 0.1736, "reserve_usd": 1_230_000, "fdv_usd": 1_190_000_000, "volume_24h_usd": 4_330_000, "price_change_24h_pct": -14.8, "buys_24h": 1581, "sells_24h": 1698, "created_at": (now - timedelta(days=260)).isoformat()},
        {"address": "PoolMet1", "name": "WIF / SOL", "dex": "meteora", "base_mint": FEATURED_SOLANA_MINTS["WIF"], "price_usd": 0.64, "reserve_usd": 890_000, "fdv_usd": 640_000_000, "volume_24h_usd": 5_100_000, "price_change_24h_pct": -19.8, "buys_24h": 2100, "sells_24h": 2650, "created_at": (now - timedelta(days=190)).isoformat()},
        {"address": "PoolMet2", "name": "JTO / SOL", "dex": "meteora", "base_mint": FEATURED_SOLANA_MINTS["JTO"], "price_usd": 1.84, "reserve_usd": 540_000, "fdv_usd": 1_840_000_000, "volume_24h_usd": 1_250_000, "price_change_24h_pct": -8.1, "buys_24h": 620, "sells_24h": 590, "created_at": (now - timedelta(days=120)).isoformat()},
        {"address": "PoolPS1", "name": "ALPHA / SOL", "dex": "pumpswap", "base_mint": "AlphaMint1111111111111111111111111111111111", "price_usd": 0.0042, "reserve_usd": 115_000, "fdv_usd": 4_200_000, "volume_24h_usd": 640_000, "price_change_24h_pct": 42.5, "buys_24h": 1240, "sells_24h": 890, "created_at": (now - timedelta(days=3)).isoformat()},
        {"address": "PoolPS2", "name": "BETA / SOL", "dex": "pumpswap", "base_mint": "BetaMint11111111111111111111111111111111111", "price_usd": 0.0008, "reserve_usd": 38_000, "fdv_usd": 800_000, "volume_24h_usd": 210_000, "price_change_24h_pct": 18.0, "buys_24h": 410, "sells_24h": 370, "created_at": (now - timedelta(hours=14)).isoformat()},
        {"address": "PoolPF1", "name": "MICRO1 / SOL", "dex": "pump-fun", "base_mint": "Micro1Mint111111111111111111111111111111111", "price_usd": 0.000012, "reserve_usd": 4_200, "fdv_usd": 12_000, "volume_24h_usd": 9_500, "price_change_24h_pct": -31.0, "buys_24h": 28, "sells_24h": 64, "created_at": (now - timedelta(hours=2)).isoformat()},
        {"address": "PoolPF2", "name": "MICRO2 / SOL", "dex": "pump-fun", "base_mint": "Micro2Mint111111111111111111111111111111111", "price_usd": 0.000004, "reserve_usd": 1_850, "fdv_usd": 4_000, "volume_24h_usd": 2_400, "price_change_24h_pct": -54.0, "buys_24h": 11, "sells_24h": 49, "created_at": (now - timedelta(minutes=45)).isoformat()},
        {"address": "PoolPF3", "name": "FRESH / SOL", "dex": "pump-fun", "base_mint": "FreshMint1111111111111111111111111111111111", "price_usd": 0.00009, "reserve_usd": 14_500, "fdv_usd": 90_000, "volume_24h_usd": 82_000, "price_change_24h_pct": 12.2, "buys_24h": 140, "sells_24h": 115, "created_at": (now - timedelta(hours=3)).isoformat()},
        {"address": "PoolRay2", "name": "DAY1 / SOL", "dex": "raydium", "base_mint": "Day1Mint11111111111111111111111111111111111", "price_usd": 0.0021, "reserve_usd": 74_000, "fdv_usd": 2_100_000, "volume_24h_usd": 310_000, "price_change_24h_pct": 6.8, "buys_24h": 310, "sells_24h": 270, "created_at": (now - timedelta(hours=18)).isoformat()},
    ]

    hygiene = {
        FEATURED_SOLANA_MINTS["SOL"]: {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 9},
        FEATURED_SOLANA_MINTS["JUP"]: {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 6},
        FEATURED_SOLANA_MINTS["WIF"]: {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 6},
        FEATURED_SOLANA_MINTS["JTO"]: {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 9},
        "AlphaMint1111111111111111111111111111111111": {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 6},
        "BetaMint11111111111111111111111111111111111": {"program": "Token-2022", "mint_authority_revoked": True, "freeze_authority_revoked": False, "decimals": 6},
        "Micro1Mint111111111111111111111111111111111": {"program": "SPL Token", "mint_authority_revoked": False, "freeze_authority_revoked": False, "decimals": 6},
        "Day1Mint11111111111111111111111111111111111": {"program": "SPL Token", "mint_authority_revoked": True, "freeze_authority_revoked": True, "decimals": 6},
    }

    ohlcv = [
        {"timestamp": 1796450400 + i * 3600, "open": 0.193 - i * 0.0014, "high": 0.195 - i * 0.0013, "low": 0.190 - i * 0.0015, "close": 0.192 - i * 0.0014, "volume": 190_000 + (i % 4) * 35_000}
        for i in range(12)
    ]

    return {
        "mode": "offline-fixture",
        "generated_at": now.isoformat(),
        "solana_slot": 477_850_102,
        "markets": markets,
        "pools": pools,
        "hygiene_by_mint": hygiene,
        "featured": {
            "symbol": featured_symbol.upper(),
            "name": "Jupiter",
            "mint": FEATURED_SOLANA_MINTS.get(featured_symbol.upper(), FEATURED_SOLANA_MINTS["JUP"]),
            "price_usd": 0.1736,
            "reserve_usd": 3_070_000.0,
            "volume_24h_usd": 62_900_000.0,
            "fdv_usd": 1_190_000_000.0,
            "top_pool_name": "JUP / SOL",
            "ohlcv_1h": ohlcv,
        },
        "citations": [
            asdict(
                SourceCitation(
                    id="FX-01",
                    source="Offline Fixture",
                    endpoint="fixture://soltail-atlas/study",
                    http_status=200,
                    fetched_at=now.isoformat(),
                    sha256=hashlib.sha256(b"soltail-atlas-offline-fixture-v1").hexdigest(),
                    slot=477_850_102,
                )
            )
        ],
    }
