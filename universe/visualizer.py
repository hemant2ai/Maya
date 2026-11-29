"""Synthesize observable SVG visual interfaces from sharded DAG states, trust graphs & validation metrics."""

from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Any

_SHARD_COLORS: dict[str, str] = {
    "global-stream": "#e2e8f0",
    "nova-7": "#38bdf8",
    "kaelen-vex": "#f87171",
    "lyra-remix": "#a855f7",
    "orin-ledger": "#22c55e",
    "sable-drift": "#fb923c",
    "echo-pulse": "#eab308",
}


def render_dag_and_metrics_svg(state: dict[str, Any], out_path: Path) -> Path:
    """Render an auto-updating dark-telemetry SVG of shards, DAG vertices, trust edges & metrics."""
    dag = state.get("dag") or {}
    m = state.get("metrics") or {}
    shards = dag.get("shards") or []
    nodes = sorted(dag.get("recent_nodes") or [], key=lambda x: (x["tick"], x["shard_seq"]))[-24:]
    blocks = dag.get("state_blocks") or []
    latest_blk = blocks[0] if blocks else {}

    w, h = 1120, 470
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="background:#050814;font-family:Inter,Segoe UI,monospace,sans-serif">',
        '<defs><linearGradient id="hdr" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#38bdf8"/><stop offset="50%" stop-color="#c084fc"/><stop offset="100%" stop-color="#22c55e"/></linearGradient></defs>',
        f'<rect width="{w}" height="{h}" rx="16" fill="#050814" stroke="#253459" stroke-width="2"/>',
        '<text x="26" y="34" fill="url(#hdr)" font-size="20" font-weight="700">MAYA — SHARDED DAG &amp; VALIDATOR CONSENSUS OBSERVATORY</text>',
        f'<text x="26" y="56" fill="#93a6ce" font-size="12">Tick #{state.get("tick", 0)} • Shards: {dag.get("total_shards", 0)} • DAG Nodes: {dag.get("total_nodes", 0)} • Cross-Shard Edges: {dag.get("total_edges", 0)} • Quorum Finalized: {dag.get("finalized_count", 0)} • Block Root: {html.escape(str(dag.get("latest_block_root", ""))[:18])}...</text>',
    ]

    # Top KPI Telemetry Strip
    kpis = [
        ("ARTIFACTS", str(m.get("total_artifacts", 0)), "#38bdf8"),
        ("LIVE STREAM", str(m.get("external_live_items", 0)), "#22c55e"),
        ("CASCADES", str(m.get("emergent_cascades", 0)), "#fb923c"),
        ("REMIXES", str(m.get("total_remixes", 0)), "#a855f7"),
        ("QUORUM", "VERIFIED ✓" if dag.get("verified") else "CHECK !", "#22c55e" if dag.get("verified") else "#f87171"),
        ("PEAK VIRALITY", str(m.get("peak_virality", 0)), "#eab308"),
    ]
    for i, (lbl, val, col) in enumerate(kpis):
        bx = 26 + i * 179
        parts.append(f'<rect x="{bx}" y="72" width="166" height="52" rx="10" fill="#0d1426" stroke="#253459"/>')
        parts.append(f'<text x="{bx + 12}" y="91" fill="#93a6ce" font-size="10">{lbl}</text>')
        parts.append(f'<text x="{bx + 12}" y="114" fill="{col}" font-size="17" font-weight="700">{html.escape(val)}</text>')

    # Left panel: Concurrent Persona Shards + DAG Timeline Vertices
    parts.append('<rect x="26" y="138" width="700" height="310" rx="12" fill="#0d1426" stroke="#253459"/>')
    parts.append('<text x="42" y="160" fill="#eef3ff" font-size="13" font-weight="700">Concurrent Persona DAG Shards &amp; Cross-Shard Edges</text>')

    shard_names = [s["shard_id"] for s in shards] or list(_SHARD_COLORS.keys())
    lane_y: dict[str, int] = {}
    for idx, sid in enumerate(shard_names[:7]):
        y = 192 + idx * 38
        lane_y[sid] = y
        col = _SHARD_COLORS.get(sid, "#38bdf8")
        parts.append(f'<line x1="150" y1="{y}" x2="706" y2="{y}" stroke="#1c2947" stroke-width="2"/>')
        parts.append(f'<text x="42" y="{y + 4}" fill="{col}" font-size="11" font-weight="700">{html.escape(sid)}</text>')

    # Plot recent DAG nodes along horizontal sequence positions
    node_pos: dict[str, tuple[int, int]] = {}
    lane_counts: dict[str, int] = {}
    for n in nodes:
        sid = str(n.get("shard_id") or "")
        if sid not in lane_y:
            continue
        lane_counts[sid] = lane_counts.get(sid, 0) + 1
        x = min(690, 175 + (lane_counts[sid] - 1) * 95)
        y = lane_y[sid]
        node_pos[str(n["node_hash"])] = (x, y)

    for n in nodes:
        nh = str(n.get("node_hash") or "")
        if nh not in node_pos:
            continue
        x2, y2 = node_pos[nh]
        for idx_p, ph in enumerate(n.get("parents") or []):
            if str(ph) in node_pos:
                x1, y1 = node_pos[str(ph)]
                stroke = "#38bdf8" if idx_p == 0 else "#a855f7"
                dash = "" if idx_p == 0 else ' stroke-dasharray="4 3"'
                parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-opacity="0.55" stroke-width="1.6"{dash}/>')

    for n in nodes:
        nh = str(n.get("node_hash") or "")
        if nh not in node_pos:
            continue
        x, y = node_pos[nh]
        col = _SHARD_COLORS.get(str(n.get("shard_id") or ""), "#38bdf8")
        parts.append(f'<circle cx="{x}" cy="{y}" r="8" fill="#050814" stroke="{col}" stroke-width="2.5"/>')
        parts.append(f'<text x="{x + 12}" y="{y + 3}" fill="#93a6ce" font-size="9">T{n.get("tick")} {html.escape(str(n.get("event_type", ""))[:8])}</text>')

    # Right panel: Agent Interaction Trust Ring
    cx, cy, rad = 920, 292, 108
    parts.append('<rect x="742" y="138" width="352" height="310" rx="12" fill="#0d1426" stroke="#253459"/>')
    parts.append('<text x="758" y="160" fill="#eef3ff" font-size="13" font-weight="700">Agent Interaction &amp; Trust Topology</text>')
    personas = state.get("personas") or []
    p_pos: dict[str, tuple[float, float, dict[str, Any]]] = {}
    for i, p in enumerate(personas):
        ang = (i / max(1, len(personas))) * math.pi * 2 - math.pi / 2
        p_pos[p["persona_id"]] = (cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.88, p)

    for edge in state.get("trust_edges") or []:
        a = p_pos.get(edge["source"])
        b = p_pos.get(edge["target"])
        if not a or not b:
            continue
        trust = float(edge.get("trust", 0.5))
        col = "#22c55e" if trust >= 0.55 else ("#f87171" if trust <= 0.45 else "#475569")
        parts.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{col}" stroke-opacity="0.5" stroke-width="{1.0 + trust * 1.8:.1f}"/>')

    for pid, (px, py, p) in p_pos.items():
        col = html.escape(str(p.get("color", "#38bdf8")))
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="18" fill="#050814" stroke="{col}" stroke-width="2.5"/>')
        parts.append(f'<text x="{px:.1f}" y="{py + 3:.1f}" text-anchor="middle" fill="#eef3ff" font-size="8.5" font-weight="700">{html.escape(pid[:8])}</text>')

    blk_txt = f"Latest Anchor: #{latest_blk.get('tick', 0)} ({str(latest_blk.get('block_root', ''))[:14]}...)" if latest_blk else "Genesis Pending"
    parts.append(f'<text x="758" y="434" fill="#22c55e" font-size="10.5">{html.escape(blk_txt)}</text>')
    parts.append("</svg>\n")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(parts), encoding="utf-8")
    return out_path
