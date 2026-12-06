"""Maya Multiverse Engine: 3 parallel auto-evolving universes, 300+ autonomous agents & Sakshi timeline splitting."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import random
from pathlib import Path
from typing import Any

UNIVERSE_SPECS: dict[str, dict[str, Any]] = {
    "the-delta": {
        "name": "Universe 01 — The Delta",
        "theme": "Resource Scarcity, Trade & Guild Laws",
        "hidden_metric": "Salinity Risk",
        "districts": ["Eastbank", "Mill Ford", "Saltmarsh", "Highridge", "Port Reed", "Ashgrove"],
        "roles": ["Well Tester", "Grain Trader", "Hydrologist", "Guild Warden", "Artisan", "Rumour Broker"],
        "rule_name": "Water Verification Guild",
    },
    "siliconia": {
        "name": "Universe 02 — Siliconia",
        "theme": "AI Colony, Compute Markets & Alignment",
        "hidden_metric": "Model Drift Risk",
        "districts": ["Core-0", "Inference-Bay", "Open-Weights", "Safety-Vault", "Edge-Mesh", "Black-Box"],
        "roles": ["Alignment Auditor", "Compute Broker", "Kernel Builder", "Red-Teamer", "Synthetic Miner", "Leak Amplifier"],
        "rule_name": "Compute Provenance Protocol",
    },
    "agora": {
        "name": "Universe 03 — Agora",
        "theme": "Belief Networks, Viral Rumours & Governance",
        "hidden_metric": "Polarization Risk",
        "districts": ["Commons", "Market-Hall", "Chronicle", "Oracle-Square", "Free-Port", "Citadel"],
        "roles": ["Fact Checker", "Town Crier", "Merchant", "Policy Drafter", "Skeptic", "Viral Agitator"],
        "rule_name": "Civic Evidence Charter",
    },
}

_FIRST = [
    "Aarav", "Bhavna", "Chirag", "Deepa", "Eshan", "Farah", "Gaurav", "Hina",
    "Ishan", "Jaya", "Kabir", "Leela", "Manav", "Naina", "Omkar", "Priya",
    "Rhea", "Samar", "Tara", "Uday", "Vidya", "Zain", "Ananya", "Dev", "Kavya",
]
_LAST = [
    "Menon", "Rao", "Nair", "Patel", "Verma", "Joshi", "Iyer", "Gill",
    "Sen", "Das", "Kapoor", "Bhatt", "Sinha", "Malhotra", "Kulkarni", "Bose",
]


def _make_universe(uid: str, spec: dict[str, Any], agents_count: int, rng: random.Random) -> dict[str, Any]:
    districts = list(spec["districts"])
    roles = list(spec["roles"])
    true_risk = {d: round(rng.uniform(0.18, 0.72), 3) for d in districts}
    agents: list[dict[str, Any]] = []
    for i in range(1, agents_count + 1):
        dist = districts[(i - 1) % len(districts)]
        role = roles[(i - 1) % len(roles)]
        name = f"{_FIRST[(i - 1) % len(_FIRST)]} {_LAST[((i - 1) // len(_FIRST) + i) % len(_LAST)]}"
        belief = round(max(0.05, min(0.95, true_risk[dist] + rng.uniform(-0.25, 0.25))), 3)
        agents.append(
            {
                "agent_id": f"{uid[:3]}-{i:03d}",
                "name": name,
                "role": role,
                "district": dist,
                "belief_risk": belief,
                "energy": round(rng.uniform(55, 95), 1),
                "reputation": round(rng.uniform(0.35, 0.80), 3),
                "influence": round(2.4 if "Amplifier" in role or "Crier" in role or "Auditor" in role else rng.uniform(0.6, 1.6), 2),
                "last_thought": f"Monitoring {dist} conditions.",
            }
        )

    return {
        "universe_id": uid,
        "name": spec["name"],
        "theme": spec["theme"],
        "hidden_metric": spec["hidden_metric"],
        "rule_name": spec["rule_name"],
        "rule_active": False,
        "epoch": 0,
        "districts": districts,
        "true_risk": true_risk,
        "agents": agents,
        "history": [],
        "events": [],
    }


def init_multiverse(agents_per_universe: int = 100, seed: int = 2026) -> dict[str, Any]:
    """Initialize 3 parallel populated universes (default 100 agents each = 300 autonomous beings)."""
    rng = random.Random(seed)
    universes = {
        uid: _make_universe(uid, spec, agents_per_universe, rng)
        for uid, spec in UNIVERSE_SPECS.items()
    }
    state = {
        "version": "maya-matrix-v1",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": seed,
        "total_agents": sum(len(u["agents"]) for u in universes.values()),
        "universes": universes,
    }
    return tick_multiverse_in_memory(state, steps=6, seed=seed)


def step_universe(u: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """Advance one universe by a single autonomous tick."""
    u["epoch"] = int(u.get("epoch") or 0) + 1
    epoch = u["epoch"]
    districts = u["districts"]
    true_risk = u["true_risk"]

    # Subtle natural environmental drift
    for d in districts:
        true_risk[d] = round(max(0.08, min(0.92, true_risk[d] + rng.uniform(-0.03, 0.035))), 3)

    dist_means: dict[str, float] = {}
    for d in districts:
        da = [a for a in u["agents"] if a["district"] == d]
        w_sum = sum(a["influence"] for a in da) or 1.0
        dist_means[d] = sum(a["belief_risk"] * a["influence"] for a in da) / w_sum

    new_events: list[dict[str, Any]] = []
    for a in u["agents"]:
        d = a["district"]
        role = a["role"]
        truth = true_risk[d]
        d_mean = dist_means[d]

        if any(k in role for k in ("Tester", "Auditor", "Fact", "Hydrologist")):
            obs = max(0.0, min(1.0, truth + rng.uniform(-0.05, 0.05)))
            a["belief_risk"] = round(0.62 * obs + 0.38 * a["belief_risk"], 3)
            a["reputation"] = round(min(1.0, a["reputation"] + 0.008), 3)
            a["last_thought"] = f"Verified {d} reading at {obs*100:.0f}%."
        elif any(k in role for k in ("Amplifier", "Agitator", "Broker", "Crier")):
            drift = rng.uniform(-0.08, 0.14) if not u["rule_active"] else rng.uniform(-0.05, 0.05)
            a["belief_risk"] = round(max(0.02, min(0.98, 0.55 * d_mean + 0.45 * a["belief_risk"] + drift)), 3)
            a["last_thought"] = f"Broadcasting {d} alert ({a['belief_risk']*100:.0f}%)."
        else:
            a["belief_risk"] = round(max(0.02, min(0.98, 0.35 * d_mean + 0.65 * a["belief_risk"] + rng.uniform(-0.03, 0.03))), 3)
            a["last_thought"] = f"Adapted to {d} consensus ({a['belief_risk']*100:.0f}%)."

        # Occasional district migration
        if rng.random() < 0.04:
            target_d = rng.choice(districts)
            if target_d != d:
                a["district"] = target_d
                a["last_thought"] = f"Migrated from {d} to {target_d}."

        a["energy"] = round(max(15.0, min(100.0, a["energy"] + rng.uniform(-4.0, 4.2))), 1)

    # Institutional rule emergence if mean risk > 0.45 and not yet active
    avg_truth = sum(true_risk.values()) / len(districts)
    if not u["rule_active"] and epoch >= 4 and avg_truth >= 0.38:
        u["rule_active"] = True
        new_events.append({"epoch": epoch, "type": "LAW_ENACTED", "text": f"Citizens enacted [{u['rule_name']}] to curb unverified panic."})

    # Log 2 vivid sample events per tick
    auditor = rng.choice([a for a in u["agents"] if "Auditor" in a["role"] or "Tester" in a["role"] or "Fact" in a["role"]] or u["agents"])
    new_events.append({"epoch": epoch, "type": "DISCOVERY", "text": f"{auditor['name']} ({auditor['role']}) logged {auditor['district']} metric at {true_risk[auditor['district']]*100:.0f}%."})
    shouter = rng.choice([a for a in u["agents"] if "Amplifier" in a["role"] or "Agitator" in a["role"] or "Crier" in a["role"]] or u["agents"])
    new_events.append({"epoch": epoch, "type": "SIGNAL", "text": f"{shouter['name']} in {shouter['district']}: \"{shouter['last_thought']}\""})

    u["events"] = (u.get("events") or [])[-36:] + new_events

    mean_err = sum(abs(a["belief_risk"] - true_risk[a["district"]]) for a in u["agents"]) / max(1, len(u["agents"]))
    truth_acc = round(max(0.0, 1.0 - mean_err), 3)
    stability = round(sum(a["energy"] for a in u["agents"]) / (len(u["agents"]) * 100.0), 3)

    u["history"] = (u.get("history") or [])[-47:] + [
        {
            "epoch": epoch,
            "truth_accuracy": truth_acc,
            "stability": stability,
            "avg_risk": round(avg_truth, 3),
            "rule_active": u["rule_active"],
        }
    ]
    return u


def tick_multiverse_in_memory(state: dict[str, Any], *, steps: int = 1, seed: int | None = None) -> dict[str, Any]:
    rng = random.Random(seed if seed is not None else int(datetime.now(timezone.utc).timestamp()))
    for _ in range(max(1, steps)):
        for u in state["universes"].values():
            step_universe(u, rng)
    state["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    state["total_agents"] = sum(len(u["agents"]) for u in state["universes"].values())
    return state


def tick_multiverse(state_path: Path, *, steps: int = 1, agents_per_universe: int = 100) -> dict[str, Any]:
    """Load or initialize data/multiverse_state.json, advance by `steps` ticks, and persist."""
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state = tick_multiverse_in_memory(state, steps=steps)
    else:
        state = init_multiverse(agents_per_universe=agents_per_universe)
        if steps > 1:
            state = tick_multiverse_in_memory(state, steps=steps - 1)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return state


def fork_universe_timeline(
    universe: dict[str, Any],
    intervention_type: str,
    target_district: str,
    *,
    steps: int = 12,
    seed: int = 777,
) -> dict[str, Any]:
    """Sakshi / God-Eye Timeline Splitter: compare Timeline A (natural) vs Timeline B (intervened)."""
    u_a = copy.deepcopy(universe)
    u_b = copy.deepcopy(universe)

    if target_district not in u_b["true_risk"]:
        target_district = u_b["districts"][0]

    itype = (intervention_type or "truth_reveal").lower()
    desc = ""
    if itype == "resource_boom":
        u_b["true_risk"][target_district] = round(max(0.08, u_b["true_risk"][target_district] - 0.28), 3)
        for a in u_b["agents"]:
            if a["district"] == target_district:
                a["energy"] = min(100.0, round(a["energy"] + 25.0, 1))
        desc = f"Dropped abundant resources into {target_district} (-28% risk, +25 energy)."
    elif itype == "rumor_anomaly":
        u_b["true_risk"][target_district] = round(min(0.92, u_b["true_risk"][target_district] + 0.25), 3)
        for a in u_b["agents"]:
            if a["district"] == target_district:
                a["belief_risk"] = round(min(0.98, a["belief_risk"] + 0.30), 3)
        desc = f"Seeded high-panic anomaly in {target_district} (+25% risk)."
    elif itype == "rule_decree":
        u_b["rule_active"] = True
        for a in u_b["agents"]:
            a["reputation"] = round(min(1.0, a["reputation"] + 0.10), 3)
        desc = f"Enacted immediate [{u_b['rule_name']}] across all districts."
    else:
        truth = u_b["true_risk"][target_district]
        for a in u_b["agents"]:
            if a["district"] == target_district:
                a["belief_risk"] = truth
        desc = f"Broadcast exact ground-truth reading ({truth*100:.0f}%) to all agents in {target_district}."

    u_b["events"] = (u_b.get("events") or []) + [{"epoch": u_b["epoch"], "type": "DIVINE_INTERVENTION", "text": desc}]

    rng_a = random.Random(seed)
    rng_b = random.Random(seed)
    curve_a: list[dict[str, Any]] = []
    curve_b: list[dict[str, Any]] = []
    for _ in range(steps):
        step_universe(u_a, rng_a)
        step_universe(u_b, rng_b)
        curve_a.append(u_a["history"][-1])
        curve_b.append(u_b["history"][-1])

    end_a, end_b = curve_a[-1], curve_b[-1]
    return {
        "universe_id": universe["universe_id"],
        "intervention": itype,
        "target_district": target_district,
        "description": desc,
        "steps": steps,
        "timeline_a": curve_a,
        "timeline_b": curve_b,
        "divergence": {
            "truth_accuracy_delta": round(end_b["truth_accuracy"] - end_a["truth_accuracy"], 3),
            "stability_delta": round(end_b["stability"] - end_a["stability"], 3),
            "avg_risk_delta": round(end_b["avg_risk"] - end_a["avg_risk"], 3),
        },
    }
