"""Lightweight deterministic 64-D semantic embeddings & similarity math (stdlib only)."""

from __future__ import annotations

import hashlib
import math
import os
import re
from typing import Iterable

DIM = 64

# Interpretable semantic concept clusters mapped onto fixed dimensions for transparent analysis
CONCEPT_AXES: dict[str, tuple[str, ...]] = {
    "ai_autonomy": ("ai", "agent", "agents", "autonomous", "llm", "neural", "model", "compute", "agi", "synthetic"),
    "decentralization": ("ledger", "protocol", "crypto", "mesh", "p2p", "hash", "trustless", "dao", "node"),
    "science_space": ("orbital", "quantum", "fusion", "biotech", "gene", "solar", "space", "physics", "lab"),
    "culture_memetics": ("meme", "viral", "remix", "culture", "art", "music", "narrative", "myth", "story"),
    "skepticism_risk": ("risk", "hype", "bubble", "audit", "failure", "warning", "bias", "collapse", "fake", "skeptic"),
    "economics_market": ("market", "capital", "startup", "growth", "value", "trade", "labor", "price", "wealth"),
    "philosophy_mind": ("consciousness", "reality", "simulation", "universe", "ethics", "mind", "memory", "meaning"),
    "hardware_infra": ("chip", "gpu", "silicon", "robot", "foundry", "energy", "grid", "hardware", "sensor"),
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall((text or "").lower())


def embed_text(text: str, dim: int = DIM) -> list[float]:
    """Convert text into an L2-normalized semantic vector using concept axes + hashed n-grams."""
    vec = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vec

    token_set = set(tokens)
    axis_names = list(CONCEPT_AXES.keys())
    # Reserve first 16 dimensions for interpretable semantic concept clusters (2 dims each)
    for idx, axis in enumerate(axis_names):
        kws = CONCEPT_AXES[axis]
        hits = sum(1.0 for t in tokens if t in kws)
        if hits:
            base = (idx * 2) % 16
            vec[base] += hits * 1.8
            vec[base + 1] += (1.0 if any(k in token_set for k in kws) else 0.0) * 1.1

    # Hash unigrams, bigrams & char 4-grams into dims 16..dim-1
    features: list[tuple[str, float]] = [(f"w:{t}", 1.0) for t in tokens]
    for i in range(len(tokens) - 1):
        features.append((f"bg:{tokens[i]}_{tokens[i+1]}", 1.3))
    clean = " ".join(tokens)
    for i in range(max(0, len(clean) - 3)):
        features.append((f"c4:{clean[i:i+4]}", 0.45))

    usable = max(1, dim - 16)
    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        slot = 16 + (int.from_bytes(digest[:4], "big") % usable)
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[slot] += sign * weight

    return normalize(vec)


def normalize(vec: Iterable[float]) -> list[float]:
    vals = [float(v) for v in vec]
    norm = math.sqrt(sum(v * v for v in vals))
    if norm <= 1e-12:
        return [0.0] * len(vals)
    return [round(v / norm, 6) for v in vals]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def blend_vectors(a: list[float], b: list[float], weight_b: float = 0.35) -> list[float]:
    w = max(0.0, min(1.0, weight_b))
    return normalize([(1.0 - w) * x + w * y for x, y in zip(a, b)])


def dominant_concepts(text: str, top_k: int = 3) -> list[str]:
    tokens = tokenize(text)
    scored = []
    for axis, kws in CONCEPT_AXES.items():
        hits = sum(1 for t in tokens if t in kws)
        if hits:
            scored.append((hits, axis))
    scored.sort(reverse=True)
    return [axis for _, axis in scored[:top_k]] or ["general_discourse"]


def embed_text_auto(text: str, dim: int = DIM) -> list[float]:
    """Use Gemini `gemini-embedding-001` via google-genai if GEMINI_API_KEY is configured, else 64-D local vector."""
    if os.environ.get("GEMINI_API_KEY"):
        try:
            from google import genai  # type: ignore

            client = genai.Client()
            resp = client.models.embed_content(model="gemini-embedding-001", contents=text)
            vals = list(resp.embeddings[0].values)[:dim]
            if vals:
                if len(vals) < dim:
                    vals.extend([0.0] * (dim - len(vals)))
                return normalize(vals)
        except Exception:
            pass
    return embed_text(text, dim=dim)
