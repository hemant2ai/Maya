"""MiroFish-inspired Scenario Seeder, Grounded Agent Interviewer & What-If Simulator for Maya-Prime."""

from __future__ import annotations

import hashlib
import re
from typing import Any

_ENTITY_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]{2,}(?:\s+[A-Z][a-zA-Z0-9]{2,})?|[A-Z]{2,6})\b")
_STOP_WORDS = {
    "The", "This", "That", "With", "From", "Into", "About", "After", "Before",
    "When", "Where", "What", "Which", "There", "Their", "These", "Those",
    "Could", "Would", "Should", "Will", "Have", "Has", "Had", "They", "Then",
    "India", "Indian", "New", "More", "Most", "Some", "Only", "Also", "Over",
}

_DOMAIN_PROFILES = (
    (
        "Fintech & Regulation",
        re.compile(r"\b(rbi|sebi|upi|crypto|stablecoin|bank|fintech|loan|credit|tax|gst|tariff|market|stock|ipo)\b", re.I),
        "Regulatory & Liquidity Risk",
        ["Retail Investors", "Regulators", "Fintech Founders", "Commercial Banks", "Media & Analysts", "Merchant Guild"],
    ),
    (
        "AI & Startup Launch",
        re.compile(r"\b(ai|llm|agent|startup|saas|gpu|model|open[- ]source|developer|founder|funding|vc)\b", re.I),
        "Adoption & Trust Risk",
        ["Early Builders", "Enterprise Buyers", "Open-Source Devs", "VCs & Angels", "Tech Press", "Skeptics"],
    ),
    (
        "Public Policy & Infrastructure",
        re.compile(r"\b(policy|bill|law|subsidy|ev|climate|water|energy|grid|city|transport|health)\b", re.I),
        "Public Compliance & Supply Risk",
        ["Citizens Hub", "Policy Board", "Local Operators", "Industry Guild", "Watchdogs", "Media Square"],
    ),
)

_PERSONA_ROLES = [
    ("Evidence Auditor", 0.15, "Verify primary sources before reacting"),
    ("Skeptical Trader", 0.35, "Hedge downside risk early"),
    ("Community Organizer", 0.50, "Build consensus rules in Public Square"),
    ("Rumour Amplifier", 0.80, "Spread breaking claims rapidly"),
    ("Independent Researcher", 0.25, "Cross-check neighboring hubs"),
    ("Pragmatic Operator", 0.45, "Protect day-to-day liquidity"),
]


def build_scenario_from_text(text: str, *, title: str = "", seed: int = 2026) -> dict[str, Any]:
    """Extract entities, stakeholder hubs, and heterogeneous personas from any real-world brief."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        raise ValueError("Scenario text cannot be empty.")

    entities: list[str] = []
    seen: set[str] = set()
    for m in _ENTITY_RE.finditer(clean):
        tok = m.group(1).strip()
        if tok in _STOP_WORDS or tok.lower() in seen:
            continue
        seen.add(tok.lower())
        entities.append(tok)
        if len(entities) >= 12:
            break

    domain = "General Collective Scenario"
    risk_label = "Epistemic Uncertainty"
    hubs = ["Core Town", "Market Hub", "Guild Hall", "Outer District", "Port Node", "Media Square"]
    for d_name, pat, r_lbl, d_hubs in _DOMAIN_PROFILES:
        if pat.search(clean):
            domain = d_name
            risk_label = r_lbl
            hubs = list(d_hubs)
            break

    neg_hits = len(re.findall(r"\b(ban|cut|risk|crisis|crash|fine|penalty|shortage|delay|halt|tax|warning)\b", clean, re.I))
    pos_hits = len(re.findall(r"\b(launch|growth|approve|grant|boost|adopt|open|verify|profit|relief)\b", clean, re.I))
    base_tension = round(max(0.20, min(0.85, 0.42 + 0.08 * neg_hits - 0.05 * pos_hits)), 2)

    scenario_id = hashlib.sha256(f"{seed}:{clean}".encode("utf-8")).hexdigest()[:12]
    inferred_title = title.strip() or (clean[:68].rstrip(" .,;:") + ("..." if len(clean) > 68 else ""))

    personas = []
    for i, hub in enumerate(hubs):
        for j, (role_name, bias, goal) in enumerate(_PERSONA_ROLES):
            idx = i * len(_PERSONA_ROLES) + j + 1
            ent_focus = entities[(idx - 1) % len(entities)] if entities else hub
            personas.append(
                {
                    "persona_id": f"sim-{idx:02d}",
                    "role": role_name,
                    "hub": hub,
                    "focus_entity": ent_focus,
                    "skepticism": round(1.0 - bias, 2),
                    "private_goal": f"{goal} around {ent_focus}",
                }
            )

    return {
        "scenario_id": f"scn-{scenario_id}",
        "title": inferred_title,
        "domain": domain,
        "risk_label": risk_label,
        "initial_tension": base_tension,
        "seed": seed,
        "source_excerpt": clean[:400],
        "entities": entities,
        "stakeholder_hubs": hubs,
        "persona_count": len(personas),
        "personas": personas,
    }


def interview_agent(agent: dict[str, Any], question: str, *, portal_data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Answer an interactive user question grounded strictly in the agent's 4-tier memory & ledger."""
    q = (question or "").strip()
    q_low = q.lower()
    name = str(agent.get("name") or agent.get("agent_id") or "Agent")
    town = str(agent.get("settlement") or "Delta")
    occ = str(agent.get("occupation") or "resident").replace("_", " ")
    belief = float(agent.get("local_belief_risk") or 0.0)
    last_dec = agent.get("last_decision") or {}
    episodes = list(agent.get("recent_episodes") or [])
    reflections = list(agent.get("reflections") or [])
    trust_map = agent.get("trust") or {}

    cited: list[str] = []
    for ep in episodes[-4:]:
        cited.extend(str(x) for x in (ep.get("evidence_ids") or []))
    cited = list(dict.fromkeys(cited))[:4]

    if any(k in q_low for k in ("trust", "neighbor", "who", "ally", "friend")):
        ranked = sorted(trust_map.items(), key=lambda kv: float(kv[1]), reverse=True)
        top_str = ", ".join(f"{k} ({float(v):.2f})" for k, v in ranked[:3]) if ranked else "no strong ties yet"
        ans = (
            f"As a {occ} in {town}, my highest trust scores right now are with: {top_str}. "
            f"My current reputation is {agent.get('reputation', 0.5)} with {agent.get('violations', 0)} rule fines."
        )
    elif any(k in q_low for k in ("memory", "remember", "episode", "evidence", "proof", "reflect")):
        latest_ep = episodes[-1]["summary"] if episodes else "No recent episodes recorded."
        latest_ref = reflections[-1] if reflections else "Still synthesizing observations."
        ans = (
            f"My latest memory: \"{latest_ep}\" "
            f"My latest reflection: \"{latest_ref}\" "
            f"(Cited evidence: {', '.join(cited) if cited else 'none'})."
        )
    elif any(k in q_low for k in ("why", "action", "decision", "did you", "vote", "post", "critique")):
        act = str(last_dec.get("action") or "observe").replace("_", " ")
        crit = str(last_dec.get("critique") or "No statement recorded.")
        ans = (
            f"I chose '{act}' in {town} because my local risk estimate is {belief * 100:.0f}%. "
            f"My reasoning: \"{crit}\""
        )
    else:
        goals = ", ".join(agent.get("private_goals") or ["protect local resources"])
        latest_ep = episodes[-1]["summary"] if episodes else "Observing local conditions."
        ans = (
            f"I'm {name} ({occ} in {town}). My goals are: {goals}. "
            f"I currently estimate local risk at {belief * 100:.0f}%. "
            f"Most recent observation: {latest_ep}"
        )

    return {
        "agent_id": agent.get("agent_id", ""),
        "name": name,
        "settlement": town,
        "belief_risk": round(belief, 4),
        "cited_evidence": cited,
        "answer": ans,
    }


def simulate_what_if(portal_data: dict[str, Any], target_settlement: str, shock_delta: float) -> dict[str, Any]:
    """Compute a counterfactual Sakshi shock propagation across the settlement graph."""
    snaps = portal_data.get("snapshots") or []
    graph = portal_data.get("settlement_graph") or {}
    if not snaps:
        return {"target": target_settlement, "shock_delta": shock_delta, "projected_risk": {}}

    latest = snaps[-1]
    base_belief = dict(latest.get("mean_belief_risk") or {})
    projected = dict(base_belief)
    delta = max(-0.5, min(0.5, float(shock_delta)))

    if target_settlement in projected:
        projected[target_settlement] = round(max(0.0, min(1.0, projected[target_settlement] + delta)), 4)
        for nbr, weight in (graph.get(target_settlement) or {}).items():
            if nbr in projected:
                spill = delta * float(weight) * 0.45
                projected[nbr] = round(max(0.0, min(1.0, projected[nbr] + spill)), 4)

    return {
        "target": target_settlement,
        "shock_delta": round(delta, 3),
        "baseline_risk": base_belief,
        "projected_risk": projected,
    }
