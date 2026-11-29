"""CLI & continuous runner for Maya autonomous artificial reality simulation + README sync."""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from typing import Any

from universe.consensus import verify_block_chain
from universe.dag_ledger import verify_dag
from universe.engine import run_tick
from universe.ledger import verify_ledger
from universe.streams import poll_realtime_streams
from universe.visualizer import render_dag_and_metrics_svg

REPO_ROOT = Path(__file__).resolve().parent
DATA_DIR = REPO_ROOT / "data"
SVG_PATH = REPO_ROOT / "assets" / "maya_observatory.svg"
README_PATH = REPO_ROOT / "README.md"

STATS_START = "<!-- UNIVERSE_STATS:START -->"
STATS_END = "<!-- UNIVERSE_STATS:END -->"
TRENDS_START = "<!-- UNIVERSE_TRENDS:START -->"
TRENDS_END = "<!-- UNIVERSE_TRENDS:END -->"


def _replace_block(text: str, start: str, end: str, body: str) -> str:
    pat = re.compile(rf"{re.escape(start)}.*?{re.escape(end)}", re.DOTALL)
    return pat.sub(f"{start}\n{body}\n{end}", text, count=1) if pat.search(text) else text


def update_readme_snapshot(state: dict[str, Any], readme_path: Path = README_PATH) -> None:
    if not readme_path.exists():
        return
    m = state.get("metrics") or {}
    led = state.get("ledger") or {}
    dag = state.get("dag") or {}
    stats_md = (
        f"- **Current Simulation Tick:** `#{state.get('tick', 0)}` (`{state.get('generated_at', '')}`)\n"
        f"- **Ledger & Sharded DAG Integrity:** `{'VERIFIED ✓' if (led.get('verified') and dag.get('verified')) else 'BROKEN'}` (`{led.get('total_events', 0)}` linear events • `{dag.get('total_shards', 0)}` DAG shards • `{dag.get('total_nodes', 0)}` DAG vertices • `{dag.get('total_edges', 0)}` cross-shard edges)\n"
        f"- **Latest Genesis-Anchored Block Root:** `{(dag.get('latest_block_root') or '')[:24]}...` (`{dag.get('finalized_count', 0)}` quorum-finalized certificates)\n"
        f"- **Emergent Virality Telemetry:** `{m.get('total_artifacts', 0)}` artifacts (`{m.get('external_live_items', 0)}` live external stream items • `{m.get('total_remixes', 0)}` remixes) • "
        f"`{m.get('emergent_cascades', 0)}` emergent cascades • `{m.get('polarized_schisms', 0)}` polarized schisms • Peak Virality `{m.get('peak_virality', 0)}`"
    )

    lines = [
        "| Signal / Artifact | Trend State | Virality | Votes (+ / -) | Remixes | Concepts |",
        "|---|---|---:|---:|---:|---|",
    ]
    for t in (state.get("trends") or [])[:10]:
        title = str(t["title"]).replace("|", "\\|")[:64]
        concepts = ", ".join(t.get("concepts") or [])
        lines.append(
            f"| **{title}** | `{t['trend_state']}` | `{t['virality_score']}` | `+{t['upvotes']} / -{t['downvotes']}` | `{t['remixes']}` | `{concepts}` |"
        )

    txt = readme_path.read_text(encoding="utf-8")
    txt = _replace_block(txt, STATS_START, STATS_END, stats_md)
    txt = _replace_block(txt, TRENDS_START, TRENDS_END, "\n".join(lines))
    readme_path.write_text(txt, encoding="utf-8")
    render_dag_and_metrics_svg(state, SVG_PATH)


def _load_seen_keys(data_dir: Path) -> set[str]:
    p = data_dir / "media_store.json"
    if not p.exists():
        return set()
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
        return {str(r.get("external_key") or "") for r in rows if isinstance(r, dict) and r.get("external_key")}
    except Exception:
        return set()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Maya autonomous persona simulation.")
    parser.add_argument("--ticks", type=int, default=1, help="Number of autonomous ticks to execute.")
    parser.add_argument("--stream", choices=["live", "simulated"], default="live", help="Use live Hacker News & arXiv streams or offline seeds.")
    parser.add_argument("--inject-title", default="", help="Inject custom media headline into tick 1.")
    parser.add_argument("--inject-text", default="", help="Body text for injected media item.")
    parser.add_argument("--author", default="external-seed", help="Author ID for injected stimulus.")
    parser.add_argument("--verify-ledger", action="store_true", help="Verify SHA-256 chain integrity and exit.")
    parser.add_argument("--continuous", action="store_true", help="Continuously loop ticks without oversight.")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between ticks in continuous mode.")
    parser.add_argument("--max-ticks", type=int, default=0, help="Optional cap on continuous ticks (0 = unlimited).")
    args = parser.parse_args()

    if args.verify_ledger:
        ok, count, msg = verify_ledger(DATA_DIR / "ledger.jsonl")
        dag_ok, dag_meta = verify_dag(DATA_DIR / "dag_shards")
        blk_ok, blk_cnt, blk_msg = verify_block_chain(DATA_DIR / "consensus_blocks.json")
        print(f"Ledger check: ok={ok} | events={count} | {msg}")
        print(f"DAG shards check: ok={dag_ok} | {dag_meta}")
        print(f"Block anchor check: ok={blk_ok} | blocks={blk_cnt} | {blk_msg}")
        return 0 if (ok and dag_ok and blk_ok) else 1

    state: dict[str, Any] = {}
    if args.continuous:
        ran = 0
        while args.max_ticks <= 0 or ran < args.max_ticks:
            inj = {"title": args.inject_title, "text": args.inject_text, "author_id": args.author} if (ran == 0 and args.inject_title) else None
            state = run_tick(DATA_DIR, inject=inj, stream_mode=args.stream)
            update_readme_snapshot(state)
            ran += 1
            print(f"[Tick #{state['tick']}] artifacts={state['metrics']['total_artifacts']} | live={state['metrics'].get('external_live_items', 0)} | events={state['ledger']['total_events']} | cascades={state['metrics']['emergent_cascades']}")
            if args.max_ticks > 0 and ran >= args.max_ticks:
                break
            time.sleep(max(0.1, args.interval))
        return 0

    prefetched = poll_realtime_streams(_load_seen_keys(DATA_DIR)) if args.stream == "live" else None
    for i in range(max(1, args.ticks)):
        inj = {"title": args.inject_title, "text": args.inject_text, "author_id": args.author} if (i == 0 and args.inject_title) else None
        state = run_tick(DATA_DIR, inject=inj, stream_mode=args.stream, prefetched_stream=prefetched)
    update_readme_snapshot(state)
    print(
        f"Simulated through Tick #{state['tick']} | Artifacts: {state['metrics']['total_artifacts']} ({state['metrics'].get('external_live_items', 0)} live) "
        f"| Ledger Events: {state['ledger']['total_events']} (Verified={state['ledger']['verified']}) "
        f"| Cascades: {state['metrics']['emergent_cascades']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
