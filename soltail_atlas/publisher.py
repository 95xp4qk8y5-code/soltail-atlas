from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

from . import COINGECKO_ATTRIBUTION
from .analytics import fmt_pct, fmt_usd
from .charts import (
    render_dex_liquidity_svg,
    render_sector_rotation_svg,
    render_survival_funnel_svg,
    render_token_ohlcv_card_svg,
)


def compose_markdown_story(study: dict[str, Any]) -> str:
    kpis = study["summary_kpis"]
    sol = study["benchmark_sol"]
    hyg = study["hygiene"]
    lines = [
        "# SolTail Atlas — Solana Long-Tail Liquidity, Survival & Narrative Rotation Brief",
        "",
        f"> **Edition**: `{study['generated_at']}` | **Solana Slot**: `{study['solana_slot']}` | **Dataset SHA-256**: `{study['dataset_sha256'][:16]}...`  ",
        f"> **{COINGECKO_ATTRIBUTION}**",
        "",
        "## Executive Takeaways",
        "",
    ]
    for ins in study["insights"]:
        lines.append(f"- **{ins['badge']} {ins['headline']}** — {ins['body']}")

    lines.extend(
        [
            "",
            "## 1. Sector Narrative Rotation vs SOL Benchmark",
            "",
            f"SOL benchmark: **{fmt_usd(sol['price_usd'])}** (24h: **{fmt_pct(sol['change_24h_pct'])}**, 7d: **{fmt_pct(sol['change_7d_pct'])}**).",
            "",
            "| Sector | Status | Total MCap | 24h Weighted | 7d Weighted | 7d Alpha vs SOL | Vol/MCap Velocity |",
            "| :--- | :---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for s in study["sectors"]:
        lines.append(
            f"| {s['sector']} | `{s['badge']}` | {fmt_usd(s['total_mcap_usd'])} | {fmt_pct(s['return_24h_pct'])} "
            f"| {fmt_pct(s['return_7d_pct'])} | {fmt_pct(s['alpha_vs_sol_7d_pct'])} | {s['volume_mcap_velocity']:.3f}x |"
        )

    lines.extend(
        [
            "",
            "## 2. DEX Venue Liquidity Structure & Concentration",
            "",
            f"Observed reserves across **{kpis['tracked_pools']}** Solana pools total **{fmt_usd(kpis['total_pool_liquidity_usd'])}** "
            f"(24h volume **{fmt_usd(kpis['total_pool_volume_24h_usd'])}**). Liquidity concentration **HHI = {kpis['dex_hhi']:.0f}** (`{kpis['dex_hhi_badge']} {kpis['dex_hhi_label']}`).",
            "",
            "| DEX Venue | Pools | Reserves | Liq Share | 24h Volume | Capital Efficiency |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for v in study["dex_venues"][:8]:
        lines.append(
            f"| `{v['dex']}` | {v['pool_count']} | {fmt_usd(v['reserve_usd'])} | {v['liquidity_share_pct']:.1f}% "
            f"| {fmt_usd(v['volume_24h_usd'])} | {v['capital_efficiency_x']:.2f}x |"
        )

    lines.extend(
        [
            "",
            "## 3. Launchpad Survival Cohorts & Solana RPC Hygiene",
            "",
            f"Direct Solana Mainnet RPC verification at slot `{hyg['solana_slot']}` audited **{hyg['audited_mints']}** pool base mints: "
            f"**{hyg['fully_clean_pct']:.1f}%** ({hyg['fully_clean_count']}/{hyg['audited_mints']}) have both Mint and Freeze authorities revoked.",
            "",
            "| Age Cohort | Pools | Avg Liquidity | >=$10K Survival | >=$50K Survival | >=$250K Survival |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for c in study["survival_cohorts"]:
        lines.append(
            f"| {c['label']} | {c['pool_count']} | {fmt_usd(c['avg_liquidity_usd'])} "
            f"| {c['survive_10k_pct']:.1f}% | {c['survive_50k_pct']:.1f}% | {c['survive_250k_pct']:.1f}% |"
        )

    lines.extend(
        [
            "",
            "---",
            f"*{COINGECKO_ATTRIBUTION} · Verified against Solana Mainnet RPC slot `{study['solana_slot']}`.*",
        ]
    )
    return "\n".join(lines) + "\n"


def compose_x_thread(study: dict[str, Any]) -> list[str]:
    kpis = study["summary_kpis"]
    sol = study["benchmark_sol"]
    hyg = study["hygiene"]
    sectors = study["sectors"]
    top_sec = sectors[0] if sectors else {"sector": "N/A", "return_7d_pct": 0.0, "alpha_vs_sol_7d_pct": 0.0}
    lag_sec = sectors[-1] if sectors else {"sector": "N/A", "return_7d_pct": 0.0}
    top_dex = study["dex_venues"][0] if study["dex_venues"] else {"dex": "N/A", "liquidity_share_pct": 0.0, "reserve_usd": 0.0}
    fresh = next((c for c in study["survival_cohorts"] if c["key"] == "fresh_lt_6h"), {"survive_50k_pct": 0.0, "pool_count": 0})
    est = next((c for c in study["survival_cohorts"] if c["key"] == "established_gt_7d"), {"survive_50k_pct": 0.0, "pool_count": 0})

    posts = [
        (
            f"1/ Solana Long-Tail Research Brief (Slot {study['solana_slot']}):\n"
            f"Tracked {kpis['tracked_pools']} pools ({fmt_usd(kpis['total_pool_liquidity_usd'])} reserves, "
            f"{fmt_usd(kpis['total_pool_volume_24h_usd'])} 24h vol).\n"
            f"SOL: {fmt_usd(sol['price_usd'])} ({fmt_pct(sol['change_24h_pct'])} 24h).\n"
            f"Data by @coingecko_api"
        ),
        (
            f"2/ Narrative Rotation (7d MCap-weighted):\n"
            f"Leader: {top_sec['sector']} ({fmt_pct(top_sec['return_7d_pct'])}, alpha {fmt_pct(top_sec['alpha_vs_sol_7d_pct'])} vs SOL).\n"
            f"Laggard: {lag_sec['sector']} ({fmt_pct(lag_sec['return_7d_pct'])}).\n"
            f"[Attach sector-rotation.svg]"
        ),
        (
            f"3/ DEX Liquidity Structure:\n"
            f"Concentration HHI = {kpis['dex_hhi']:.0f} ({kpis['dex_hhi_label']}).\n"
            f"Top venue: {top_dex['dex']} holds {top_dex['liquidity_share_pct']:.1f}% ({fmt_usd(top_dex['reserve_usd'])}) of observed reserves.\n"
            f"[Attach dex-liquidity-hhi.svg]"
        ),
        (
            f"4/ Launchpad Survival Cliff:\n"
            f"Fresh <6h pools (n={fresh['pool_count']}): only {fresh['survive_50k_pct']:.1f}% hold >=$50K liquidity.\n"
            f"Established >7d pools (n={est['pool_count']}): {est['survive_50k_pct']:.1f}% hold >=$50K.\n"
            f"[Attach launchpad-survival.svg]"
        ),
        (
            f"5/ Solana On-Chain Hygiene Audit:\n"
            f"Batch-checked {hyg['audited_mints']} pool mints directly on Solana RPC: "
            f"{hyg['fully_clean_pct']:.1f}% ({hyg['fully_clean_count']}/{hyg['audited_mints']}) revoked BOTH Mint & Freeze authorities. "
            f"Token-2022 share: {hyg['token_2022_count']}."
        ),
        (
            f"6/ All 4 charts are open-source live SVG embeds generated by SolTail Atlas (dataset SHA-256: {study['dataset_sha256'][:12]}).\n"
            f"Data by CoinGecko API (coingecko.com/en/api)."
        ),
    ]
    return [p[:279] for p in posts]


def render_newsletter_html(study: dict[str, Any]) -> str:
    svg_sector = render_sector_rotation_svg(study)
    svg_dex = render_dex_liquidity_svg(study)
    svg_surv = render_survival_funnel_svg(study)
    svg_feat = render_token_ohlcv_card_svg(study)

    insights_html = "".join(
        f'<div class="insight"><span class="tag">{escape(ins["badge"])}</span>'
        f'<div><strong>{escape(ins["headline"])}</strong><p>{escape(ins["body"])}</p></div></div>'
        for ins in study["insights"]
    )
    kpis = study["summary_kpis"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>SolTail Atlas Research Edition — Solana Long-Tail Insights</title>
<style>
  body {{ margin:0; background:#090d16; color:#f1f5f9; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; line-height:1.6; }}
  .wrap {{ max-width:860px; margin:0 auto; padding:32px 20px 64px; }}
  .mast {{ border-bottom:2px solid #f59e0b; padding-bottom:16px; margin-bottom:24px; }}
  .mast h1 {{ margin:0; font-size:28px; letter-spacing:-0.02em; }}
  .meta {{ font-size:13px; color:#94a3b8; margin-top:6px; font-family:ui-monospace,monospace; }}
  .cg {{ color:#a3e635; font-weight:700; text-decoration:none; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:20px 0 28px; }}
  .kpi {{ background:#111827; border:1px solid #26344d; border-radius:12px; padding:14px; }}
  .kpi .k {{ font-size:11px; color:#94a3b8; text-transform:uppercase; }}
  .kpi .v {{ font-size:22px; font-weight:800; font-family:ui-monospace,monospace; margin-top:4px; }}
  .insight {{ display:flex; gap:12px; background:#111827; border:1px solid #26344d; border-radius:12px; padding:14px; margin-bottom:10px; }}
  .tag {{ font-family:ui-monospace,monospace; font-size:12px; font-weight:700; padding:3px 8px; border-radius:6px; background:#1e293b; color:#fde68a; height:fit-content; }}
  .insight p {{ margin:4px 0 0; color:#cbd5e1; font-size:14px; }}
  .chart {{ margin:24px 0; }}
  .chart svg {{ width:100%; height:auto; display:block; }}
  footer {{ margin-top:36px; padding-top:16px; border-top:1px solid #26344d; font-size:12px; color:#94a3b8; text-align:center; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="mast">
    <h1>SolTail Atlas — Solana Long-Tail Research Dispatch</h1>
    <div class="meta">Generated {escape(study['generated_at'])} · Solana Slot {study['solana_slot']} · SHA-256 {study['dataset_sha256'][:16]} · <a class="cg" href="https://www.coingecko.com/en/api">Data by CoinGecko API</a></div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="k">Tracked Pools</div><div class="v">{kpis['tracked_pools']}</div></div>
    <div class="kpi"><div class="k">Total Reserves</div><div class="v">{fmt_usd(kpis['total_pool_liquidity_usd'])}</div></div>
    <div class="kpi"><div class="k">DEX HHI Index</div><div class="v">{kpis['dex_hhi']:.0f}</div></div>
    <div class="kpi"><div class="k">RPC Clean Mint/Freeze</div><div class="v">{kpis['hygiene_clean_pct']:.1f}%</div></div>
  </div>
  <h2>Key Research Findings</h2>
  {insights_html}
  <div class="chart">{svg_sector}</div>
  <div class="chart">{svg_dex}</div>
  <div class="chart">{svg_surv}</div>
  <div class="chart">{svg_feat}</div>
  <footer>SolTail Atlas Open-Source Research Studio · <a class="cg" href="https://www.coingecko.com/en/api">Data by CoinGecko API</a></footer>
</div>
</body>
</html>
"""


def publish_edition(study: dict[str, Any], out_dir: Path) -> dict[str, str]:
    """Write a complete self-contained publication bundle (HTML newsletter, Markdown, X thread, 4 SVGs, JSON)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = out_dir / "charts"
    charts_dir.mkdir(exist_ok=True)

    files = {
        "newsletter_html": out_dir / "newsletter.html",
        "article_md": out_dir / "article.md",
        "x_thread_txt": out_dir / "x_thread.txt",
        "data_json": out_dir / "data.json",
        "svg_sector": charts_dir / "sector-rotation.svg",
        "svg_dex": charts_dir / "dex-liquidity-hhi.svg",
        "svg_survival": charts_dir / "launchpad-survival.svg",
        "svg_featured": charts_dir / "token-ohlcv-card.svg",
    }

    files["newsletter_html"].write_text(render_newsletter_html(study), encoding="utf-8")
    files["article_md"].write_text(compose_markdown_story(study), encoding="utf-8")
    files["x_thread_txt"].write_text("\n\n---\n\n".join(compose_x_thread(study)) + "\n", encoding="utf-8")
    files["data_json"].write_text(json.dumps(study, indent=2), encoding="utf-8")
    files["svg_sector"].write_text(render_sector_rotation_svg(study), encoding="utf-8")
    files["svg_dex"].write_text(render_dex_liquidity_svg(study), encoding="utf-8")
    files["svg_survival"].write_text(render_survival_funnel_svg(study), encoding="utf-8")
    files["svg_featured"].write_text(render_token_ohlcv_card_svg(study), encoding="utf-8")

    return {k: str(v) for k, v in files.items()}
