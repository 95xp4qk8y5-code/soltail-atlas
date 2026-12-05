from __future__ import annotations

from html import escape
from typing import Any

from .analytics import fmt_pct, fmt_usd

BG = "#0c111d"
CARD = "#131b2e"
BORDER = "#2a3954"
TEXT = "#f8fafc"
MUTED = "#94a3b8"
GOLD = "#f59e0b"
CYAN = "#38bdf8"
TEAL = "#2dd4bf"
CORAL = "#fb7185"
CG_LIME = "#a3e635"


def _svg_shell(width: int, height: int, title: str, subtitle: str, body: str, slot: int) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{escape(title)}">'
        f"<defs><style>"
        f".t{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;fill:{TEXT}}}"
        f".m{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;fill:{MUTED}}}"
        f".k{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:{TEXT}}}"
        f".cg{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;fill:{CG_LIME};font-weight:700}}"
        f"</style></defs>"
        f'<rect width="{width}" height="{height}" rx="16" fill="{BG}"/>'
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="15" fill="none" stroke="{BORDER}" stroke-width="1.5"/>'
        f'<rect x="24" y="22" width="6" height="36" rx="3" fill="{GOLD}"/>'
        f'<text x="42" y="42" class="t" font-size="20" font-weight="700">{escape(title)}</text>'
        f'<text x="42" y="61" class="m" font-size="12">{escape(subtitle)}</text>'
        f"{body}"
        f'<line x1="24" y1="{height - 38}" x2="{width - 24}" y2="{height - 38}" stroke="{BORDER}" stroke-width="1"/>'
        f'<text x="24" y="{height - 16}" class="m" font-size="11">SolTail Atlas Research  |  Solana Slot {slot}</text>'
        f'<text x="{width - 24}" y="{height - 16}" text-anchor="end" class="cg" font-size="11">Data by CoinGecko API</text>'
        f"</svg>"
    )


def render_sector_rotation_svg(study: dict[str, Any]) -> str:
    w, h = 760, 400
    sectors = study.get("sectors") or []
    sol = study.get("benchmark_sol") or {}
    sol_7d = float(sol.get("change_7d_pct") or 0.0)
    sol_24h = float(sol.get("change_24h_pct") or 0.0)

    vals = [abs(float(s.get("return_7d_pct") or 0.0)) for s in sectors] + [abs(sol_7d), 10.0]
    max_abs = max(vals) * 1.15
    zero_x = 420.0
    scale = 230.0 / max_abs

    rows_svg: list[str] = [
        f'<line x1="{zero_x:.1f}" y1="86" x2="{zero_x:.1f}" y2="338" stroke="#475569" stroke-dasharray="4 4" stroke-width="1.5"/>',
        f'<text x="{zero_x:.1f}" y="80" text-anchor="middle" class="m" font-size="11">0% (7d MCap-Weighted Return)</text>',
    ]

    # Plot SOL benchmark reference line
    sol_x = zero_x + sol_7d * scale
    rows_svg.append(
        f'<line x1="{sol_x:.1f}" y1="90" x2="{sol_x:.1f}" y2="336" stroke="{GOLD}" stroke-width="2"/>'
        f'<text x="{sol_x:.1f}" y="352" text-anchor="middle" class="k" font-size="11" fill="{GOLD}">SOL 7d: {fmt_pct(sol_7d)}</text>'
    )

    y = 104
    for sec in sectors[:4]:
        ret7 = float(sec.get("return_7d_pct") or 0.0)
        ret24 = float(sec.get("return_24h_pct") or 0.0)
        alpha7 = float(sec.get("alpha_vs_sol_7d_pct") or 0.0)
        bar_w = max(4.0, abs(ret7) * scale)
        bar_x = zero_x if ret7 >= 0 else zero_x - bar_w
        fill = TEAL if ret7 >= 0 else CORAL
        badge = sec.get("badge", "[OK]")
        rows_svg.append(
            f'<rect x="24" y="{y - 6}" width="712" height="50" rx="10" fill="{CARD}" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="38" y="{y + 16}" class="t" font-size="14" font-weight="700">{escape(sec["sector"])}</text>'
            f'<text x="38" y="{y + 34}" class="m" font-size="11">{badge} MCap {fmt_usd(sec["total_mcap_usd"])} | 24h {fmt_pct(ret24)}</text>'
            f'<rect x="{bar_x:.1f}" y="{y + 6}" width="{bar_w:.1f}" height="24" rx="6" fill="{fill}" opacity="0.88"/>'
            f'<text x="722" y="{y + 17}" text-anchor="end" class="k" font-size="13" font-weight="700">{fmt_pct(ret7)}</text>'
            f'<text x="722" y="{y + 34}" text-anchor="end" class="m" font-size="11">Alpha vs SOL: {fmt_pct(alpha7)}</text>'
        )
        y += 58

    return _svg_shell(
        w,
        h,
        "Solana Sector Narrative Rotation (7d & 24h)",
        f"Market-cap weighted sector performance vs SOL L1 benchmark (24h: {fmt_pct(sol_24h)}, 7d: {fmt_pct(sol_7d)})",
        "".join(rows_svg),
        int(study.get("solana_slot") or 0),
    )


def render_dex_liquidity_svg(study: dict[str, Any]) -> str:
    w, h = 760, 400
    venues = (study.get("dex_venues") or [])[:5]
    kpis = study.get("summary_kpis") or {}
    hhi = float(kpis.get("dex_hhi") or 0.0)
    hhi_label = str(kpis.get("dex_hhi_label") or "")
    hhi_badge = str(kpis.get("dex_hhi_badge") or "[OK]")

    max_share = max([float(v.get("liquidity_share_pct") or 0.0) for v in venues] + [10.0])
    parts: list[str] = [
        f'<rect x="520" y="24" width="216" height="36" rx="10" fill="{CARD}" stroke="{GOLD}" stroke-width="1.2"/>',
        f'<text x="628" y="47" text-anchor="middle" class="k" font-size="12">{escape(hhi_badge)} HHI: {hhi:.0f} ({escape(hhi_label[:12])})</text>',
    ]

    palette = [CYAN, TEAL, GOLD, "#a78bfa", CORAL]
    y = 92
    for idx, v in enumerate(venues):
        share = float(v.get("liquidity_share_pct") or 0.0)
        bar_w = max(8.0, (share / max_share) * 340.0)
        col = palette[idx % len(palette)]
        parts.append(
            f'<rect x="24" y="{y}" width="712" height="46" rx="10" fill="{CARD}" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="38" y="{y + 20}" class="k" font-size="14" font-weight="700">{escape(v["dex"][:16])}</text>'
            f'<text x="38" y="{y + 36}" class="m" font-size="11">{v["pool_count"]} pools | Vol {fmt_usd(v["volume_24h_usd"])}</text>'
            f'<rect x="210" y="{y + 11}" width="{bar_w:.1f}" height="22" rx="6" fill="{col}" opacity="0.88"/>'
            f'<text x="722" y="{y + 20}" text-anchor="end" class="k" font-size="13" font-weight="700">{share:.1f}% ({fmt_usd(v["reserve_usd"])})</text>'
            f'<text x="722" y="{y + 36}" text-anchor="end" class="m" font-size="11">Efficiency: {v["capital_efficiency_x"]:.2f}x Vol/Liq</text>'
        )
        y += 52

    return _svg_shell(
        w,
        h,
        "Solana DEX Venue Liquidity Share & Efficiency",
        f"Observed reserve distribution across {kpis.get('tracked_pools', 0)} pools ({fmt_usd(float(kpis.get('total_pool_liquidity_usd') or 0))} total reserves)",
        "".join(parts),
        int(study.get("solana_slot") or 0),
    )


def render_survival_funnel_svg(study: dict[str, Any]) -> str:
    w, h = 760, 400
    cohorts = study.get("survival_cohorts") or []
    hyg = study.get("hygiene") or {}

    parts: list[str] = [
        f'<rect x="470" y="24" width="266" height="36" rx="10" fill="{CARD}" stroke="{TEAL}" stroke-width="1.2"/>',
        f'<text x="603" y="47" text-anchor="middle" class="k" font-size="12">RPC Hygiene: {hyg.get("fully_clean_pct", 0):.1f}% ({hyg.get("fully_clean_count", 0)}/{hyg.get("audited_mints", 0)} Clean)</text>',
        f'<text x="230" y="88" class="m" font-size="11">Bars: &gt;=$10K (Cyan)  |  &gt;=$50K (Teal)  |  &gt;=$250K (Gold)</text>',
    ]

    y = 102
    for c in cohorts:
        p10 = float(c.get("survive_10k_pct") or 0.0)
        p50 = float(c.get("survive_50k_pct") or 0.0)
        p250 = float(c.get("survive_250k_pct") or 0.0)
        parts.append(
            f'<rect x="24" y="{y}" width="712" height="56" rx="10" fill="{CARD}" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="38" y="{y + 22}" class="t" font-size="14" font-weight="700">{escape(c["label"])}</text>'
            f'<text x="38" y="{y + 42}" class="m" font-size="11">n={c["pool_count"]} pools | Avg Liq {fmt_usd(float(c["avg_liquidity_usd"]))}</text>'
            f'<rect x="230" y="{y + 10}" width="340" height="8" rx="4" fill="#1e293b"/>'
            f'<rect x="230" y="{y + 10}" width="{max(3.0, p10 * 3.4):.1f}" height="8" rx="4" fill="{CYAN}"/>'
            f'<rect x="230" y="{y + 24}" width="340" height="8" rx="4" fill="#1e293b"/>'
            f'<rect x="230" y="{y + 24}" width="{max(3.0, p50 * 3.4):.1f}" height="8" rx="4" fill="{TEAL}"/>'
            f'<rect x="230" y="{y + 38}" width="340" height="8" rx="4" fill="#1e293b"/>'
            f'<rect x="230" y="{y + 38}" width="{max(3.0, p250 * 3.4):.1f}" height="8" rx="4" fill="{GOLD}"/>'
            f'<text x="722" y="{y + 20}" text-anchor="end" class="k" font-size="11">$10K: {p10:.0f}%  $50K: {p50:.0f}%</text>'
            f'<text x="722" y="{y + 40}" text-anchor="end" class="k" font-size="11" fill="{GOLD}">$250K+: {p250:.0f}%</text>'
        )
        y += 64

    return _svg_shell(
        w,
        h,
        "Solana Launchpad Liquidity Survival Funnel",
        "Share of live Solana pools sustaining >=$10K, >=$50K, and >=$250K real DEX reserves by pool age cohort",
        "".join(parts),
        int(study.get("solana_slot") or 0),
    )


def render_token_ohlcv_card_svg(study: dict[str, Any]) -> str:
    w, h = 760, 360
    feat = study.get("featured") or {}
    sym = str(feat.get("symbol") or "JUP")
    name = str(feat.get("name") or sym)
    price = float(feat.get("price_usd") or 0.0)
    liq = float(feat.get("reserve_usd") or 0.0)
    vol = float(feat.get("volume_24h_usd") or 0.0)
    candles = feat.get("ohlcv_1h") or []

    parts: list[str] = [
        f'<rect x="24" y="84" width="224" height="58" rx="10" fill="{CARD}" stroke="{BORDER}"/>',
        f'<text x="38" y="104" class="m" font-size="11">LIVE SPOT PRICE</text>',
        f'<text x="38" y="130" class="k" font-size="20" font-weight="700">{fmt_usd(price)}</text>',
        f'<rect x="268" y="84" width="224" height="58" rx="10" fill="{CARD}" stroke="{BORDER}"/>',
        f'<text x="282" y="104" class="m" font-size="11">SOLANA DEX LIQUIDITY</text>',
        f'<text x="282" y="130" class="k" font-size="20" font-weight="700">{fmt_usd(liq)}</text>',
        f'<rect x="512" y="84" width="224" height="58" rx="10" fill="{CARD}" stroke="{BORDER}"/>',
        f'<text x="526" y="104" class="m" font-size="11">24H VOLUME</text>',
        f'<text x="526" y="130" class="k" font-size="20" font-weight="700">{fmt_usd(vol)}</text>',
        f'<rect x="24" y="156" width="712" height="150" rx="12" fill="{CARD}" stroke="{BORDER}"/>',
    ]

    if len(candles) >= 2:
        closes = [float(c["close"]) for c in candles]
        lo, hi = min(closes), max(closes)
        span = (hi - lo) or 1e-9
        pts = []
        for i, val in enumerate(closes):
            px = 48.0 + (i / (len(closes) - 1)) * 664.0
            py = 286.0 - ((val - lo) / span) * 94.0
            pts.append((px, py))
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area = f"48.0,292.0 {poly} 712.0,292.0"
        parts.append(
            f'<polygon points="{area}" fill="{CYAN}" opacity="0.14"/>'
            f'<polyline fill="none" stroke="{CYAN}" stroke-width="2.8" points="{poly}"/>'
            f'<text x="44" y="178" class="k" font-size="11">1h OHLCV ({len(candles)} candles)  |  High {fmt_usd(hi)}  |  Low {fmt_usd(lo)}  |  Pool: {escape(str(feat.get("top_pool_name") or sym))}</text>'
        )
        for px, py in pts:
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{TEXT}" stroke="{CYAN}" stroke-width="1.5"/>')
    else:
        parts.append('<text x="380" y="236" text-anchor="middle" class="m" font-size="13">OHLCV candles loading...</text>')

    return _svg_shell(
        w,
        h,
        f"Embeddable Live Card: {name} ({sym})",
        f"Mint: {feat.get('mint', '')}  |  Drop-in SVG chart for blogs, Substack, Notion & GitHub",
        "".join(parts),
        int(study.get("solana_slot") or 0),
    )
