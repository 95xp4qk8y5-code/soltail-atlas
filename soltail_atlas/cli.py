from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import COINGECKO_ATTRIBUTION
from .analytics import build_research_study
from .config import load_config
from .providers import AtlasDataProvider
from .publisher import compose_markdown_story, compose_x_thread, publish_edition
from .server import create_atlas_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="soltail-atlas",
        description=f"SolTail Atlas — Solana Long-Tail Research Studio & Embeddable SVG Charts ({COINGECKO_ATTRIBUTION})",
    )
    parser.add_argument("--offline", action="store_true", help="Use deterministic offline fixtures instead of live APIs")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_study = sub.add_parser("study", help="Run the live Solana liquidity, survival & narrative rotation study")
    p_study.add_argument("--token", default="JUP", help="Featured token for OHLCV card (default: JUP)")
    p_study.add_argument("--json", action="store_true", dest="as_json", help="Print full JSON dataset")

    p_pub = sub.add_parser("publish", help="Export complete newsletter HTML, Markdown, X thread, 4 SVGs & JSON")
    p_pub.add_argument("--token", default="JUP", help="Featured token for OHLCV card")
    p_pub.add_argument("--out", default="output/edition", help="Output directory")

    p_srv = sub.add_parser("serve", help="Start interactive Editorial Research Studio & live SVG Embed server")
    p_srv.add_argument("--host", default=None)
    p_srv.add_argument("--port", type=int, default=None)

    p_demo = sub.add_parser("demo", help="Run study and print executive takeaways + X thread preview")
    p_demo.add_argument("--token", default="JUP")

    args = parser.parse_args(argv)
    config = load_config(offline=args.offline, host=getattr(args, "host", None), port=getattr(args, "port", None))

    if args.cmd == "serve":
        srv = create_atlas_server(config)
        actual_port = srv.server_address[1]
        print(f"SolTail Atlas Research Studio listening at http://{config.host}:{actual_port}")
        print(f"Live SVG embeds: http://{config.host}:{actual_port}/embed/sector-rotation.svg")
        print(f"Mode: {config.mode} | {COINGECKO_ATTRIBUTION}")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            srv.server_close()
        return 0

    provider = AtlasDataProvider(config)
    study = build_research_study(provider.fetch_study_inputs(featured_symbol=getattr(args, "token", "JUP")))

    if args.cmd == "study":
        if args.as_json:
            print(json.dumps(study, indent=2))
        else:
            print(compose_markdown_story(study))
        return 0

    if args.cmd == "publish":
        written = publish_edition(study, Path(args.out))
        print(json.dumps({"published": written, "dataset_sha256": study["dataset_sha256"], "attribution": COINGECKO_ATTRIBUTION}, indent=2))
        return 0

    if args.cmd == "demo":
        print("=" * 68)
        print(f"SolTail Atlas Live Research Dispatch ({study['mode']}) — Slot {study['solana_slot']}")
        print(COINGECKO_ATTRIBUTION)
        print("=" * 68)
        for ins in study["insights"]:
            print(f"\n{ins['badge']} {ins['headline']}\n  {ins['body']}")
        print("\n--- Ready-to-Post X Data Story Thread (Post 1 & 2) ---")
        for post in compose_x_thread(study)[:2]:
            print(f"\n{post}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
