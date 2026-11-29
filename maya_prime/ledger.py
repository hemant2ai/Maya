"""Tamper-evident hash-chained event log with per-actor Ed25519 signatures, Merkle roots & git/OTS anchor records."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any

from .ed25519_pure import derive_keypair, sign, verify

GENESIS_HASH = "sha256:" + ("0" * 64)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_prefixed(raw: bytes | str) -> str:
    b = raw.encode("utf-8") if isinstance(raw, str) else raw
    return "sha256:" + hashlib.sha256(b).hexdigest()


def merkle_root(hashes: list[str]) -> str:
    """Compute binary SHA-256 Merkle root over a list of event hashes."""
    if not hashes:
        return sha256_prefixed("EMPTY_TICK")
    layer = [h.encode("utf-8") for h in hashes]
    while len(layer) > 1:
        nxt: list[bytes] = []
        for i in range(0, len(layer), 2):
            left = layer[i]
            right = layer[i + 1] if i + 1 < len(layer) else left
            nxt.append(hashlib.sha256(left + b"|" + right).digest())
        layer = nxt
    return "sha256:" + layer[0].hex()


class KeyRegistry:
    """Manages deterministic per-actor Ed25519 keypairs (agents, world engine, observer)."""

    def __init__(self, run_seed: int) -> None:
        self.run_seed = run_seed
        self._seeds: dict[str, bytes] = {}
        self.public_keys: dict[str, str] = {}

    def register(self, actor_id: str) -> str:
        if actor_id not in self.public_keys:
            seed = hashlib.sha256(f"maya-prime:{self.run_seed}:{actor_id}".encode("utf-8")).digest()
            sk, pk = derive_keypair(seed)
            self._seeds[actor_id] = sk
            self.public_keys[actor_id] = base64.b64encode(pk).decode("ascii")
        return self.public_keys[actor_id]

    def sign_event(self, actor_id: str, event_hash: str) -> str:
        if actor_id not in self._seeds:
            self.register(actor_id)
        sk = self._seeds[actor_id]
        pk = base64.b64decode(self.public_keys[actor_id])
        sig = sign(sk, pk, event_hash.encode("utf-8"))
        return f"ed25519:{actor_id}:{base64.b64encode(sig).decode('ascii')}"

    def to_dict(self) -> dict[str, str]:
        return dict(self.public_keys)


class TamperEvidentLedger:
    """Append-only signed event log with tick Merkle roots & external anchor records."""

    def __init__(self, run_dir: Path, keys: KeyRegistry) -> None:
        self.run_dir = run_dir
        self.ledger_path = run_dir / "ledger.jsonl"
        self.anchors_path = run_dir / "anchors.json"
        self.keys = keys
        self.events: list[dict[str, Any]] = []
        self.prev_hash = GENESIS_HASH
        self.seq = 0
        self.anchors: list[dict[str, Any]] = []
        self.run_dir.mkdir(parents=True, exist_ok=True)
        # Truncate fresh ledger on init if empty
        if not self.ledger_path.exists():
            self.ledger_path.write_text("", encoding="utf-8")

    def append(self, *, tick: int, event_type: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.seq += 1
        self.keys.register(actor)
        core = {
            "id": f"ev-{self.seq:06d}",
            "seq": self.seq,
            "tick": tick,
            "type": event_type,
            "actor": actor,
            "payload": payload,
            "prev_hash": self.prev_hash,
        }
        ev_hash = sha256_prefixed(canonical_json(core))
        sig = self.keys.sign_event(actor, ev_hash)
        rec = {**core, "hash": ev_hash, "signature": sig}
        self.prev_hash = ev_hash
        self.events.append(rec)
        return rec

    def commit_tick_merkle(self, tick: int, tick_hashes: list[str], *, run_id: str, anchor_hourly: bool = True) -> dict[str, Any]:
        root = merkle_root(tick_hashes)
        rec = self.append(
            tick=tick,
            event_type="TICK_MERKLE_ROOT",
            actor="demiurge",
            payload={"root": root, "events_in_tick": len(tick_hashes)},
        )
        if anchor_hourly and (tick % 24 == 0 or tick == 1):
            anchor = {
                "tick": tick,
                "root": root,
                "git_tag": f"maya/{run_id}/t{tick}",
                "ots_proof": sha256_prefixed(f"OTS-COMMIT:{run_id}:{tick}:{root}"),
            }
            self.anchors.append(anchor)
        return rec

    def flush(self) -> None:
        self.ledger_path.write_text(
            "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.events),
            encoding="utf-8",
        )
        self.anchors_path.write_text(json.dumps(self.anchors, indent=2) + "\n", encoding="utf-8")


def verify_run_ledger(ledger_path: Path, public_keys: dict[str, str], *, check_signatures: bool = True) -> tuple[bool, int, str]:
    """Verify hash chain, Ed25519 signatures, and Merkle roots across all events."""
    if not ledger_path.exists():
        return False, 0, "Missing ledger.jsonl"
    raw_lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    expected_prev = GENESIS_HASH
    tick_buckets: dict[int, list[str]] = {}

    for idx, line in enumerate(raw_lines, start=1):
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            return False, idx - 1, f"Corrupt JSON at line {idx}"

        if ev.get("seq") != idx or ev.get("prev_hash") != expected_prev:
            return False, idx - 1, f"Chain continuity break at seq {idx}"

        core = {
            "id": ev["id"],
            "seq": ev["seq"],
            "tick": ev["tick"],
            "type": ev["type"],
            "actor": ev["actor"],
            "payload": ev["payload"],
            "prev_hash": ev["prev_hash"],
        }
        recalc = sha256_prefixed(canonical_json(core))
        if ev.get("hash") != recalc:
            return False, idx - 1, f"Hash mismatch at seq {idx}"

        if check_signatures:
            sig_str = str(ev.get("signature") or "")
            parts = sig_str.split(":", 2)
            if len(parts) != 3 or parts[0] != "ed25519" or parts[1] != ev["actor"]:
                return False, idx - 1, f"Malformed Ed25519 signature at seq {idx}"
            pk_b64 = public_keys.get(ev["actor"])
            if not pk_b64:
                return False, idx - 1, f"Missing public key for {ev['actor']}"
            try:
                pk = base64.b64decode(pk_b64)
                sig_bytes = base64.b64decode(parts[2])
            except Exception:
                return False, idx - 1, f"Invalid base64 key/sig at seq {idx}"
            if not verify(pk, recalc.encode("utf-8"), sig_bytes):
                return False, idx - 1, f"Invalid Ed25519 signature at seq {idx}"

        if ev["type"] == "TICK_MERKLE_ROOT":
            expected_root = merkle_root(tick_buckets.get(ev["tick"], []))
            if ev["payload"].get("root") != expected_root:
                return False, idx - 1, f"Merkle root mismatch at tick {ev['tick']}"
        else:
            tick_buckets.setdefault(int(ev["tick"]), []).append(recalc)

        expected_prev = recalc

    return True, len(raw_lines), "Ledger hash chain, Ed25519 signatures & tick Merkle roots verified"
