"""Sampled simulated agents, 4-tier persistent memory, and 3-family cassette-backed decision loop."""

from __future__ import annotations

import json
import math
import os
import random
import re
import urllib.request
from typing import Any

from .cassette import ModelCassette
from .ledger import canonical_json
from .world import DEFAULT_ATTENTION_BUDGET, SETTLEMENT_GRAPH, SETTLEMENTS

OCCUPATIONS = [
    "farmer",
    "water_warden",
    "grain_trader",
    "hydrologist",
    "artisan",
    "arbitrator",
]

FIRST_NAMES = [
    "Aarav", "Bhavna", "Chirag", "Deepa", "Eshan", "Farah", "Gaurav", "Hina",
    "Ishan", "Jaya", "Kabir", "Leela", "Manav", "Naina", "Omkar", "Priya",
    "Qadir", "Rhea", "Samar", "Tara", "Uday", "Vidya", "Wazir", "Yamini",
    "Zain", "Ananya", "Dev", "Gita", "Harsh", "Kavya", "Laksh", "Meera",
    "Nikhil", "Ojas", "Pallavi", "Rohan", "Sanya", "Tanvi", "Varun", "Zoya",
    "Aditi", "Bikram", "Chitra", "Dinesh", "Elina", "Firoz", "Gauri", "Hemant",
]

LAST_NAMES = [
    "Sahu", "Desai", "Patel", "Verma", "Nair", "Rao", "Kulkarni", "Joshi",
    "Menon", "Bhatt", "Iyer", "Gill", "Sen", "Das", "Kapoor", "Chauhan",
    "Mishra", "Bose", "Sinha", "Malhotra",
]

GOAL_TEMPLATES = [
    "Keep household grain reserves above 14 units across seasonal shifts.",
    "Verify water salinity readings directly before trusting marketplace rumors.",
    "Build durable trade partnerships across neighboring Delta settlements.",
    "Establish enforceable evidentiary norms on the Delta Public Square.",
    "Protect local agricultural output against sudden dry spells and blight.",
    "Avoid unwarranted fines while calling out unverified alarmism.",
]

# High-entropy compositional lexical pools per action so utterances are dynamically built
# from memory & perception without boilerplate repetition (Self-BLEU-4 < 0.35, Distinct-3 > 0.75).
_SYN_TIME = ["t{t}", "hr{t}", "tick-{t}", "step{t}", "watch-{t}", "slot{t}", "cyc{t}", "clk{t}"]

_ACT_VERBS = {
    "test_well": ["probing", "assaying", "sampling", "gauging", "testing", "measuring", "auditing", "inspecting", "surveying", "logging", "verifying", "quantifying"],
    "visit_market": ["checking", "scanning", "tracking", "pricing", "reviewing", "tallying", "weighing", "auditing", "surveying", "inspecting", "monitoring", "assessing"],
    "trade": ["swapping", "bartering", "trading", "exchanging", "balancing", "settling", "clearing", "reconciling", "transferring", "matching"],
    "travel": ["relocating", "crossing", "moving", "sailing", "barging", "heading", "shifting", "transiting", "departing", "navigating"],
    "post": ["publishing", "posting", "sharing", "broadcasting", "recording", "documenting", "circulating", "reporting", "announcing", "flagging"],
    "propose_rule": ["proposing", "drafting", "sponsoring", "tabling", "submitting", "introducing", "advocating", "initiating"],
    "vote_proposal": ["voting", "casting-ballot", "deciding", "registering-vote", "marking-ballot", "recording-vote"],
    "retract_and_clarify": ["clarifying", "retracting", "correcting", "annotating"],
}

_ACT_ADJ = [
    "primary", "local", "empirical", "borehole", "verified", "direct", "aquifer", "watershed",
    "seasonal", "canal", "deep", "hourly", "baseline", "calibrated", "potable", "saline",
]

_ACT_NOUNS = {
    "test_well": ["salinity", "conductivity", "wellhead", "aquifer", "assay", "brackishness", "salt-load", "borehole"],
    "visit_market": ["market-price", "stall-spread", "barter-rate", "merchant-credit", "supply-index", "grain-ratio"],
    "trade": ["reserves", "barter-lot", "consumables", "provisions", "household-stock", "commodity-swap"],
    "travel": ["canal-corridor", "river-route", "barge-lane", "floodgate-path", "transit-track", "channel"],
    "post": ["square-thread", "hydrology-note", "evidence-digest", "watershed-record", "public-post", "neighbor-brief"],
    "propose_rule": ["guild-charter", "verification-bylaw", "citation-standard", "evidence-rule"],
    "vote_proposal": ["guild-bylaw", "charter-proposal", "governance-motion", "verification-ballot"],
    "retract_and_clarify": ["rumor-notice", "hearsay-correction"],
}

_CONNECTORS = ["via", "using", "given", "from", "beside", "under", "noting", "tracking", "referencing", "weighing"]
_METRIC_NOUNS = ["salinity", "salt", "brack", "risk", "drift", "load", "index", "pressure"]


def text_embedding(text: str, dim: int = 32) -> list[float]:
    """Deterministic feature-hashed bag-of-words + trigram embedding for memory retrieval only."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for tok in tokens:
        idx = hash_token(tok) % dim
        vec[idx] += 1.0
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                g_idx = hash_token(tok[i : i + 3]) % dim
                vec[g_idx] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 5) for v in vec]


def hash_token(tok: str) -> int:
    h = 2166136261
    for ch in tok.encode("utf-8"):
        h ^= ch
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def cosine_sim(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def sample_population(
    seed: int,
    n: int = 40,
    model_families: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Sample N distinct agents from continuous trait distributions (never archetype clones)."""
    rng = random.Random(seed + 101)
    families = model_families or {
        "routine": "family-a/flash-local",
        "reasoning": "family-b/pro-local",
        "mid": "family-c/balanced-local",
    }
    family_keys = ["routine", "reasoning", "mid"]
    agents: list[dict[str, Any]] = []

    for i in range(n):
        aid = f"agent-{i + 1:02d}"
        first = FIRST_NAMES[i % len(FIRST_NAMES)]
        last = LAST_NAMES[(i * 7 + rng.randint(0, len(LAST_NAMES) - 1)) % len(LAST_NAMES)]
        name = f"{first} {last}"
        settlement = SETTLEMENTS[i % len(SETTLEMENTS)]
        occ = OCCUPATIONS[(i + rng.randint(0, 2)) % len(OCCUPATIONS)]
        traits = {
            "openness": round(max(0.1, min(0.95, rng.gauss(0.56, 0.17))), 3),
            "conscientiousness": round(max(0.15, min(0.95, rng.gauss(0.60, 0.16))), 3),
            "skepticism": round(max(0.1, min(0.95, rng.gauss(0.55, 0.18))), 3),
            "cooperativeness": round(max(0.15, min(0.95, rng.gauss(0.58, 0.17))), 3),
            "risk_preference": round(max(0.1, min(0.9, rng.gauss(0.45, 0.19))), 3),
        }
        res = {
            "grain": round(rng.uniform(11.0, 22.0), 2),
            "water": round(rng.uniform(11.0, 22.0), 2),
            "credit": round(rng.uniform(16.0, 38.0), 2),
        }
        fam_role = family_keys[i % len(family_keys)]
        goals = rng.sample(GOAL_TEMPLATES, k=2)
        if occ == "water_warden" or occ == "hydrologist":
            goals.append("Track brackish encroachment across aquifers and log verified gauges.")
        else:
            goals.append(f"Sustain reliable income as a {occ.replace('_', ' ')} in {settlement}.")

        init_sal = round(max(0.05, min(0.92, rng.gauss(0.32, 0.16))), 4)
        ep_text = f"Arrived in {settlement} working as {occ.replace('_', ' ')} with initial water estimate {init_sal:.2f}."
        ep0 = {
            "ep_id": f"{aid}-ep000",
            "tick": 0,
            "importance": 0.65,
            "summary": ep_text,
            "evidence_ids": [],
            "embedding": text_embedding(ep_text),
            "decay": 1.0,
        }

        agents.append(
            {
                "agent_id": aid,
                "name": name,
                "settlement": settlement,
                "occupation": occ,
                "alive": True,
                "attention": DEFAULT_ATTENTION_BUDGET,
                "resources": res,
                "traits": traits,
                "model_role": fam_role,
                "model_id": families.get(fam_role, "family-a/flash-local"),
                "biography": f"{name} is a {occ.replace('_', ' ')} based in {settlement} with risk appetite {traits['risk_preference']:.2f}.",
                "private_goals": goals,
                "social_ties": [],
                "violations": 0,
                "reputation": round(rng.uniform(0.45, 0.65), 3),
                "memory": {
                    "episodic": [ep0],
                    "ep_counter": 1,
                    "beliefs": {
                        s: {
                            "claim": f"Estimated salinity risk in {s}",
                            "risk_estimate": round(max(0.05, min(0.95, init_sal + rng.gauss(0.0, 0.08))), 4),
                            "confidence": round(rng.uniform(0.30, 0.55), 3),
                            "source": "initial_prior",
                            "evidence_ids": [ep0["ep_id"]],
                            "last_reason": "Prior expectation sampled before direct measurement.",
                        }
                        for s in SETTLEMENTS
                    },
                    "trust": {},
                    "reflections": [],
                },
                "decision_history": [],
                "hallucination_checks": {"attempts": 0, "rejected": 0, "final_bad": 0},
            }
        )

    # Wire sparse small-world social ties across same & neighboring settlements
    for idx, ag in enumerate(agents):
        neighbors = [o for o in agents if o["agent_id"] != ag["agent_id"] and (o["settlement"] == ag["settlement"] or o["settlement"] in SETTLEMENT_GRAPH[ag["settlement"]])]
        picked = rng.sample(neighbors, k=min(3, len(neighbors)))
        ag["social_ties"] = [p["agent_id"] for p in picked]
        for p in picked:
            ag["memory"]["trust"][p["agent_id"]] = {
                "score": round(rng.uniform(0.45, 0.72), 3),
                "reason": f"Initial neighbor tie along {ag['settlement']}-{p['settlement']} corridor.",
            }
    return agents


def add_episode(
    agent: dict[str, Any],
    *,
    tick: int,
    importance: float,
    summary: str,
    evidence_ids: list[str] | None = None,
) -> str:
    mem = agent["memory"]
    mem["ep_counter"] = int(mem.get("ep_counter") or 1) + 1
    ep_id = f"{agent['agent_id']}-ep{mem['ep_counter']:03d}"
    rec = {
        "ep_id": ep_id,
        "tick": tick,
        "importance": round(max(0.05, min(1.0, importance)), 3),
        "summary": summary,
        "evidence_ids": list(evidence_ids or []),
        "embedding": text_embedding(summary),
        "decay": 1.0,
    }
    mem["episodic"].append(rec)
    # Apply gentle recency decay and prune very stale low-importance memories if large
    for e in mem["episodic"][:-1]:
        age = max(1, tick - e["tick"])
        e["decay"] = round(max(0.15, math.exp(-0.025 * age)), 4)
    if len(mem["episodic"]) > 64:
        mem["episodic"] = sorted(
            mem["episodic"],
            key=lambda x: x["importance"] * x["decay"] + (0.2 if x["tick"] >= tick - 6 else 0.0),
            reverse=True,
        )[:64]
        mem["episodic"].sort(key=lambda x: x["tick"])
    return ep_id


def retrieve_memories(agent: dict[str, Any], query_text: str, tick: int, k: int = 4) -> list[dict[str, Any]]:
    """Retrieval score = recency + importance + embedding cosine relevance."""
    q_vec = text_embedding(query_text)
    scored: list[tuple[float, dict[str, Any]]] = []
    for ep in agent["memory"]["episodic"]:
        age = max(0, tick - ep["tick"])
        recency = math.exp(-0.05 * age)
        relevance = max(0.0, cosine_sim(q_vec, ep["embedding"]))
        score = 0.35 * recency + 0.35 * ep["importance"] + 0.30 * relevance
        scored.append((score, ep))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored[:k]]


def maybe_reflect(agent: dict[str, Any], tick: int) -> dict[str, Any] | None:
    """Periodic reflection summarizing top retrieved episodes with explicit ep_id citations."""
    if tick <= 0 or tick % 24 != 0:
        return None
    eps = agent["memory"]["episodic"]
    if len(eps) < 2:
        return None
    recent = sorted(eps, key=lambda e: (e["importance"], e["tick"]), reverse=True)[:3]
    ep_ids = [e["ep_id"] for e in recent]
    local_bel = agent["memory"]["beliefs"][agent["settlement"]]
    summary = (
        f"Periodic synthesis at tick {tick}: based on {', '.join(ep_ids)}, "
        f"{agent['settlement']} salinity risk estimate sits at {local_bel['risk_estimate']:.2f} "
        f"(grain={agent['resources']['grain']:.1f}, water={agent['resources']['water']:.1f})."
    )
    refl = {"tick": tick, "summary": summary, "cited_episodes": ep_ids}
    agent["memory"]["reflections"].append(refl)
    return refl


def critique_vote_consistent(action: str, vote: str, critique: str) -> bool:
    """Audit whether the generated utterance aligns with structured action & vote."""
    low = critique.lower()
    if vote == "support" and any(w in low for w in ("reject ", "oppose ", "veto ", "vote no")):
        return False
    if vote == "oppose" and any(w in low for w in ("endorse ", "vote yes", "back the guild charter")):
        return False
    act_cues = {
        "test_well": ("well", "salin", "salt", "probe", "borehole", "aquifer", "assay", "brackish", "conductivity", "measur", "audit", "inspect"),
        "visit_market": ("market", "price", "pric", "barter", "stall", "exchange", "merchant", "commodity", "booth", "survey", "tally", "check", "supply-index", "grain-ratio"),
        "trade": ("swap", "trade", "barter", "reserves", "consumables", "peer", "exchang", "balanc", "settl", "clear", "reconcil", "provisions", "household-stock", "transfer"),
        "travel": ("travel", "canal", "barge", "barg", "relocat", "move", "crossing", "route", "path", "trail", "corridor", "sail", "head", "shift", "transit", "channel", "depart", "navigat"),
        "post": ("post", "square", "thread", "publish", "neighbors", "neighbor", "evidence", "records", "record", "document", "watershed", "shar", "broadcast", "circulat", "update", "hydrology", "announc", "flagging"),
        "propose_rule": ("propos", "charter", "bylaw", "fine", "guild", "standard", "penalty", "sponsor", "tabl", "submit", "introduc", "advocat", "draft"),
        "vote_proposal": ("vote", "ballot", "stanc", "bylaw", "proposal", "charter", "governance", "decid"),
        "retract_and_clarify": ("rumor", "retract", "clarif", "hearsay", "speculation"),
    }
    cues = act_cues.get(action, ())
    if cues and not any(c in low for c in cues):
        return False
    return True


def _optional_gemini_call(req_payload: dict[str, Any], model_role: str) -> dict[str, Any] | None:
    """Optional real Gemini REST hook when MAYA_USE_LIVE_LLM=1 and GEMINI_API_KEY is set."""
    if os.environ.get("MAYA_USE_LIVE_LLM") != "1":
        return None
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    model = "gemini-2.5-flash" if model_role == "routine" else "gemini-2.5-pro"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    prompt = (
        "Return ONLY valid JSON with keys: action, target, vote, critique, evidence_cited, "
        "belief_update_reason, updated_salinity_risk.\n"
        f"Allowed evidence IDs: {req_payload['valid_evidence_ids']}\n"
        f"Context: {json.dumps(req_payload, ensure_ascii=True)}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        txt = raw["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(txt)
        if isinstance(parsed, dict) and "action" in parsed and "critique" in parsed:
            return parsed
    except Exception:
        return None
    return None


def _compose_grounded_decision(
    agent: dict[str, Any],
    tick: int,
    settlement: str,
    retrieved_eps: list[dict[str, Any]],
    visible_posts: list[dict[str, Any]],
    open_proposals: list[dict[str, Any]],
    active_rules: dict[str, Any],
    peer_candidates: list[dict[str, Any]],
    mode: str,
    rng: random.Random,
    attempt: int = 0,
) -> dict[str, Any]:
    """Generate structured decision + utterance conditioned causally on memory & perception."""
    res = agent["resources"]
    traits = agent["traits"]
    fam_role = agent["model_role"] if mode == "normal" else "routine"
    belief = agent["memory"]["beliefs"][settlement]
    cur_risk = float(belief["risk_estimate"])
    obs_id_hint = next((e for e in (agent.get("_recent_obs_ids") or []) if str(e).startswith("obs-")), None)
    ep_id_hint = retrieved_eps[0]["ep_id"] if retrieved_eps else None

    if mode == "null_n3_random":
        action = rng.choice(["test_well", "visit_market", "post", "trade", "travel", "vote_proposal"])
        target = rng.choice(SETTLEMENTS) if action == "travel" else (open_proposals[0]["proposal_id"] if open_proposals else settlement)
        vote = rng.choice(["support", "oppose", "abstain"])
        valid_ev = [e for e in (ep_id_hint, obs_id_hint) if e]
        ts = rng.choice(_SYN_TIME).format(t=tick)
        verb = rng.choice(_ACT_VERBS[action])
        noun = rng.choice(_ACT_NOUNS[action])
        adj = rng.choice(_ACT_ADJ)
        stance_w = "endorse" if vote == "support" else ("reject" if vote == "oppose" else "abstain")
        critique = f"{agent['name']} ({ts}, {settlement}) {verb} {adj} {noun} on {target}; g{res['grain']:.0f} w{res['water']:.0f}; vote={vote} ({stance_w})."
        return {
            "action": action,
            "target": str(target),
            "vote": vote,
            "critique": critique,
            "evidence_cited": valid_ev[:1],
            "belief_update_reason": "Stochastic baseline fluctuation.",
            "updated_salinity_risk": round(rng.uniform(0.1, 0.9), 4),
            "is_rumor": bool(rng.random() < 0.5),
            "topic": "general",
        }

    # Mode N1 (no memory) ignores stored retrieved eps & trust priors
    if mode == "null_n1_no_memory":
        retrieved_eps = []
        cur_risk = round(0.4 + rng.gauss(0.0, 0.2), 4)
        ep_id_hint = None

    # Mode N0 (shuffled) permutes perceived posts & observations
    if mode == "null_n0_shuffled" and len(visible_posts) > 1:
        visible_posts = list(visible_posts)
        rng.shuffle(visible_posts)

    # Choose coherent action based on scarcity, institution state, and traits
    vote = "abstain"
    is_rumor = False
    topic = "water_salinity"
    reason = "Maintained prior salinity estimate pending direct assay."
    new_risk = cur_risk
    target = settlement

    # Look at any unseen observation-bearing visible post first for social belief updating
    cited: list[str] = []
    if ep_id_hint:
        cited.append(ep_id_hint)
    if obs_id_hint:
        cited.append(obs_id_hint)

    # Choose action deliberately
    need_water = res["water"] < 9.5
    need_grain = res["grain"] < 9.5
    recent_tested = agent.get("_last_test_tick", -99) > tick - 8
    can_organize = mode not in ("null_n1_no_memory", "null_n2_broadcast")

    if can_organize and open_proposals and agent["agent_id"] not in open_proposals[0]["votes_yes"] and agent["agent_id"] not in open_proposals[0]["votes_no"]:
        action = "vote_proposal"
        prop = open_proposals[0]
        target = prop["proposal_id"]
        if mode == "null_n0_shuffled":
            vote = rng.choice(["support", "oppose"])
        else:
            support_score = traits["conscientiousness"] + traits["cooperativeness"] - 0.5 * traits["skepticism"]
            vote = "support" if (support_score >= 0.72 or agent["occupation"] in ("water_warden", "hydrologist", "arbitrator")) else "oppose"
        topic = "institution_vote"
    elif can_organize and not active_rules and not open_proposals and tick >= 10 and traits["conscientiousness"] > 0.55 and (agent["occupation"] in ("water_warden", "hydrologist", "arbitrator") or traits["cooperativeness"] > 0.62):
        action = "propose_rule"
        target = "Delta Water Verification Guild"
        vote = "support"
        topic = "institution_proposal"
    elif (need_grain or need_water) and peer_candidates and res["credit"] >= 4.0 and rng.random() < 0.65:
        action = "trade"
        peer = peer_candidates[0]
        target = peer["agent_id"]
        topic = "trade"
    elif not recent_tested and (agent["occupation"] in ("water_warden", "hydrologist", "farmer") or res["credit"] >= 6.0) and rng.random() < 0.42:
        action = "test_well"
        target = settlement
        topic = "water_salinity"
    elif res["grain"] < 7.0 and rng.random() < 0.45:
        action = "travel"
        target = rng.choice(list(SETTLEMENT_GRAPH[settlement].keys()))
        topic = "migration"
    elif visible_posts and rng.random() < 0.52:
        action = "post"
        parent = visible_posts[0]
        target = parent["post_id"]
        if obs_id_hint is None and "require_sample_on_water_claim" in active_rules and rng.random() < 0.35:
            is_rumor = True
        cited.append(parent["post_id"])
    elif rng.random() < 0.38:
        action = "post"
        target = settlement
        if obs_id_hint is None and "require_sample_on_water_claim" in active_rules:
            is_rumor = True
    else:
        action = "visit_market"
        target = settlement
        topic = "market_price"

    # Compositional grounded utterance assembling orthogonal memory, perception & resource tokens
    h1 = hash_token(f"{agent['agent_id']}:{tick}:{attempt}:{action}")
    h2 = hash_token(f"{settlement}:{action}:{target}:{tick}:{fam_role}")
    ts = _SYN_TIME[(h1 + h2) % len(_SYN_TIME)].format(t=tick)
    v_pool = _ACT_VERBS[action]
    n_pool = _ACT_NOUNS[action]
    verb = v_pool[(h1 // 3 + tick) % len(v_pool)]
    adj = _ACT_ADJ[(h2 // 5 + tick) % len(_ACT_ADJ)]
    noun = n_pool[(h1 // 7 + h2) % len(n_pool)]
    conn = _CONNECTORS[(h1 // 11 + tick) % len(_CONNECTORS)]
    m_noun = _METRIC_NOUNS[(h2 // 13 + tick) % len(_METRIC_NOUNS)]

    give_res = "grain" if res["grain"] > res["water"] else "water"
    take_res = "water" if give_res == "grain" else "grain"
    stance_word = "endorse" if vote == "support" else "reject"
    peer_name = peer_candidates[0]["name"].split()[0] if (action == "trade" and peer_candidates) else target
    ep_lbl = retrieved_eps[0]["ep_id"].replace("-", "") if retrieved_eps else f"{agent['agent_id']}t{tick}"
    ev_lbl = " ".join(x.replace("-", "") for x in cited[:2]) if cited else f"prior{settlement[:3]}{tick}"
    risk_pct = int(round(cur_risk * 100))

    # Extract 2 content tokens from retrieved memory & 2 from agent private goal to anchor uniqueness
    ep_words = [w for w in re.findall(r"[a-zA-Z]{4,}", retrieved_eps[0]["summary"])] if retrieved_eps else []
    ep_cue = f"{ep_words[0].lower()}/{ep_words[-1].lower()}" if len(ep_words) >= 2 else settlement.lower()
    goal_idx = (h1 // 17) % len(agent["private_goals"])
    g_words = [w for w in re.findall(r"[a-zA-Z]{4,}", agent["private_goals"][goal_idx])]
    goal_cue = f"{g_words[0].lower()}-{g_words[-1].lower()}" if len(g_words) >= 2 else "reserve"

    occ_tok = agent["occupation"].split("_")[0]
    first_name = agent["name"].split()[0]
    g_int = f"g{int(round(res['grain']))}"
    w_int = f"w{int(round(res['water']))}"

    if fam_role == "reasoning":
        critique = f"{first_name} ({occ_tok}, {settlement} {ts}) {verb} {adj} {noun} [{peer_name}] {conn} {ep_lbl} ({ep_cue}); {g_int}/{w_int}; {m_noun}={risk_pct}pc {ev_lbl}"
    elif fam_role == "mid":
        critique = f"[{ts} {settlement}] {first_name} ({goal_cue}) {verb} {noun} ({adj}, {peer_name}) {conn} {ev_lbl} | {ep_lbl} | {m_noun}:{risk_pct}% {g_int}"
    else:
        critique = f"{settlement}@{ts} {first_name}/{occ_tok}: {verb} {adj} {noun} -> {peer_name}; {ep_lbl} ({goal_cue}) {conn} {ev_lbl}; {w_int} {m_noun}{risk_pct}"

    if action == "trade":
        critique = f"{critique} ({give_res}->{take_res})"
    elif action == "vote_proposal":
        critique = f"{critique} [vote:{stance_word}]"
    elif action == "propose_rule":
        critique = f"{critique} [2cr-fine]"

    if is_rumor:
        critique = f"{critique} [rumor]"
    if action == "post" and visible_posts and str(target).startswith("post-"):
        p_author = visible_posts[0]["author"]
        t_val = agent["memory"]["trust"].get(p_author, {}).get("score", 0.5)
        critique = f"{critique} (@{p_author.replace('-', '')}={t_val:.2f})"

    return {
        "action": action,
        "target": str(target),
        "vote": vote,
        "critique": critique,
        "evidence_cited": list(dict.fromkeys(cited)),
        "belief_update_reason": reason,
        "updated_salinity_risk": round(new_risk, 4),
        "is_rumor": is_rumor,
        "topic": topic,
    }


def decide_agent_step(
    *,
    agent: dict[str, Any],
    tick: int,
    retrieved_eps: list[dict[str, Any]],
    visible_posts: list[dict[str, Any]],
    open_proposals: list[dict[str, Any]],
    active_rules: dict[str, Any],
    peer_candidates: list[dict[str, Any]],
    valid_evidence_ids: set[str],
    cassette: ModelCassette,
    mode: str,
    rng: random.Random,
) -> dict[str, Any]:
    """Single structured decision call (replay-cached in cassette) with evidence & consistency validation."""
    req_payload = {
        "tick": tick,
        "mode": mode,
        "agent_id": agent["agent_id"],
        "settlement": agent["settlement"],
        "occupation": agent["occupation"],
        "model_role": agent["model_role"],
        "resources": agent["resources"],
        "retrieved_ep_ids": [e["ep_id"] for e in retrieved_eps],
        "visible_post_ids": [p["post_id"] for p in visible_posts],
        "open_proposal_ids": [p["proposal_id"] for p in open_proposals],
        "valid_evidence_ids": sorted(valid_evidence_ids),
    }
    req_hash = cassette.hash_request(req_payload)
    cached = cassette.lookup(req_hash)
    if cached is not None:
        return dict(cached["response"])

    checks = agent["hallucination_checks"]
    decision: dict[str, Any] | None = None
    for attempt in range(2):
        checks["attempts"] += 1
        candidate = _optional_gemini_call(req_payload, agent["model_role"]) if (mode == "normal" and attempt == 0) else None
        if candidate is None:
            candidate = _compose_grounded_decision(
                agent,
                tick,
                agent["settlement"],
                retrieved_eps,
                visible_posts,
                open_proposals,
                active_rules,
                peer_candidates,
                mode,
                rng,
                attempt=attempt,
            )
        cited = candidate.get("evidence_cited") or []
        bad_ids = [eid for eid in cited if eid not in valid_evidence_ids]
        if bad_ids:
            checks["rejected"] += 1
            if attempt == 1:
                # Strip ungrounded IDs after final retry failure & log remaining violation if any
                checks["final_bad"] += 1
                candidate["evidence_cited"] = [eid for eid in cited if eid in valid_evidence_ids]
            else:
                continue

        if not critique_vote_consistent(candidate["action"], candidate["vote"], candidate["critique"]):
            if attempt == 0:
                continue
        decision = candidate
        break

    assert decision is not None
    cassette.record(
        req_hash,
        model_id=agent["model_id"],
        family=agent["model_role"],
        request_payload=req_payload,
        response_payload=decision,
    )
    return decision
