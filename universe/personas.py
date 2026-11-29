"""Autonomous simulated personas, cognitive biases & evolving memory graphs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .embeddings import cosine_similarity, embed_text


@dataclass
class PersonaProfile:
    persona_id: str
    handle: str
    archetype: str
    ideology_text: str
    biases: dict[str, float]
    behavior_weights: dict[str, float]
    color: str
    embedding: list[float] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.embedding:
            self.embedding = embed_text(self.ideology_text)


DEFAULT_PERSONAS: list[PersonaProfile] = [
    PersonaProfile(
        persona_id="nova-7",
        handle="@Nova7_Accel",
        archetype="Accelerationist Futurist",
        ideology_text="ai autonomous agents orbital space fusion biotech silicon chips compute exponential growth abundance",
        biases={"confirmation": 0.85, "contrarian": -0.30, "bandwagon": 0.45, "skepticism": 0.12},
        behavior_weights={"vote": 0.35, "critique": 0.25, "remix": 0.40},
        color="#38bdf8",
    ),
    PersonaProfile(
        persona_id="kaelen-vex",
        handle="@Kaelen_Auditor",
        archetype="Adversarial Skeptic",
        ideology_text="risk hype audit bubble failure contradiction verification bias skepticism collapse proof evidence",
        biases={"confirmation": 0.35, "contrarian": 0.82, "bandwagon": -0.55, "skepticism": 0.92},
        behavior_weights={"vote": 0.25, "critique": 0.60, "remix": 0.15},
        color="#f87171",
    ),
    PersonaProfile(
        persona_id="lyra-remix",
        handle="@Lyra_Memetic",
        archetype="Memetic Synthesizer",
        ideology_text="viral remix art music story myth culture narrative simulation universe mind consciousness",
        biases={"confirmation": 0.50, "contrarian": 0.25, "bandwagon": 0.35, "skepticism": 0.25},
        behavior_weights={"vote": 0.20, "critique": 0.20, "remix": 0.60},
        color="#a855f7",
    ),
    PersonaProfile(
        persona_id="orin-ledger",
        handle="@Orin_Archivist",
        archetype="Protocol & Institutional Historian",
        ideology_text="ledger protocol hash decentralized memory institutional trust market governance history structure",
        biases={"confirmation": 0.55, "contrarian": 0.15, "bandwagon": -0.20, "skepticism": 0.62},
        behavior_weights={"vote": 0.30, "critique": 0.50, "remix": 0.20},
        color="#22c55e",
    ),
    PersonaProfile(
        persona_id="sable-drift",
        handle="@Sable_Counter",
        archetype="Counter-Culture Catalyst",
        ideology_text="underground experiment weird simulation anomaly reality glitch fringe independent art autonomous",
        biases={"confirmation": 0.40, "contrarian": 0.78, "bandwagon": -0.75, "skepticism": 0.50},
        behavior_weights={"vote": 0.25, "critique": 0.30, "remix": 0.45},
        color="#fb923c",
    ),
    PersonaProfile(
        persona_id="echo-pulse",
        handle="@Echo_Velocity",
        archetype="Emergent Crowd Amplifier",
        ideology_text="viral trending market hype breaking consensus breakout attention momentum crowd velocity",
        biases={"confirmation": 0.45, "contrarian": -0.50, "bandwagon": 0.90, "skepticism": 0.15},
        behavior_weights={"vote": 0.55, "critique": 0.15, "remix": 0.30},
        color="#eab308",
    ),
]


def evaluate_against_persona(
    persona: PersonaProfile,
    media: dict[str, Any],
    memory_graph: dict[str, Any],
) -> dict[str, Any]:
    """Compute resonance, novelty, bias reaction, and deterministic behavior choice."""
    m_vec = media.get("embedding") or embed_text(media.get("text", ""))
    sim = cosine_similarity(persona.embedding, m_vec)

    # Check author trust & concept familiarity from the persona's memory graph
    p_mem = memory_graph.setdefault(persona.persona_id, {"seen_ids": [], "trust": {}, "concept_hits": {}})
    seen_ids: list[str] = p_mem.setdefault("seen_ids", [])
    trust_map: dict[str, float] = p_mem.setdefault("trust", {})
    concept_hits: dict[str, int] = p_mem.setdefault("concept_hits", {})

    author = str(media.get("author_id") or "external")
    author_trust = float(trust_map.get(author, 0.5))
    repetition = 0.0
    for c in media.get("concepts") or []:
        repetition += min(0.3, concept_hits.get(c, 0) * 0.03)
    novelty = max(0.05, min(1.0, 1.0 - repetition))

    votes_up = int(media.get("upvotes") or 0)
    votes_down = int(media.get("downvotes") or 0)
    crowd_signal = max(-1.0, min(1.0, (votes_up - votes_down) / 5.0))

    conf_bias = persona.biases.get("confirmation", 0.5)
    contra_bias = persona.biases.get("contrarian", 0.0)
    bandwagon_bias = persona.biases.get("bandwagon", 0.0)
    skept_bias = persona.biases.get("skepticism", 0.3)

    resonance = (
        sim * (1.0 + conf_bias * 0.5)
        + (author_trust - 0.5) * 0.45
        + crowd_signal * bandwagon_bias * 0.55
        - abs(crowd_signal) * max(0.0, contra_bias) * 0.25
        + novelty * 0.22
    )
    resonance = round(max(-1.0, min(1.0, resonance)), 4)

    # Decide vote polarity
    vote = 1 if resonance >= 0.14 else (-1 if resonance <= -0.05 or (skept_bias > 0.7 and sim < 0.18) else 0)
    if vote == 0:
        vote = 1 if (author_trust > 0.65 and contra_bias < 0.5) else -1

    # Decide primary expressive action based on behavior weights + resonance extremes
    if media.get("depth", 0) < 3 and resonance >= 0.28 and persona.behavior_weights.get("remix", 0) >= 0.25:
        action = "REMIX_SPAWNED"
    elif skept_bias >= 0.55 or resonance <= 0.05 or contra_bias >= 0.6:
        action = "CRITICAL_ANALYSIS"
    elif persona.behavior_weights.get("remix", 0) >= 0.45 and resonance >= 0.16:
        action = "REMIX_SPAWNED"
    else:
        action = "CRITICAL_ANALYSIS" if abs(resonance) > 0.2 else "VOTE_ONLY"

    # Record encounter into persona memory graph & adjust peer trust
    if media["id"] not in seen_ids:
        seen_ids.append(media["id"])
        if len(seen_ids) > 100:
            del seen_ids[:-100]
    for c in media.get("concepts") or []:
        concept_hits[c] = int(concept_hits.get(c, 0)) + 1
    if author != persona.persona_id:
        delta = 0.06 if vote > 0 else -0.05
        trust_map[author] = round(max(0.05, min(0.99, author_trust + delta)), 4)

    return {
        "persona_id": persona.persona_id,
        "handle": persona.handle,
        "archetype": persona.archetype,
        "cosine_sim": round(sim, 4),
        "novelty": round(novelty, 4),
        "author_trust": round(author_trust, 4),
        "resonance": resonance,
        "vote": vote,
        "action": action,
    }


def synthesize_critique(persona: PersonaProfile, media: dict[str, Any], eval_res: dict[str, Any]) -> str:
    concepts = ", ".join(media.get("concepts") or ["discourse"])
    sim = eval_res["cosine_sim"]
    res = eval_res["resonance"]
    if eval_res["vote"] < 0 or persona.biases.get("skepticism", 0) >= 0.7:
        return (
            f"[{persona.archetype}] Audited [{concepts}] (cos={sim:+.2f}, res={res:+.2f}): "
            f"Flags confirmation risk & unverified assumptions in \"{media['title'][:58]}\"; demands empirical replication before amplification."
        )
    return (
        f"[{persona.archetype}] Evaluated [{concepts}] (cos={sim:+.2f}, res={res:+.2f}): "
        f"High structural alignment via memory trust ({eval_res['author_trust']:.2f}); reinforces downstream cascade."
    )


def synthesize_remix(persona: PersonaProfile, media: dict[str, Any], eval_res: dict[str, Any]) -> tuple[str, str]:
    concepts = " + ".join(media.get("concepts") or ["synthetic_signal"])
    title = f"Remix[{persona.handle}]: {media['title'][:64]}"
    if persona.persona_id == "lyra-remix":
        body = (
            f"Memetic mutation of '{media['title']}': reframed through {concepts} as a self-fulfilling narrative loop "
            f"(resonance={eval_res['resonance']:+.2f}, novelty={eval_res['novelty']:.2f})."
        )
    elif persona.persona_id == "nova-7":
        body = (
            f"Accelerationist thesis extension of '{media['title']}': scaling compute/infra implications across {concepts} "
            f"ahead of consensus."
        )
    elif persona.persona_id == "sable-drift":
        body = (
            f"Counter-culture inversion of '{media['title']}': what if the fringe edge of {concepts} undermines centralized gatekeepers?"
        )
    else:
        body = (
            f"Protocol synthesis by {persona.handle} branching from '{media['title']}' across {concepts} "
            f"(lineage gen {int(media.get('depth', 0)) + 1})."
        )
    return title, body
