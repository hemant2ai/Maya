"""Autonomous multi-agent simulation engine: embeddings, evaluations, remixes & emergent trends."""

from __future__ import annotations

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .consensus import run_cross_shard_consensus, validate_and_anchor_block
from .dag_ledger import append_dag_node, get_shard_tips, read_all_shards, verify_dag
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


def _plain_thought(raw: str) -> str:
    return re.sub(r"^\[[^\]]+\][^:]*:\s*", "", str(raw or "")).strip()


def _build_public_state(
    *,
    tick: int,
    media_list: list[dict[str, Any]],
    personas: list[PersonaProfile],
    memory_graph: dict[str, Any],
    ledger_path: Path,
    dag_dir: Path,
    blocks_path: Path,
    consensus_res: dict[str, Any],
) -> dict[str, Any]:
    chain_ok, total_events, chain_msg = verify_ledger(ledger_path)
    ledger_events = read_ledger(ledger_path)
    dag_ok, dag_meta = verify_dag(dag_dir)
    all_shards = read_all_shards(dag_dir)
    shard_summaries = [
        {
            "shard_id": sid,
            "height": len(nodes),
            "head_hash": nodes[-1]["node_hash"] if nodes else "",
            "last_event": nodes[-1]["event_type"] if nodes else "",
        }
        for sid, nodes in sorted(all_shards.items())
    ]
    recent_dag_nodes = sorted(
        [n for nodes in all_shards.values() for n in nodes],
        key=lambda x: (x["tick"], x["shard_seq"]),
        reverse=True,
    )[:36]
    blocks = _load_json(blocks_path, [])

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
    friendly_meta = {
        "nova-7": ("Nova", "Tech Optimist", "Curious & Optimistic"),
        "kaelen-vex": ("Kaelen", "Fact-Checker", "Alert & Skeptical"),
        "lyra-remix": ("Lyra", "Story Remixer", "Creative & Playful"),
        "orin-ledger": ("Orin", "Historian", "Steady & Analytical"),
        "sable-drift": ("Sable", "Rebel Thinker", "Independent"),
        "echo-pulse": ("Echo", "Trend Spotter", "Momentum-Driven"),
    }
    agent_pulse = []
    for p in personas:
        pmem = memory_graph.get(p.persona_id, {})
        fname, frole, fmood = friendly_meta.get(p.persona_id, (p.persona_id, p.archetype, "Observing"))
        trust_peers = {k: v for k, v in (pmem.get("trust") or {}).items() if k in persona_ids}
        best_ally_id = max(trust_peers, key=lambda k: trust_peers[k]) if trust_peers else ""
        best_ally = friendly_meta.get(best_ally_id, (best_ally_id, "", ""))[0] if best_ally_id else "Still exploring"

        # Find latest natural thought/action from media analyses or remixes
        latest_thought = f"Scanning new stories across {fname}'s interests."
        latest_topic = ""
        ups_by_p, downs_by_p, rx_by_p = 0, 0, 0
        for m in media_list:
            if m.get("author_id") == p.persona_id and m.get("parent_id"):
                rx_by_p += 1
            for a in m.get("analyses") or []:
                if a.get("persona_id") == p.persona_id:
                    if a.get("vote", 0) > 0:
                        ups_by_p += 1
                    else:
                        downs_by_p += 1
        for m in compact_media:
            if m.get("author_id") == p.persona_id and m.get("parent_id"):
                latest_thought = f'Remixed "{m["title"][:60]}": {m["text"][:110]}'
                latest_topic = m["title"]
                break
            hit = next((a for a in (m.get("analyses") or []) if a.get("persona_id") == p.persona_id), None)
            if hit:
                latest_thought = _plain_thought(hit["summary"])
                latest_topic = m["title"]
                break

        agent_pulse.append(
            {
                "persona_id": p.persona_id,
                "friendly_name": fname,
                "role_plain": frole,
                "mood": fmood,
                "color": p.color,
                "latest_thought": latest_thought,
                "latest_topic": latest_topic,
                "ups": ups_by_p,
                "downs": downs_by_p,
                "remixes": rx_by_p,
                "best_ally": best_ally,
            }
        )
        personas_out.append(
            {
                "persona_id": p.persona_id,
                "handle": p.handle,
                "archetype": p.archetype,
                "friendly_name": fname,
                "role_plain": frole,
                "ideology_text": p.ideology_text,
                "biases": p.biases,
                "behavior_weights": p.behavior_weights,
                "color": p.color,
                "seen_count": len(pmem.get("seen_ids") or []),
                "top_concepts": sorted((pmem.get("concept_hits") or {}).items(), key=lambda x: x[1], reverse=True)[:4],
                "trust": pmem.get("trust") or {},
            }
        )

    simple_feed = []
    for m in compact_media[:25]:
        src_label = (
            "Hacker News" if m.get("source_stream") == "hackernews"
            else ("arXiv AI Research" if str(m.get("source_stream") or "").startswith("arxiv")
                  else (f"Remix by {friendly_meta.get(m.get('author_id'), (m.get('author_id'),))[0]}" if m.get("parent_id")
                        else "Maya Seed Topic"))
        )
        reactions = []
        for a in (m.get("analyses") or [])[:4]:
            aname = friendly_meta.get(a.get("persona_id"), (a.get("handle"), ""))[0]
            reactions.append(
                {
                    "agent": aname,
                    "persona_id": a.get("persona_id"),
                    "stance": "Liked" if a.get("vote", 0) > 0 else "Questioned",
                    "say": _plain_thought(a.get("summary", "")),
                }
            )
        plain_status = (
            "Going Viral" if m.get("trend_state") == "EMERGENT_CASCADE"
            else ("Debated" if m.get("trend_state") == "POLARIZED_SCHISM"
                  else ("Under Question" if m.get("trend_state") == "DISPUTED_CLAIM" else "Gaining Interest"))
        )
        simple_feed.append(
            {
                "id": m["id"],
                "tick": m["tick"],
                "title": m["title"],
                "summary": m["text"],
                "source_label": src_label,
                "source_url": m.get("source_url") or "",
                "plain_status": plain_status,
                "likes": m["upvotes"],
                "skeptics": m["downvotes"],
                "remixes": len(m.get("remix_ids") or []),
                "reactions": reactions,
            }
        )

    return {
        "universe_name": "Maya (Autonomous Synthetic Reality)",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tick": tick,
        "ledger": {
            "verified": chain_ok,
            "total_events": total_events,
            "message": chain_msg,
            "recent_events": ledger_events[-40:][::-1],
        },
        "dag": {
            "verified": dag_ok,
            "total_shards": dag_meta.get("total_shards", len(shard_summaries)),
            "total_nodes": dag_meta.get("total_nodes", 0),
            "total_edges": dag_meta.get("total_edges", 0),
            "message": dag_meta.get("message", ""),
            "consensus_root": consensus_res.get("consensus_root", ""),
            "finalized_count": consensus_res.get("finalized_count", 0),
            "latest_block_root": blocks[-1]["block_root"] if blocks else "",
            "shards": shard_summaries,
            "recent_nodes": recent_dag_nodes,
            "certificates": consensus_res.get("certificates", [])[:15],
            "state_blocks": blocks[-15:][::-1],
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
        "agent_pulse": agent_pulse,
        "simple_feed": simple_feed,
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
    dag_dir = data_dir / "dag_shards"
    blocks_path = data_dir / "consensus_blocks.json"
    memory_path = data_dir / "memory_graph.json"
    media_store_path = data_dir / "media_store.json"
    state_path = data_dir / "universe_state.json"

    active_personas = personas or DEFAULT_PERSONAS
    personas_by_id = {p.persona_id: p for p in active_personas}
    validator_ids = [p.persona_id for p in active_personas]

    prev_state = _load_json(state_path, {})
    tick = int(prev_state.get("tick") or 0) + 1
    memory_graph: dict[str, Any] = _load_json(memory_path, {})
    media_list: list[dict[str, Any]] = _load_json(media_store_path, [])
    media_by_id: dict[str, dict[str, Any]] = {m["id"]: m for m in media_list}
    seen_external = {str(m.get("external_key") or "") for m in media_list if m.get("external_key")}

    pre_tips = get_shard_tips(dag_dir)
    all_existing_shards = read_all_shards(dag_dir)
    known_hashes: set[str] = {str(n["node_hash"]) for nodes in all_existing_shards.values() for n in nodes}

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

    root_dag_node = append_dag_node(
        dag_dir,
        shard_id="global-stream",
        tick=tick,
        event_type="MEDIA_INGESTED",
        actor_id=stim["author_id"],
        target_id=root_id,
        cross_parents=[h for sid, h in sorted(pre_tips.items()) if sid != "global-stream"][:2],
        data={
            "title": root_media["title"],
            "concepts": root_media["concepts"],
            "source_stream": root_media["source_stream"],
        },
    )
    known_hashes.add(root_dag_node["node_hash"])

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
            "dag_node": root_dag_node["node_hash"],
        },
    )

    # 2. Pick up to 3 artifacts with unevaluated personas (always includes newly ingested item)
    targets = [root_media]
    backlog = [
        m for m in sorted(media_list, key=lambda x: (x["virality_score"], x["tick"]), reverse=True)
        if m["id"] != root_id and len(m.get("evaluated_by") or []) < len(active_personas)
    ]
    targets.extend(backlog[:2])

    # Pre-seed per-persona memory buckets so concurrent shard threads operate independently
    for p in active_personas:
        memory_graph.setdefault(p.persona_id, {"seen_ids": [], "trust": {}, "concept_hits": {}})

    # Track target-to-source DAG node anchor when available
    node_by_target: dict[str, str] = {root_id: root_dag_node["node_hash"]}
    for nodes in all_existing_shards.values():
        for n in nodes:
            if n.get("target_id") and n.get("event_type") in ("MEDIA_INGESTED", "REMIX_SPAWNED"):
                node_by_target[str(n["target_id"])] = str(n["node_hash"])

    def _run_persona_shard(persona: PersonaProfile) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Execute all target evaluations & shard DAG commits concurrently for one persona."""
        shard_mem = {persona.persona_id: memory_graph[persona.persona_id]}
        actions: list[dict[str, Any]] = []
        dag_vertices: list[dict[str, Any]] = []
        for target in targets:
            evaluated_set = set(target.get("evaluated_by") or [])
            if persona.persona_id in evaluated_set or target.get("author_id") == persona.persona_id:
                continue
            ev = evaluate_against_persona(persona, target, shard_mem)
            anchor = node_by_target.get(target["id"], root_dag_node["node_hash"])
            v = append_dag_node(
                dag_dir,
                shard_id=persona.persona_id,
                tick=tick,
                event_type=ev["action"] if ev["action"] != "VOTE_ONLY" else "VOTE_CAST",
                actor_id=persona.persona_id,
                target_id=target["id"],
                cross_parents=[anchor],
                data={"vote": ev["vote"], "resonance": ev["resonance"], "cosine_sim": ev["cosine_sim"]},
            )
            dag_vertices.append(v)
            actions.append({"target_id": target["id"], "ev": ev, "dag_hash": v["node_hash"]})
        return actions, dag_vertices

    proposed_vertices: list[dict[str, Any]] = [root_dag_node]
    with ThreadPoolExecutor(max_workers=max(1, len(active_personas))) as pool:
        shard_results = list(pool.map(_run_persona_shard, active_personas))

    new_remixes: list[dict[str, Any]] = []
    for persona, (actions, vertices) in zip(active_personas, shard_results):
        proposed_vertices.extend(vertices)
        for act in actions:
            target = media_by_id[act["target_id"]]
            ev = act["ev"]
            evaluated_set = set(target.get("evaluated_by") or [])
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
                data={"vote": ev["vote"], "resonance": ev["resonance"], "dag_node": act["dag_hash"]},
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
                    data={"parent_id": target["id"], "title": r_title, "depth": child["depth"], "dag_node": act["dag_hash"]},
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
                    data={"resonance": ev["resonance"], "summary": crit[:160], "dag_node": act["dag_hash"]},
                )

    for target in targets:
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

    # 3. Cross-Shard Validator Quorum Consensus & State-Root Block Validation Hooks
    consensus_res = run_cross_shard_consensus(proposed_vertices, validator_ids, known_hashes)
    append_event(
        ledger_path,
        tick=tick,
        event_type="STATE_ROOT_ANCHORED",
        actor_id="validator-quorum",
        target_id=f"tick-{tick}",
        data={
            "consensus_root": consensus_res["consensus_root"],
            "finalized_certs": consensus_res["finalized_count"],
            "total_proposed": consensus_res["total_proposed"],
        },
    )
    validate_and_anchor_block(
        tick=tick,
        dag_dir=dag_dir,
        ledger_path=ledger_path,
        blocks_path=blocks_path,
        consensus_res=consensus_res,
    )

    _write_json(memory_path, memory_graph)
    _write_json(media_store_path, media_list)
    public_state = _build_public_state(
        tick=tick,
        media_list=media_list,
        personas=active_personas,
        memory_graph=memory_graph,
        ledger_path=ledger_path,
        dag_dir=dag_dir,
        blocks_path=blocks_path,
        consensus_res=consensus_res,
    )
    _write_json(state_path, public_state)
    return public_state
