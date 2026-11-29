"""Content-addressed model request/response cassette for exact deterministic replay."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .ledger import canonical_json, sha256_prefixed


class ModelCassette:
    """Records and replays model responses keyed by content-addressed request hashes."""

    def __init__(self, cassette_path: Path, *, replay_mode: bool = False) -> None:
        self.path = cassette_path
        self.replay_mode = replay_mode
        self._records: dict[str, dict[str, Any]] = {}
        self._ordered_keys: list[str] = []
        if replay_mode and self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    self._records[rec["request_hash"]] = rec
                    self._ordered_keys.append(rec["request_hash"])

    @staticmethod
    def hash_request(request_payload: dict[str, Any]) -> str:
        return sha256_prefixed(canonical_json(request_payload))

    def lookup(self, req_hash: str) -> dict[str, Any] | None:
        return self._records.get(req_hash)

    def record(self, req_hash: str, *, model_id: str, family: str, request_payload: dict[str, Any], response_payload: dict[str, Any]) -> None:
        rec = {
            "request_hash": req_hash,
            "model_id": model_id,
            "family": family,
            "request": request_payload,
            "response": response_payload,
        }
        self._records[req_hash] = rec
        self._ordered_keys.append(req_hash)

    def flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            "".join(json.dumps(self._records[k], ensure_ascii=False) + "\n" for k in self._ordered_keys if k in self._records),
            encoding="utf-8",
        )

    @property
    def call_count(self) -> int:
        return len(self._ordered_keys)
