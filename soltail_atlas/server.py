from __future__ import annotations

import json
import urllib.parse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import COINGECKO_ATTRIBUTION
from .analytics import build_research_study, fmt_pct, fmt_usd
from .charts import (
    render_dex_liquidity_svg,
    render_sector_rotation_svg,
    render_survival_funnel_svg,
    render_token_ohlcv_card_svg,
)
from .config import AtlasConfig
from .providers import AtlasDataProvider
from .publisher import compose_markdown_story, compose_x_thread, render_newsletter_html


def render_studio_html(study: dict[str, Any], base_url: str) -> str:
    kpis = study["summary_kpis"]
    sol = study["benchmark_sol"]
    hyg = study["hygiene"]
    insights_html = "".join(
        f'<article class="insight"><span class="badge badge-{ins["badge"].strip("[]")}">{escape(ins["badge"])}</span>'
        f'<div><h3>{escape(ins["headline"])}</h3><p>{escape(ins["body"])}</p></div></article>'
        for ins in study["insights"]
    )
    x_posts = "\n\n---\n\n".join(compose_x_thread(study))
    md_story = compose_markdown_story(study)

    embed_cards = [
        ("sector-rotation", "Sector Narrative Rotation (7d & 24h vs SOL)"),
        ("dex-liquidity", "Solana DEX Liquidity Share & HHI"),
        ("survival-funnel", "Launchpad Liquidity Survival Funnel"),
        ("token-card", f"Embeddable Token OHLCV Card ({study.get('featured', {}).get('symbol', 'JUP')})"),
    ]
    charts_html = []
    for slug, title in embed_cards:
        img_url = f"{base_url}/embed/{slug}.svg"
        iframe_snippet = f'<iframe src="{base_url}/embed/card?chart={slug}" width="780" height="430" frameborder="0"></iframe>'
        md_snippet = f"![{title} — Data by CoinGecko API]({img_url})"
        charts_html.append(
            f'<div class="chart-card">'
            f'<div class="chart-head"><h3>{escape(title)}</h3>'
            f'<div class="embed-actions">'
            f'<button onclick="copyText(this, {json.dumps(md_snippet)})">Copy Markdown Embed</button>'
            f'<button onclick="copyText(this, {json.dumps(iframe_snippet)})">Copy &lt;iframe&gt;</button>'
            f'<a href="/embed/{slug}.svg" target="_blank">Open SVG</a>'
            f"</div></div>"
            f'<img src="/embed/{slug}.svg" alt="{escape(title)}" loading="lazy" />'
            f"</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>SolTail Atlas — Solana Long-Tail Research Studio | Data by CoinGecko API</title>
<style>
  :root {{
    --bg:#090d16; --card:#111827; --card2:#0d1424; --border:#26344d; --text:#f8fafc; --muted:#94a3b8;
    --gold:#f59e0b; --cyan:#38bdf8; --teal:#2dd4bf; --cg:#a3e635;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; line-height:1.55; }}
  .shell {{ max-width:1240px; margin:0 auto; padding:22px 20px 60px; }}
  header {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:14px; border-bottom:2px solid var(--gold); padding-bottom:16px; margin-bottom:20px; }}
  .title h1 {{ margin:0; font-size:26px; letter-spacing:-0.02em; }}
  .title p {{ margin:4px 0 0; color:var(--muted); font-size:13px; }}
  .pills {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  .pill {{ font-size:12px; font-weight:700; padding:5px 12px; border-radius:999px; border:1px solid var(--border); background:var(--card); color:var(--text); text-decoration:none; font-family:ui-monospace,monospace; }}
  .pill.cg {{ border-color:#84cc16; background:rgba(132,204,22,.14); color:var(--cg); }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-bottom:22px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:14px 16px; }}
  .kpi .k {{ font-size:11px; text-transform:uppercase; color:var(--muted); letter-spacing:.05em; }}
  .kpi .v {{ font-size:23px; font-weight:800; font-family:ui-monospace,monospace; margin-top:4px; }}
  .kpi .s {{ font-size:12px; color:var(--cyan); margin-top:3px; font-family:ui-monospace,monospace; }}
  .insights {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:12px; margin-bottom:26px; }}
  .insight {{ display:flex; gap:12px; background:var(--card); border:1px solid var(--border); border-radius:14px; padding:15px; }}
  .insight h3 {{ margin:0; font-size:14px; }}
  .insight p {{ margin:5px 0 0; font-size:13px; color:#cbd5e1; }}
  .badge {{ font-family:ui-monospace,monospace; font-size:11px; font-weight:800; padding:3px 8px; border-radius:7px; height:fit-content; white-space:nowrap; }}
  .badge-OK {{ background:rgba(16,185,129,.18); color:#6ee7b7; border:1px solid rgba(52,211,153,.5); }}
  .badge-WARN {{ background:rgba(245,158,11,.18); color:#fde68a; border:1px solid rgba(251,191,36,.5); }}
  .badge-HIGH {{ background:rgba(249,115,22,.18); color:#fdba74; border:1px solid rgba(251,146,60,.5); }}
  .charts-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(520px,1fr)); gap:16px; margin-bottom:28px; }}
  @media (max-width:600px) {{ .charts-grid {{ grid-template-columns:1fr; }} }}
  .chart-card {{ background:var(--card); border:1px solid var(--border); border-radius:16px; padding:14px; }}
  .chart-head {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; }}
  .chart-head h3 {{ margin:0; font-size:14px; color:#e2e8f0; }}
  .embed-actions {{ display:flex; gap:6px; flex-wrap:wrap; }}
  button, .embed-actions a {{ background:var(--card2); border:1px solid var(--border); color:var(--text); padding:5px 10px; border-radius:8px; font-size:11px; font-weight:600; cursor:pointer; text-decoration:none; }}
  button:hover, .embed-actions a:hover {{ border-color:var(--gold); color:var(--gold); }}
  .chart-card img {{ width:100%; height:auto; display:block; border-radius:10px; }}
  .pub-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  @media (max-width:900px) {{ .pub-grid {{ grid-template-columns:1fr; }} }}
  .pub-box {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:16px; }}
  pre {{ background:#060a12; border:1px solid var(--border); border-radius:10px; padding:12px; font-family:ui-monospace,monospace; font-size:12px; color:#cbd5e1; white-space:pre-wrap; max-height:360px; overflow:auto; }}
  footer {{ margin-top:34px; text-align:center; font-size:12px; color:var(--muted); }}
  footer a {{ color:var(--cg); font-weight:700; text-decoration:none; }}
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="title">
      <h1>SolTail Atlas — Solana Long-Tail Research Studio</h1>
      <p>Launchpad Survival Cohorts · DEX Liquidity HHI · Sector Narrative Rotation · Drop-In Live SVG Embeds</p>
    </div>
    <div class="pills">
      <span class="pill">Solana Slot {study['solana_slot']}</span>
      <span class="pill">Mode: {escape(study['mode'])}</span>
      <a class="pill" href="/api/newsletter" target="_blank">Open HTML Newsletter</a>
      <a class="pill cg" href="https://www.coingecko.com/en/api" target="_blank" rel="noopener">Data by CoinGecko API</a>
    </div>
  </header>

  <section class="kpis">
    <div class="kpi"><div class="k">SOL Benchmark</div><div class="v">{fmt_usd(sol['price_usd'])}</div><div class="s">24h {fmt_pct(sol['change_24h_pct'])} | 7d {fmt_pct(sol['change_7d_pct'])}</div></div>
    <div class="kpi"><div class="k">Leading Sector</div><div class="v" style="font-size:18px">{escape(kpis['leading_sector'])}</div><div class="s">7d Alpha Leader</div></div>
    <div class="kpi"><div class="k">DEX Liquidity HHI</div><div class="v">{kpis['dex_hhi']:.0f}</div><div class="s">{escape(kpis['dex_hhi_badge'])} {escape(kpis['dex_hhi_label'])}</div></div>
    <div class="kpi"><div class="k">Tracked Pool Reserves</div><div class="v">{fmt_usd(kpis['total_pool_liquidity_usd'])}</div><div class="s">{kpis['tracked_pools']} Live Pools</div></div>
    <div class="kpi"><div class="k">RPC Authority Hygiene</div><div class="v">{hyg['fully_clean_pct']:.1f}%</div><div class="s">{hyg['fully_clean_count']}/{hyg['audited_mints']} Mint+Freeze Revoked</div></div>
  </section>

  <section class="insights">{insights_html}</section>
  <section class="charts-grid">{"".join(charts_html)}</section>

  <section class="pub-grid">
    <div class="pub-box">
      <div class="chart-head"><h3>Auto-Generated X Data Story Thread (6 Posts)</h3><button onclick="copyText(this, document.getElementById('x-pre').textContent)">Copy Thread</button></div>
      <pre id="x-pre">{escape(x_posts)}</pre>
    </div>
    <div class="pub-box">
      <div class="chart-head"><h3>Substack / Mirror Markdown Dispatch</h3><button onclick="copyText(this, document.getElementById('md-pre').textContent)">Copy Markdown</button></div>
      <pre id="md-pre">{escape(md_story)}</pre>
    </div>
  </section>

  <footer>SolTail Atlas · Superteam Earn × CoinGecko Long Tail Hackathon (Analytics, Data &amp; Media) · <a href="https://www.coingecko.com/en/api" target="_blank" rel="noopener">Data by CoinGecko API</a></footer>
</div>
<script>
function copyText(btn, text) {{
  navigator.clipboard.writeText(text).then(() => {{
    const orig = btn.textContent;
    btn.textContent = 'Copied!';
    setTimeout(() => btn.textContent = orig, 1400);
  }});
}}
</script>
</body>
</html>
"""


def create_atlas_server(config: AtlasConfig) -> ThreadingHTTPServer:
    provider = AtlasDataProvider(config)

    def get_study(token: str = "JUP") -> dict[str, Any]:
        return build_research_study(provider.fetch_study_inputs(featured_symbol=token))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send(self, status: int, content_type: str, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("X-Data-Attribution", COINGECKO_ATTRIBUTION)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:  # noqa: N802
            try:
                parsed = urllib.parse.urlsplit(self.path)
                qs = urllib.parse.parse_qs(parsed.query)
                token = (qs.get("token") or ["JUP"])[0]
                host_hdr = self.headers.get("Host") or f"{config.host}:{config.port}"
                base_url = f"http://{host_hdr}"

                if parsed.path == "/api/health":
                    body = json.dumps({"ok": True, "product": "SolTail Atlas", "mode": config.mode, "attribution": COINGECKO_ATTRIBUTION}).encode()
                    self._send(200, "application/json; charset=utf-8", body)
                    return

                if parsed.path == "/":
                    study = get_study(token)
                    self._send(200, "text/html; charset=utf-8", render_studio_html(study, base_url).encode("utf-8"))
                    return

                if parsed.path == "/api/study":
                    study = get_study(token)
                    self._send(200, "application/json; charset=utf-8", json.dumps(study, indent=2).encode("utf-8"))
                    return

                if parsed.path == "/api/newsletter":
                    study = get_study(token)
                    self._send(200, "text/html; charset=utf-8", render_newsletter_html(study).encode("utf-8"))
                    return

                if parsed.path == "/api/x-thread":
                    study = get_study(token)
                    self._send(200, "application/json; charset=utf-8", json.dumps({"posts": compose_x_thread(study), "attribution": COINGECKO_ATTRIBUTION}, indent=2).encode("utf-8"))
                    return

                svg_map = {
                    "/embed/sector-rotation.svg": render_sector_rotation_svg,
                    "/embed/dex-liquidity.svg": render_dex_liquidity_svg,
                    "/embed/survival-funnel.svg": render_survival_funnel_svg,
                    "/embed/token-card.svg": render_token_ohlcv_card_svg,
                }
                if parsed.path in svg_map:
                    study = get_study(token)
                    svg = svg_map[parsed.path](study)
                    self._send(200, "image/svg+xml; charset=utf-8", svg.encode("utf-8"))
                    return

                if parsed.path == "/embed/card":
                    chart = (qs.get("chart") or ["sector-rotation"])[0]
                    allowed = {"sector-rotation", "dex-liquidity", "survival-funnel", "token-card"}
                    if chart not in allowed:
                        chart = "sector-rotation"
                    html = (
                        f'<!DOCTYPE html><html><body style="margin:0;background:#0c111d">'
                        f'<img src="/embed/{chart}.svg?token={escape(token)}" style="width:100%;height:auto;display:block" '
                        f'alt="SolTail Atlas Chart — Data by CoinGecko API"/></body></html>'
                    )
                    self._send(200, "text/html; charset=utf-8", html.encode("utf-8"))
                    return

                self._send(404, "application/json; charset=utf-8", json.dumps({"error": "Not found"}).encode())
            except Exception as exc:
                self._send(500, "application/json; charset=utf-8", json.dumps({"error": str(exc)}).encode())

    return ThreadingHTTPServer((config.host, config.port), Handler)
