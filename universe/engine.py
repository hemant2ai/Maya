"""Autonomous multi-agent simulation engine: embeddings, evaluations, remixes & emergent trends."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .embeddings import blend_vectors, dominant_concepts, embed_text_auto
from .ledger import append_event, read_ledger, verify_ledger
from .personas import (
    DEFAULT_PERSONAS,
    PersonaProfile,
    evaluate_against_persona,
    synthesize_critique,
    synthesize_remix,
)
from .streams import poll_realtime_streams

SEED_STIMULI: list[dict[str, str]] = [
    {
        "title": "Autonomous Swarm Writes Zero-Human Protocol Upgrade",
        "text": "Six simulated ai agents negotiated a decentralized hash ledger protocol upgrade without human oversight, claiming 4x compute efficiency.",
        "author_id": "seed-stream",
    },
    {
        "title": "Orbital Solar Foundry Claims Near-Zero Marginal Silicon Cost",
        "text": "Space hardware consortium announces orbital silicon foundry prototype promising cheap compute energy grid expansion.",
        "author_id": "seed-stream",
    },
    {
        "title": "Audit Exposes Synthetic Metric Inflation in Viral Agent Benchmarks",
        "text": "Independent skeptic audit warns of hype bubble and confirmation bias across unverified autonomous model claims.",
        "author_id": "seed-stream",
    },
    {
        "title": "Recursive Memetic Folklore Evolves Inside Sub-Universe Mesh",
        "text": "Synthetic artists remix narrative myths and generative music across a simulated reality universe with zero human prompts.",
        "author_id": "seed-stream",
    },
    {
        "title": "Machine-to-Machine Compute Futures Market Clears Micro-Contracts",
        "text": "Autonomous market protocol settles sub-second value trade for distributed gpu clusters and robot sensor labor.",
        "author_id": "seed-stream",
    },
    {
        "title": "Biotech Longevity Simulation Predicts Programmable Tissue Repair",
        "text": "Closed-loop quantum physics and biotech lab simulation publishes synthetic protein folding milestone.",
        "author_id": "seed-stream",
    },
]


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:28] or "signal"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _create_media_node(
    *,
    media_id: str,
    tick: int,
    title: str,
    text: str,
    author_id: str,
    external_key: str = "",
    source_stream: str = "seed-stream",
    source_url: str = "",
    parent_id: str | None = None,
    depth: int = 0,
    parent_vec: list[float] | None = None,
    actor_vec: list[float] | None = None,
) -> dict[str, Any]:
    raw_vec = embed_text_auto(f"{title} {text}")
    if parent_vec and actor_vec:
        vec = blend_vectors(blend_vectors(parent_vec, raw_vec, 0.55), actor_vec, 0.25)
    else:
        vec = raw_vec
    concepts = dominant_concepts(f"{title} {text}")
    return {
        "id": media_id,
        "tick": tick,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "title": title,
        "text": text,
        "author_id": author_id,
        "external_key": external_key,
        "source_stream": source_stream,
        "source_url": source_url,
        "parent_id": parent_id,
        "depth": depth,
        "concepts": concepts,
        "embedding": vec,
        "upvotes": 0,
        "downvotes": 0,
        "evaluated_by": [],
        "analyses": [],
        "remix_ids": [],
        "virality_score": 0.0,
        "polarization": 0.0,
        "trend_state": "SEED_SIGNAL",
        "trend_announced": False,
    }


def _update_virality_metrics(media: dict[str, Any], personas_by_id: dict[str, PersonaProfile]) -> None:
    up = int(media.get("upvotes") or 0)
    down = int(media.get("downvotes") or 0)
    remixes = len(media.get("remix_ids") or [])
    analyses = len(media.get("analyses") or [])

    supporters = [a["persona_id"] for a in media.get("analyses") or [] if a.get("vote", 0) > 0]
    archetype_spread = len({personas_by_id[p].archetype for p in supporters if p in personas_by_id})
    spread_bonus = min(0.8, archetype_spread * 0.16)

    raw_score = (up * 2.2 - down * 0.7 + remixes * 4.5 + analyses * 1.3) * (1.0 + spread_bonus)
    media["virality_score"] = round(max(0.0, raw_score), 2)
    total_votes = up + down
    pol = min(up, down) / total_votes if total_votes else 0.0
    media["polarization"] = round(pol, 3)

    if media["virality_score"] >= 11.0 or remixes >= 2:
        media["trend_state"] = "EMERGENT_CASCADE"
    elif pol >= 0.30 and total_votes >= 4:
        media["trend_state"] = "POLARIZED_SCHISM"
    elif up > down:
        media["trend_state"] = "RISING_SIGNAL"
    elif down > up:
        media["trend_state"] = "DISPUTED_CLAIM"
    else:
        media["trend_state"] = "SEED_SIGNAL"


def _synthesize_autonomous_stimulus(tick: int, media_list: list[dict[str, Any]]) -> dict[str, str]:
    """Generate a new emergent stimulus organically from top active universe concepts."""
    top = sorted(media_list, key=lambda m: m.get("virality_score", 0.0), reverse=True)[:2]
    concepts = []
    for m in top:
        concepts.extend(m.get("concepts") or [])
    c1 = concepts[0].replace("_", " ") if concepts else "autonomous agents"
    c2 = concepts[1].replace("_", " ") if len(concepts) > 1 else "memetic ledger"
    templates = [
        (
            f"Tick-{tick} Sub-Universe Probe: Self-Auditing {c1.title()} Meets {c2.title()}",
            f"Internal observatory monitors detect recursive synthetic coordination bridging {c1} and {c2}, triggering skeptic verification debates.",
        ),
        (
            f"Emergent Anomaly #{tick}: Cross-Cluster Drift Around {c1.title()}",
            f"Independent counter-culture nodes challenge consensus reality models linking {c1}, {c2}, and autonomous market value.",
        ),
    ]
    title, text = templates[tick % len(templates)]
    return {"title": title, "text": text, "author_id": "universe-generator"}


def _build_public_state(
    *,
    tick: int,
    media_list: list[dict[str, Any]],
    personas: list[PersonaProfile],
    memory_graph: dict[str, Any],
    ledger_path: Path,
) -> dict[str, Any]:
    chain_ok, total_events, chain_msg = verify_ledger(ledger_path)
    ledger_events = read_ledger(ledger_path)

    concept_counts = Counter()
    for m in media_list:
        for c in m.get("concepts") or []:
            concept_counts[c] += 1

    # Materialize edges between personas from trust weights in memory_graph
    trust_edges: list[dict[str, Any]] = []
    persona_ids = {p.persona_id for p in personas}
    for src_id, mem in memory_graph.items():
        for dst_id, w in (mem.get("trust") or {}).items():
            if dst_id in persona_ids:
                trust_edges.append({"source": src_id, "target": dst_id, "trust": round(float(w), 3)})

    trends = [
        {
            "id": m["id"],
            "title": m["title"],
            "trend_state": m["trend_state"],
            "virality_score": m["virality_score"],
            "polarization": m["polarization"],
            "upvotes": m["upvotes"],
            "downvotes": m["downvotes"],
            "remixes": len(m["remix_ids"]),
            "depth": m["depth"],
            "author_id": m["author_id"],
            "concepts": m["concepts"],
        }
        for m in sorted(media_list, key=lambda x: x["virality_score"], reverse=True)
    ]

    compact_media = [
        {k: v for k, v in m.items() if k != "embedding"} | {"embedding_preview": (m.get("embedding") or [])[:16]}
        for m in sorted(media_list, key=lambda x: (x["tick"], x["virality_score"]), reverse=True)
    ]

    personas_out = []
    for p in personas:
        pmem = memory_graph.get(p.persona_id, {})
        personas_out.append(
            {
                "persona_id": p.persona_id,
                "handle": p.handle,
                "archetype": p.archetype,
                "ideology_text": p.ideology_text,
                "biases": p.biases,
                "behavior_weights": p.behavior_weights,
                "color": p.color,
                "seen_count": len(pmem.get("seen_ids") or []),
                "top_concepts": sorted((pmem.get("concept_hits") or {}).items(), key=lambda x: x[1], reverse=True)[:4],
                "trust": pmem.get("trust") or {},
            }
        )

    return {
        "universe_name": "Universe-0 (Autonomous Synthetic Ecosystem)",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tick": tick,
        "ledger": {
            "verified": chain_ok,
            "total_events": total_events,
            "message": chain_msg,
            "recent_events": ledger_events[-40:][::-1],
        },
        "metrics": {
            "total_artifacts": len(media_list),
            "external_live_items": sum(1 for m in media_list if m.get("external_key")),
            "emergent_cascades": sum(1 for m in media_list if m["trend_state"] == "EMERGENT_CASCADE"),
            "polarized_schisms": sum(1 for m in media_list if m["trend_state"] == "POLARIZED_SCHISM"),
            "total_remixes": sum(1 for m in media_list if m.get("parent_id")),
            "total_analyses": sum(len(m.get("analyses") or []) for m in media_list),
            "peak_virality": max((m["virality_score"] for m in media_list), default=0.0),
        },
        "concept_counts": dict(concept_counts),
        "personas": personas_out,
        "trust_edges": trust_edges,
        "trends": trends[:15],
        "media": compact_media[:80],
    }


def run_tick(
    data_dir: Path,
    *,
    inject: dict[str, str] | None = None,
    personas: list[PersonaProfile] | None = None,
    stream_mode: str = "live",
    prefetched_stream: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Execute one autonomous ecosystem tick across live streams/seeds, embeddings, personas & ledger."""
    data_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = data_dir / "ledger.jsonl"
    memory_path = data_dir / "memory_graph.json"
    media_store_path = data_dir / "media_store.json"
    state_path = data_dir / "universe_state.json"

    active_personas = personas or DEFAULT_PERSONAS
    personas_by_id = {p.persona_id: p for p in active_personas}

    prev_state = _load_json(state_path, {})
    tick = int(prev_state.get("tick") or 0) + 1
    memory_graph: dict[str, Any] = _load_json(memory_path, {})
    media_list: list[dict[str, Any]] = _load_json(media_store_path, [])
    media_by_id: dict[str, dict[str, Any]] = {m["id"]: m for m in media_list}
    seen_external = {str(m.get("external_key") or "") for m in media_list if m.get("external_key")}

    # 1. Determine incoming stimulus (user injection -> live external streams -> seeds/autonomous synthesis)
    stim: dict[str, str] | None = None
    if inject and inject.get("title"):
        stim = {
            "title": str(inject["title"]).strip(),
            "text": str(inject.get("text") or inject["title"]).strip(),
            "author_id": str(inject.get("author_id") or "external-seed").strip(),
            "source_stream": "manual-inject",
            "external_key": "",
            "source_url": "",
        }
    elif stream_mode == "live":
        candidates = (
            [x for x in prefetched_stream if x.get("external_key") not in seen_external]
            if prefetched_stream is not None
            else poll_realtime_streams(seen_external)
        )
        if candidates:
            stim = candidates[0]

    if stim is None:
        if tick <= len(SEED_STIMULI):
            stim = {**SEED_STIMULI[tick - 1], "source_stream": "seed-stream", "external_key": "", "source_url": ""}
        else:
            stim = {**_synthesize_autonomous_stimulus(tick, media_list), "source_stream": "universe-generator", "external_key": "", "source_url": ""}

    root_id = f"m-t{tick}-{_slug(stim['title'])}"
    if root_id in media_by_id:
        root_id = f"{root_id}-{len(media_list) + 1}"

    root_media = _create_media_node(
        media_id=root_id,
        tick=tick,
        title=stim["title"],
        text=stim["text"],
        author_id=stim["author_id"],
        external_key=stim.get("external_key", ""),
        source_stream=stim.get("source_stream", "seed-stream"),
        source_url=stim.get("source_url", ""),
    )
    media_list.append(root_media)
    media_by_id[root_id] = root_media

    append_event(
        ledger_path,
        tick=tick,
        event_type="MEDIA_INGESTED",
        actor_id=stim["author_id"],
        target_id=root_id,
        data={
            "title": root_media["title"],
            "concepts": root_media["concepts"],
            "source_stream": root_media["source_stream"],
            "external_key": root_media["external_key"],
        },
    )

    # 2. Pick up to 3 artifacts with unevaluated personas (always includes the newly ingested item)
    targets = [root_media]
    backlog = [
        m for m in sorted(media_list, key=lambda x: (x["virality_score"], x["tick"]), reverse=True)
        if m["id"] != root_id and len(m.get("evaluated_by") or []) < len(active_personas)
    ]
    targets.extend(backlog[:2])

    new_remixes: list[dict[str, Any]] = []
    for target in targets:
        evaluated_set = set(target.get("evaluated_by") or [])
        for persona in active_personas:
            if persona.persona_id in evaluated_set or target.get("author_id") == persona.persona_id:
                continue

            ev = evaluate_against_persona(persona, target, memory_graph)
            evaluated_set.add(persona.persona_id)
            target["evaluated_by"] = sorted(evaluated_set)

            if ev["vote"] > 0:
                target["upvotes"] = int(target.get("upvotes") or 0) + 1
            elif ev["vote"] < 0:
                target["downvotes"] = int(target.get("downvotes") or 0) + 1

            append_event(
                ledger_path,
                tick=tick,
                event_type="VOTE_CAST",
                actor_id=persona.persona_id,
                target_id=target["id"],
                data={"vote": ev["vote"], "resonance": ev["resonance"], "cosine_sim": ev["cosine_sim"]},
            )

            if ev["action"] == "REMIX_SPAWNED" and len(new_remixes) < 3:
                r_title, r_text = synthesize_remix(persona, target, ev)
                child_id = f"rx-t{tick}-{persona.persona_id}-{len(media_list) + len(new_remixes) + 1}"
                child = _create_media_node(
                    media_id=child_id,
                    tick=tick,
                    title=r_title,
                    text=r_text,
                    author_id=persona.persona_id,
                    source_stream=f"remix:{persona.persona_id}",
                    parent_id=target["id"],
                    depth=int(target.get("depth") or 0) + 1,
                    parent_vec=target.get("embedding"),
                    actor_vec=persona.embedding,
                )
                target.setdefault("remix_ids", []).append(child_id)
                new_remixes.append(child)
                append_event(
                    ledger_path,
                    tick=tick,
                    event_type="REMIX_SPAWNED",
                    actor_id=persona.persona_id,
                    target_id=child_id,
                    data={"parent_id": target["id"], "title": r_title, "depth": child["depth"]},
                )
            elif ev["action"] == "CRITICAL_ANALYSIS":
                crit = synthesize_critique(persona, target, ev)
                target.setdefault("analyses", []).append(
                    {
                        "tick": tick,
                        "persona_id": persona.persona_id,
                        "handle": persona.handle,
                        "vote": ev["vote"],
                        "resonance": ev["resonance"],
                        "cosine_sim": ev["cosine_sim"],
                        "summary": crit,
                    }
                )
                append_event(
                    ledger_path,
                    tick=tick,
                    event_type="CRITICAL_ANALYSIS",
                    actor_id=persona.persona_id,
                    target_id=target["id"],
                    data={"resonance": ev["resonance"], "summary": crit[:160]},
                )

        _update_virality_metrics(target, personas_by_id)
        if target["trend_state"] in ("EMERGENT_CASCADE", "POLARIZED_SCHISM") and not target.get("trend_announced"):
            target["trend_announced"] = True
            append_event(
                ledger_path,
                tick=tick,
                event_type="TREND_EMERGED",
                actor_id="universe-observer",
                target_id=target["id"],
                data={
                    "trend_state": target["trend_state"],
                    "virality_score": target["virality_score"],
                    "polarization": target["polarization"],
                },
            )

    for rx in new_remixes:
        media_list.append(rx)
        _update_virality_metrics(rx, personas_by_id)

    _write_json(memory_path, memory_graph)
    _write_json(media_store_path, media_list)
    public_state = _build_public_state(
        tick=tick,
        media_list=media_list,
        personas=active_personas,
        memory_graph=memory_graph,
        ledger_path=ledger_path,
    )
    _write_json(state_path, public_state)
    return public_state
