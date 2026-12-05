from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from . import COINGECKO_ATTRIBUTION
from .config import SOLANA_SECTORS


def fmt_usd(val: float) -> str:
    a = abs(val)
    if a >= 1e9:
        return f"${val / 1e9:.2f}B"
    if a >= 1e6:
        return f"${val / 1e6:.2f}M"
    if a >= 1e3:
        return f"${val / 1e3:.2f}K"
    if a >= 1:
        return f"${val:.2f}"
    if a >= 0.01:
        return f"${val:.4f}"
    if a == 0:
        return "$0.00"
    return f"${val:.6f}"


def fmt_pct(val: float) -> str:
    return f"{'+' if val > 0 else ''}{val:.2f}%"


def compute_hhi(shares_pct: list[float]) -> float:
    """Herfindahl-Hirschman Index on 0..10,000 scale (sum of squared % market shares)."""
    return round(sum(s * s for s in shares_pct), 1)


def classify_hhi(hhi: float) -> tuple[str, str]:
    if hhi >= 5000:
        return "HIGHLY CONCENTRATED", "[HIGH]"
    if hhi >= 2500:
        return "MODERATELY CONCENTRATED", "[WARN]"
    return "COMPETITIVE / DIVERSIFIED", "[OK]"


def build_research_study(inputs: dict[str, Any]) -> dict[str, Any]:
    """Transform raw CoinGecko + Solana RPC telemetry into original analytical insights."""
    now_dt = _parse_iso(inputs.get("generated_at")) or datetime.now(timezone.utc)
    markets_by_id = {m["id"]: m for m in inputs.get("markets") or [] if isinstance(m, dict) and m.get("id")}
    sol = markets_by_id.get("solana") or {}
    sol_24h = float(sol.get("price_change_percentage_24h") or 0.0)
    sol_7d = float(sol.get("price_change_percentage_7d_in_currency") or 0.0)
    sol_price = float(sol.get("current_price") or 0.0)

    # 1. Sector Narrative Rotation Matrix (Market-Cap Weighted)
    sectors: list[dict[str, Any]] = []
    for sector_name, tokens in SOLANA_SECTORS.items():
        total_mcap = 0.0
        total_vol = 0.0
        weighted_24h = 0.0
        weighted_7d = 0.0
        members: list[dict[str, Any]] = []
        for tk in tokens:
            m = markets_by_id.get(tk["id"])
            if not m:
                continue
            mcap = max(0.0, float(m.get("market_cap") or 0.0))
            vol = max(0.0, float(m.get("total_volume") or 0.0))
            c24 = float(m.get("price_change_percentage_24h") or 0.0)
            c7d = float(m.get("price_change_percentage_7d_in_currency") or 0.0)
            total_mcap += mcap
            total_vol += vol
            weighted_24h += c24 * mcap
            weighted_7d += c7d * mcap
            members.append(
                {
                    "symbol": tk["symbol"],
                    "name": tk["name"],
                    "price_usd": float(m.get("current_price") or 0.0),
                    "market_cap_usd": mcap,
                    "volume_24h_usd": vol,
                    "change_24h_pct": round(c24, 2),
                    "change_7d_pct": round(c7d, 2),
                }
            )
        ret_24h = (weighted_24h / total_mcap) if total_mcap > 0 else 0.0
        ret_7d = (weighted_7d / total_mcap) if total_mcap > 0 else 0.0
        alpha_24h = ret_24h - sol_24h
        alpha_7d = ret_7d - sol_7d
        velocity = (total_vol / total_mcap) if total_mcap > 0 else 0.0
        badge = "[OK]" if alpha_7d >= 2.0 else "[WARN]" if alpha_7d >= -2.0 else "[HIGH]"
        sectors.append(
            {
                "sector": sector_name,
                "token_count": len(members),
                "total_mcap_usd": round(total_mcap, 2),
                "total_volume_24h_usd": round(total_vol, 2),
                "return_24h_pct": round(ret_24h, 2),
                "return_7d_pct": round(ret_7d, 2),
                "alpha_vs_sol_24h_pct": round(alpha_24h, 2),
                "alpha_vs_sol_7d_pct": round(alpha_7d, 2),
                "volume_mcap_velocity": round(velocity, 4),
                "badge": badge,
                "members": sorted(members, key=lambda x: x["market_cap_usd"], reverse=True),
            }
        )

    sectors.sort(key=lambda x: x["alpha_vs_sol_7d_pct"], reverse=True)
    leading_sector = sectors[0] if sectors else None
    lagging_sector = sectors[-1] if sectors else None

    # 2. DEX Venue Liquidity Structure & HHI Concentration
    pools = inputs.get("pools") or []
    by_dex: dict[str, dict[str, Any]] = {}
    total_reserve = sum(max(0.0, float(p.get("reserve_usd") or 0.0)) for p in pools)
    total_vol_pools = sum(max(0.0, float(p.get("volume_24h_usd") or 0.0)) for p in pools)

    for p in pools:
        dex = str(p.get("dex") or "other")
        slot = by_dex.setdefault(
            dex,
            {"dex": dex, "pool_count": 0, "reserve_usd": 0.0, "volume_24h_usd": 0.0, "buys_24h": 0, "sells_24h": 0},
        )
        slot["pool_count"] += 1
        slot["reserve_usd"] += max(0.0, float(p.get("reserve_usd") or 0.0))
        slot["volume_24h_usd"] += max(0.0, float(p.get("volume_24h_usd") or 0.0))
        slot["buys_24h"] += int(p.get("buys_24h") or 0)
        slot["sells_24h"] += int(p.get("sells_24h") or 0)

    dex_venues: list[dict[str, Any]] = []
    for d in by_dex.values():
        liq_share = (d["reserve_usd"] / total_reserve * 100.0) if total_reserve > 0 else 0.0
        vol_share = (d["volume_24h_usd"] / total_vol_pools * 100.0) if total_vol_pools > 0 else 0.0
        efficiency = (d["volume_24h_usd"] / d["reserve_usd"]) if d["reserve_usd"] > 0 else 0.0
        dex_venues.append(
            {
                **d,
                "reserve_usd": round(d["reserve_usd"], 2),
                "volume_24h_usd": round(d["volume_24h_usd"], 2),
                "liquidity_share_pct": round(liq_share, 2),
                "volume_share_pct": round(vol_share, 2),
                "capital_efficiency_x": round(efficiency, 2),
            }
        )
    dex_venues.sort(key=lambda x: x["reserve_usd"], reverse=True)
    hhi = compute_hhi([v["liquidity_share_pct"] for v in dex_venues])
    hhi_label, hhi_badge = classify_hhi(hhi)

    # 3. Launchpad & Pool Age Cohort Survival Funnel
    bucket_defs = [
        ("fresh_lt_6h", "< 6h Fresh Launches"),
        ("day1_6h_24h", "6h - 24h Day-1"),
        ("week1_1d_7d", "1d - 7d Week-1"),
        ("established_gt_7d", "> 7d Established"),
    ]
    buckets: dict[str, list[dict[str, Any]]] = {k: [] for k, _ in bucket_defs}
    for p in pools:
        created = _parse_iso(p.get("created_at"))
        age_hours = max(0.0, (now_dt - created).total_seconds() / 3600.0) if created else 999.0
        if age_hours < 6:
            buckets["fresh_lt_6h"].append(p)
        elif age_hours < 24:
            buckets["day1_6h_24h"].append(p)
        elif age_hours < 168:
            buckets["week1_1d_7d"].append(p)
        else:
            buckets["established_gt_7d"].append(p)

    cohorts: list[dict[str, Any]] = []
    for key, label in bucket_defs:
        items = buckets[key]
        n = len(items)
        s10k = sum(1 for x in items if x["reserve_usd"] >= 10_000)
        s50k = sum(1 for x in items if x["reserve_usd"] >= 50_000)
        s250k = sum(1 for x in items if x["reserve_usd"] >= 250_000)
        avg_liq = (sum(x["reserve_usd"] for x in items) / n) if n else 0.0
        cohorts.append(
            {
                "key": key,
                "label": label,
                "pool_count": n,
                "survive_10k_count": s10k,
                "survive_50k_count": s50k,
                "survive_250k_count": s250k,
                "survive_10k_pct": round((s10k / n * 100.0) if n else 0.0, 1),
                "survive_50k_pct": round((s50k / n * 100.0) if n else 0.0, 1),
                "survive_250k_pct": round((s250k / n * 100.0) if n else 0.0, 1),
                "avg_liquidity_usd": round(avg_liq, 2),
            }
        )

    # 4. Solana RPC On-Chain Hygiene Audit Rate
    hygiene_map = inputs.get("hygiene_by_mint") or {}
    audited_count = len(hygiene_map)
    mint_revoked = sum(1 for h in hygiene_map.values() if h.get("mint_authority_revoked"))
    freeze_revoked = sum(1 for h in hygiene_map.values() if h.get("freeze_authority_revoked"))
    both_clean = sum(
        1 for h in hygiene_map.values() if h.get("mint_authority_revoked") and h.get("freeze_authority_revoked")
    )
    token2022_count = sum(1 for h in hygiene_map.values() if h.get("program") == "Token-2022")
    hygiene = {
        "audited_mints": audited_count,
        "mint_revoked_count": mint_revoked,
        "freeze_revoked_count": freeze_revoked,
        "fully_clean_count": both_clean,
        "fully_clean_pct": round((both_clean / audited_count * 100.0) if audited_count else 0.0, 1),
        "token_2022_count": token2022_count,
        "solana_slot": inputs.get("solana_slot", 0),
    }

    # 5. Synthesize 5 Editorial Data-Story Insights (The Bar Is Insight!)
    insights: list[dict[str, str]] = []
    if leading_sector and lagging_sector:
        insights.append(
            {
                "badge": leading_sector["badge"],
                "headline": f"Narrative Leader: {leading_sector['sector']} outperforms SOL by {fmt_pct(leading_sector['alpha_vs_sol_7d_pct'])} (7d)",
                "body": (
                    f"Capital-weighted 7d return for {leading_sector['sector']} is {fmt_pct(leading_sector['return_7d_pct'])} "
                    f"vs SOL's {fmt_pct(sol_7d)}, while {lagging_sector['sector']} lags at {fmt_pct(lagging_sector['return_7d_pct'])} "
                    f"(spread {fmt_pct(leading_sector['return_7d_pct'] - lagging_sector['return_7d_pct'])})."
                ),
            }
        )

    if dex_venues:
        top_dex = dex_venues[0]
        most_eff = max([v for v in dex_venues if v["reserve_usd"] >= 50_000] or dex_venues, key=lambda x: x["capital_efficiency_x"])
        insights.append(
            {
                "badge": hhi_badge,
                "headline": f"DEX Liquidity Structure: HHI = {hhi:.0f} ({hhi_label})",
                "body": (
                    f"{top_dex['dex']} commands {top_dex['liquidity_share_pct']:.1f}% ({fmt_usd(top_dex['reserve_usd'])}) "
                    f"of observed Solana pool reserves across {len(pools)} tracked pools, while {most_eff['dex']} leads capital efficiency "
                    f"at {most_eff['capital_efficiency_x']:.2f}x 24h volume/liquidity turnover."
                ),
            }
        )

    fresh = next((c for c in cohorts if c["key"] == "fresh_lt_6h"), None)
    est = next((c for c in cohorts if c["key"] == "established_gt_7d"), None)
    if fresh and est:
        insights.append(
            {
                "badge": "[WARN]" if fresh["survive_50k_pct"] < 50 else "[OK]",
                "headline": f"Launchpad Survival Cliff: {fresh['survive_50k_pct']:.1f}% of <6h launches reach $50K liquidity vs {est['survive_50k_pct']:.1f}% of >7d pools",
                "body": (
                    f"Fresh Solana launches (<6h, n={fresh['pool_count']}) average {fmt_usd(fresh['avg_liquidity_usd'])} in pool reserves "
                    f"compared to {fmt_usd(est['avg_liquidity_usd'])} for established >7d pools (n={est['pool_count']})."
                ),
            }
        )

    insights.append(
        {
            "badge": "[OK]" if hygiene["fully_clean_pct"] >= 75 else "[WARN]",
            "headline": f"On-Chain Authority Hygiene: {hygiene['fully_clean_pct']:.1f}% ({both_clean}/{audited_count}) have both Mint & Freeze revoked",
            "body": (
                f"Direct Solana Mainnet RPC batch verification at slot {hygiene['solana_slot']} confirmed "
                f"{mint_revoked}/{audited_count} revoked mint authorities, {freeze_revoked}/{audited_count} revoked freeze authorities, "
                f"and {token2022_count} Token-2022 mints."
            ),
        }
    )

    study = {
        "product": "SolTail Atlas",
        "version": "1.0.0",
        "mode": inputs.get("mode", "live-public"),
        "generated_at": now_dt.isoformat(),
        "attribution": COINGECKO_ATTRIBUTION,
        "solana_slot": hygiene["solana_slot"],
        "benchmark_sol": {
            "price_usd": sol_price,
            "change_24h_pct": round(sol_24h, 2),
            "change_7d_pct": round(sol_7d, 2),
        },
        "summary_kpis": {
            "tracked_pools": len(pools),
            "total_pool_liquidity_usd": round(total_reserve, 2),
            "total_pool_volume_24h_usd": round(total_vol_pools, 2),
            "dex_hhi": hhi,
            "dex_hhi_label": hhi_label,
            "dex_hhi_badge": hhi_badge,
            "leading_sector": leading_sector["sector"] if leading_sector else "N/A",
            "hygiene_clean_pct": hygiene["fully_clean_pct"],
        },
        "sectors": sectors,
        "dex_venues": dex_venues,
        "survival_cohorts": cohorts,
        "hygiene": hygiene,
        "featured": inputs.get("featured") or {},
        "insights": insights,
        "citations": inputs.get("citations") or [],
    }
    digest = hashlib.sha256(json.dumps(study, sort_keys=True).encode("utf-8")).hexdigest()
    study["dataset_sha256"] = digest
    return study


def _parse_iso(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        s = raw.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None
