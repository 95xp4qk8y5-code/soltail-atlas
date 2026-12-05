from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AtlasConfig:
    coingecko_api_key: str = ""
    coingecko_api_tier: str = "public"
    solana_rpc_url: str = "https://api.mainnet-beta.solana.com"
    host: str = "127.0.0.1"
    port: int = 8787
    offline: bool = False

    @property
    def mode(self) -> str:
        if self.offline:
            return "offline-fixture"
        return "live-pro" if (self.coingecko_api_key and self.coingecko_api_tier == "pro") else "live-public"

    @property
    def core_base_url(self) -> str:
        if self.coingecko_api_key and self.coingecko_api_tier == "pro":
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    @property
    def onchain_base_url(self) -> str:
        if self.coingecko_api_key and self.coingecko_api_tier == "pro":
            return "https://pro-api.coingecko.com/api/v3/onchain"
        return "https://api.geckoterminal.com/api/v2"


SOLANA_SECTORS: dict[str, list[dict[str, str]]] = {
    "DeFi & DEX": [
        {"id": "jupiter-exchange-solana", "symbol": "JUP", "name": "Jupiter"},
        {"id": "raydium", "symbol": "RAY", "name": "Raydium"},
        {"id": "orca", "symbol": "ORCA", "name": "Orca"},
        {"id": "kamino", "symbol": "KMNO", "name": "Kamino"},
    ],
    "Meme & Culture": [
        {"id": "bonk", "symbol": "BONK", "name": "Bonk"},
        {"id": "dogwifcoin", "symbol": "WIF", "name": "dogwifhat"},
        {"id": "popcat", "symbol": "POPCAT", "name": "Popcat"},
        {"id": "cat-in-a-dogs-world", "symbol": "MEW", "name": "MEW"},
    ],
    "LST & Core Infra": [
        {"id": "jito-governance-token", "symbol": "JTO", "name": "Jito"},
        {"id": "jito-staked-sol", "symbol": "JitoSOL", "name": "Jito Staked SOL"},
        {"id": "pyth-network", "symbol": "PYTH", "name": "Pyth Network"},
        {"id": "wormhole", "symbol": "W", "name": "Wormhole"},
    ],
    "DePIN & AI": [
        {"id": "render-token", "symbol": "RENDER", "name": "Render"},
        {"id": "helium", "symbol": "HNT", "name": "Helium"},
        {"id": "io", "symbol": "IO", "name": "io.net"},
        {"id": "grass", "symbol": "GRASS", "name": "Grass"},
    ],
}

FEATURED_SOLANA_MINTS: dict[str, str] = {
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "RAY": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",
    "SOL": "So11111111111111111111111111111111111111112",
}


def load_dotenv(cwd: Path | None = None) -> None:
    env_file = (cwd or Path.cwd()) / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)


def load_config(offline: bool | None = None, host: str | None = None, port: int | None = None) -> AtlasConfig:
    load_dotenv()
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    tier = os.environ.get("COINGECKO_API_TIER", "").strip().lower()
    if tier not in {"public", "demo", "pro"}:
        tier = "pro" if key else "public"
    if not key:
        tier = "public"
    return AtlasConfig(
        coingecko_api_key=key,
        coingecko_api_tier=tier,
        solana_rpc_url=os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com").strip(),
        host=(host or os.environ.get("ATLAS_HOST", "127.0.0.1")).strip(),
        port=int(port if port is not None else os.environ.get("ATLAS_PORT", "8787")),
        offline=bool(offline if offline is not None else os.environ.get("ATLAS_OFFLINE") == "1"),
    )
