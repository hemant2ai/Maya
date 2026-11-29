"""Concurrent persona-sharded Directed Acyclic Graph (DAG) ledger for Maya."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_NODE = "0" * 64


def _canon(obj: dict[str, Any]) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_node_hash(core: dict[str, Any]) -> str:
    return hashlib.sha256(_canon(core).encode("utf-8")).hexdigest()


def shard_path(dag_dir: Path, shard_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in shard_id)
    return dag_dir / f"{safe}.jsonl"


def read_shard(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    nodes: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            nodes.append(json.loads(line))
    return nodes


def read_all_shards(dag_dir: Path) -> dict[str, list[dict[str, Any]]]:
    if not dag_dir.exists():
        return {}
    out: dict[str, list[dict[str, Any]]] = {}
    for p in sorted(dag_dir.glob("*.jsonl")):
        out[p.stem] = read_shard(p)
    return out


def get_shard_tips(dag_dir: Path) -> dict[str, str]:
    tips: dict[str, str] = {}
    for sid, nodes in read_all_shards(dag_dir).items():
        if nodes:
            tips[sid] = str(nodes[-1]["node_hash"])
    return tips


def append_dag_node(
    dag_dir: Path,
    *,
    shard_id: str,
    tick: int,
    event_type: str,
    actor_id: str,
    target_id: str,
    data: dict[str, Any],
    cross_parents: list[str] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Append a multi-parent DAG vertex to an isolated shard chain without blocking other shards."""
    dag_dir.mkdir(parents=True, exist_ok=True)
    sp = shard_path(dag_dir, shard_id)
    existing = read_shard(sp)
    shard_seq = len(existing) + 1
    prev_shard_hash = str(existing[-1]["node_hash"]) if existing else GENESIS_NODE

    parents = [prev_shard_hash]
    for cp in cross_parents or []:
        c = str(cp or "").strip()
        if c and c not in parents:
            parents.append(c)

    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core = {
        "shard_id": shard_id,
        "shard_seq": shard_seq,
        "tick": tick,
        "timestamp": ts,
        "event_type": event_type,
        "actor_id": actor_id,
        "target_id": target_id,
        "parents": parents,
        "data": data,
    }
    node_hash = compute_node_hash(core)
    vertex = {**core, "node_hash": node_hash}
    with sp.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(vertex, ensure_ascii=False) + "\n")
    return vertex


def verify_dag(dag_dir: Path) -> tuple[bool, dict[str, Any]]:
    """Verify SHA-256 node hashes, intra-shard order, and acyclic cross-shard parent links."""
    shards = read_all_shards(dag_dir)
    all_nodes: dict[str, dict[str, Any]] = {}
    edge_count = 0

    for sid, nodes in shards.items():
        expected_prev = GENESIS_NODE
        for idx, node in enumerate(nodes, start=1):
            if node.get("shard_id") != sid or node.get("shard_seq") != idx:
                return False, {"message": f"Shard sequence mismatch in {sid} at #{idx}"}
            parents = node.get("parents") or []
            if not parents or parents[0] != expected_prev:
                return False, {"message": f"Broken intra-shard parent in {sid}#{idx}"}
            core = {
                "shard_id": node["shard_id"],
                "shard_seq": node["shard_seq"],
                "tick": node["tick"],
                "timestamp": node["timestamp"],
                "event_type": node["event_type"],
                "actor_id": node["actor_id"],
                "target_id": node["target_id"],
                "parents": parents,
                "data": node["data"],
            }
            if compute_node_hash(core) != node.get("node_hash"):
                return False, {"message": f"Tampered DAG node_hash in {sid}#{idx}"}
            nh = node["node_hash"]
            if nh in parents:
                return False, {"message": f"Self-cycle detected in {sid}#{idx}"}
            all_nodes[nh] = node
            expected_prev = nh
            edge_count += len(parents)

    # Verify cross-shard parent references exist without cycles
    for nh, node in all_nodes.items():
        for p in node.get("parents") or []:
            if p != GENESIS_NODE and p not in all_nodes:
                return False, {"message": f"Dangling cross-shard parent {p[:12]} on {node['shard_id']}#{node['shard_seq']}"}

    # Check acyclicity via DFS state (0=unvisited, 1=visiting, 2=done)
    vis: dict[str, int] = {}
    for start in all_nodes:
        if vis.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        vis[start] = 1
        while stack:
            cur, stage = stack.pop()
            if stage == 1:
                vis[cur] = 2
                continue
            stack.append((cur, 1))
            for p in all_nodes[cur].get("parents") or []:
                if p == GENESIS_NODE:
                    continue
                pst = vis.get(p, 0)
                if pst == 1:
                    return False, {"message": f"Cycle detected involving {cur[:12]} -> {p[:12]}"}
                if pst == 0:
                    vis[p] = 1
                    stack.append((p, 0))

    return True, {
        "total_shards": len(shards),
        "total_nodes": len(all_nodes),
        "total_edges": edge_count,
        "message": "Sharded DAG integrity & acyclicity verified",
    }
