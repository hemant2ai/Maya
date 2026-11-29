"""Append-only SHA-256 hash-chained persistent state ledger."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_HASH = "0" * 64


def _canonical_json(obj: dict[str, Any]) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_event_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    raw = f"{prev_hash}|{_canonical_json(payload)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read_ledger(ledger_path: Path) -> list[dict[str, Any]]:
    if not ledger_path.exists():
        return []
    events: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def append_event(
    ledger_path: Path,
    *,
    tick: int,
    event_type: str,
    actor_id: str,
    target_id: str,
    data: dict[str, Any],
    timestamp: str | None = None,
) -> dict[str, Any]:
    existing = read_ledger(ledger_path)
    seq = len(existing) + 1
    prev_hash = existing[-1]["event_hash"] if existing else GENESIS_HASH
    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    core = {
        "seq": seq,
        "tick": tick,
        "timestamp": ts,
        "event_type": event_type,
        "actor_id": actor_id,
        "target_id": target_id,
        "data": data,
    }
    ev_hash = compute_event_hash(prev_hash, core)
    record = {**core, "prev_hash": prev_hash, "event_hash": ev_hash}

    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def verify_ledger(ledger_path: Path) -> tuple[bool, int, str]:
    """Verify full SHA-256 chain continuity across every persisted event."""
    events = read_ledger(ledger_path)
    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(events, start=1):
        if ev.get("seq") != idx:
            return False, idx - 1, f"Sequence gap at event {idx}"
        if ev.get("prev_hash") != expected_prev:
            return False, idx - 1, f"prev_hash mismatch at seq {idx}"
        core = {
            "seq": ev["seq"],
            "tick": ev["tick"],
            "timestamp": ev["timestamp"],
            "event_type": ev["event_type"],
            "actor_id": ev["actor_id"],
            "target_id": ev["target_id"],
            "data": ev["data"],
        }
        recalc = compute_event_hash(expected_prev, core)
        if ev.get("event_hash") != recalc:
            return False, idx - 1, f"Tampered payload hash at seq {idx}"
        expected_prev = recalc
    return True, len(events), "Ledger SHA-256 chain intact"
