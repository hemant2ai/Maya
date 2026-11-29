"""Zero-trust cross-shard validator protocols & quorum consensus for Maya DAG."""

from __future__ import annotations

import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .dag_ledger import GENESIS_NODE, compute_node_hash, verify_dag
from .ledger import verify_ledger

QUORUM_RATIO = 2.0 / 3.0


def sign_attestation(validator_id: str, node_hash: str, status: str) -> str:
    return hashlib.sha256(f"{validator_id}|{node_hash}|{status}".encode("utf-8")).hexdigest()


def validate_vertex_zero_trust(
    validator_id: str,
    vertex: dict[str, Any],
    known_hashes: set[str],
) -> dict[str, Any]:
    """Independently verify a cross-shard DAG vertex's hash, lineage, and semantic bounds."""
    ok = True
    reasons: list[str] = []

    try:
        core = {
            "shard_id": vertex["shard_id"],
            "shard_seq": vertex["shard_seq"],
            "tick": vertex["tick"],
            "timestamp": vertex["timestamp"],
            "event_type": vertex["event_type"],
            "actor_id": vertex["actor_id"],
            "target_id": vertex["target_id"],
            "parents": vertex["parents"],
            "data": vertex["data"],
        }
        expected_hash = compute_node_hash(core)
        if vertex.get("node_hash") != expected_hash:
            ok = False
            reasons.append("hash_mismatch")
    except KeyError as exc:
        ok = False
        reasons.append(f"missing_field:{exc}")

    parents = vertex.get("parents") or []
    if not parents:
        ok = False
        reasons.append("no_parents")
    for p in parents:
        if p != GENESIS_NODE and p not in known_hashes:
            ok = False
            reasons.append(f"unknown_parent:{str(p)[:10]}")

    data = vertex.get("data") or {}
    if "resonance" in data:
        res = float(data["resonance"])
        if res < -1.0 or res > 1.0:
            ok = False
            reasons.append("resonance_out_of_bounds")
    if "vote" in data and data["vote"] not in (-1, 0, 1):
        ok = False
        reasons.append("invalid_vote_polarity")

    status = "VALID" if ok else "REJECT"
    target_hash = str(vertex.get("node_hash") or "")
    return {
        "validator_id": validator_id,
        "target_hash": target_hash,
        "status": status,
        "reasons": reasons,
        "signature": sign_attestation(validator_id, target_hash, status),
    }


def run_cross_shard_consensus(
    proposed_vertices: list[dict[str, Any]],
    validator_shard_ids: list[str],
    known_hashes: set[str],
) -> dict[str, Any]:
    """Execute BFT-style 2/3 parallel peer-shard quorum validation over concurrent shard commits."""
    certificates: list[dict[str, Any]] = []
    finalized = 0

    for v in proposed_vertices:
        proposer = str(v.get("shard_id") or "")
        peers = [vid for vid in validator_shard_ids if vid != proposer]
        needed = max(1, math.ceil(len(peers) * QUORUM_RATIO)) if peers else 1

        snapshot = set(known_hashes)
        if len(peers) > 1:
            with ThreadPoolExecutor(max_workers=len(peers)) as pool:
                attestations = list(pool.map(lambda vid: validate_vertex_zero_trust(vid, v, snapshot), peers))
        else:
            attestations = [validate_vertex_zero_trust(vid, v, snapshot) for vid in peers]
        valid_votes = sum(1 for a in attestations if a["status"] == "VALID")
        quorum_reached = valid_votes >= needed

        if quorum_reached:
            finalized += 1
            known_hashes.add(str(v["node_hash"]))

        certificates.append(
            {
                "node_hash": v.get("node_hash"),
                "shard_id": proposer,
                "tick": v.get("tick"),
                "event_type": v.get("event_type"),
                "valid_validators": valid_votes,
                "total_validators": len(peers),
                "quorum_required": needed,
                "quorum_reached": quorum_reached,
                "state": "FINALIZED" if quorum_reached else "REJECTED",
                "attestations": attestations,
            }
        )

    consensus_root = hashlib.sha256(
        "|".join(str(c["node_hash"]) for c in certificates if c["quorum_reached"]).encode("utf-8")
    ).hexdigest()

    return {
        "quorum_ratio": QUORUM_RATIO,
        "total_proposed": len(proposed_vertices),
        "finalized_count": finalized,
        "consensus_root": consensus_root,
        "certificates": certificates,
    }


def validate_and_anchor_block(
    *,
    tick: int,
    dag_dir: Path,
    ledger_path: Path,
    blocks_path: Path,
    consensus_res: dict[str, Any],
) -> dict[str, Any]:
    """Block validation hooks across consensus pipeline anchoring cryptographic state roots."""
    dag_ok, dag_meta = verify_dag(dag_dir)
    ledger_ok, ledger_events, ledger_msg = verify_ledger(ledger_path)

    existing: list[dict[str, Any]] = []
    if blocks_path.exists():
        try:
            loaded = json.loads(blocks_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = loaded
        except json.JSONDecodeError:
            existing = []

    prev_state_root = str(existing[-1]["block_root"]) if existing else GENESIS_NODE
    quorum_ok = consensus_res["finalized_count"] == consensus_res["total_proposed"]
    hooks_passed = bool(dag_ok and ledger_ok and quorum_ok)

    block_core = {
        "tick": tick,
        "prev_state_root": prev_state_root,
        "consensus_root": consensus_res["consensus_root"],
        "dag_nodes": dag_meta.get("total_nodes", 0),
        "dag_edges": dag_meta.get("total_edges", 0),
        "ledger_events": ledger_events,
        "finalized_certs": consensus_res["finalized_count"],
        "hooks_passed": hooks_passed,
    }
    block_root = hashlib.sha256(
        json.dumps(block_core, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    block_record = {
        **block_core,
        "block_root": block_root,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dag_message": dag_meta.get("message", ""),
        "ledger_message": ledger_msg,
    }
    existing.append(block_record)
    blocks_path.parent.mkdir(parents=True, exist_ok=True)
    blocks_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return block_record


def verify_block_chain(blocks_path: Path) -> tuple[bool, int, str]:
    """Verify full immutable state-root chain from genesis across all committed Maya blocks."""
    if not blocks_path.exists():
        return True, 0, "Genesis state only"
    try:
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False, 0, "Corrupted consensus_blocks.json"
    if not isinstance(blocks, list):
        return False, 0, "Invalid block ledger format"

    expected_prev = GENESIS_NODE
    for idx, blk in enumerate(blocks, start=1):
        if blk.get("prev_state_root") != expected_prev:
            return False, idx - 1, f"prev_state_root mismatch at block #{idx}"
        if not blk.get("hooks_passed"):
            return False, idx - 1, f"Block validation hooks failed at block #{idx}"
        core = {
            "tick": blk["tick"],
            "prev_state_root": blk["prev_state_root"],
            "consensus_root": blk["consensus_root"],
            "dag_nodes": blk["dag_nodes"],
            "dag_edges": blk["dag_edges"],
            "ledger_events": blk["ledger_events"],
            "finalized_certs": blk["finalized_certs"],
            "hooks_passed": blk["hooks_passed"],
        }
        recalc = hashlib.sha256(
            json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if blk.get("block_root") != recalc:
            return False, idx - 1, f"Tampered block_root at block #{idx}"
        expected_prev = recalc
    return True, len(blocks), "Genesis-anchored state-root chain verified"
