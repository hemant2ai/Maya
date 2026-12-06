"""MiroFish-inspired Scenario Seeder, Grounded Agent Interviewer & What-If Simulator for Maya-Prime."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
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
    ("Evidence Auditor", 0.25, 1.8, 0.70, "Verify primary sources before reacting"),
    ("Investigative Journalist", 0.35, 2.8, 0.55, "Expose hidden trade-offs & fact-check claims"),
    ("Viral Influencer", 0.75, 3.2, 0.35, "Amplify dramatic angles for maximum reach"),
    ("Skeptical Trader", 0.30, 1.4, 0.65, "Hedge downside risk early"),
    ("Retail Participant", 0.55, 0.9, 0.30, "Follow trusted peers & protect savings"),
    ("Policy Wonk", 0.40, 1.6, 0.60, "Check regulatory & compliance feasibility"),
    ("Early Adopter", 0.80, 1.3, 0.40, "Test new tools & champion upside"),
    ("Senior Engineer", 0.45, 1.5, 0.60, "Audit technical architecture & edge cases"),
    ("Student / Fresher", 0.65, 0.8, 0.25, "Look for learning & career opportunities"),
    ("Founder / Operator", 0.70, 2.0, 0.50, "Ship fast & adapt to market feedback"),
    ("VC / Angel", 0.60, 2.2, 0.55, "Evaluate defensibility & macro tailwinds"),
    ("SME Owner", 0.35, 1.2, 0.65, "Protect day-to-day margins & cash flow"),
    ("Community Organizer", 0.50, 1.9, 0.45, "Build consensus rules in Public Square"),
    ("Rumour Amplifier", 0.85, 2.5, 0.25, "Spread breaking claims rapidly"),
    ("Whistleblower", 0.20, 2.1, 0.75, "Flag unaddressed risks & conflicts"),
    ("Independent Researcher", 0.30, 1.7, 0.65, "Cross-check neighboring hubs"),
    ("Pragmatic Operator", 0.45, 1.1, 0.50, "Protect day-to-day liquidity"),
    ("Silent Lurker", 0.50, 0.4, 0.40, "Observe sentiment before committing"),
]

_FIRST = ["Aarav", "Bhavna", "Chirag", "Deepa", "Eshan", "Farah", "Gaurav", "Hina", "Ishan", "Jaya", "Kabir", "Leela", "Manav", "Naina", "Omkar", "Priya", "Rhea", "Samar", "Tara", "Uday", "Vidya", "Zain", "Ananya", "Dev"]
_LAST = ["Mehta", "Rao", "Nair", "Patel", "Verma", "Menon", "Joshi", "Iyer", "Gill", "Sen", "Das", "Kapoor", "Bhatt", "Sinha", "Malhotra", "Kulkarni"]


def build_scenario_from_text(text: str, *, title: str = "", seed: int = 2026, num_agents: int = 120) -> dict[str, Any]:
    """Extract entities, stakeholder hubs, and scalable heterogeneous personas from any real-world brief."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        raise ValueError("Scenario text cannot be empty.")

    target_agents = max(12, min(2000, int(num_agents or 120)))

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

    scenario_id = hashlib.sha256(f"{seed}:{target_agents}:{clean}".encode("utf-8")).hexdigest()[:12]
    inferred_title = title.strip() or (clean[:68].rstrip(" .,;:") + ("..." if len(clean) > 68 else ""))

    personas = []
    for idx in range(1, target_agents + 1):
        hub = hubs[(idx - 1) % len(hubs)]
        role_name, bias, infl, stub, goal = _PERSONA_ROLES[((idx - 1) // len(hubs) + (idx - 1)) % len(_PERSONA_ROLES)]
        ent_focus = entities[(idx - 1) % len(entities)] if entities else hub
        pname = f"{_FIRST[(idx - 1) % len(_FIRST)]} {_LAST[((idx - 1) // len(_FIRST)) % len(_LAST)]}"
        personas.append(
            {
                "persona_id": f"sim-{idx:04d}",
                "name": pname,
                "role": role_name,
                "hub": hub,
                "focus_entity": ent_focus,
                "skepticism": round(1.0 - bias, 2),
                "influence": infl,
                "stubbornness": stub,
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


def _optional_gemini_debate(
    scenario: dict[str, Any],
    *,
    api_key: str = "",
    post_fn: Any = None,
) -> dict[str, Any] | None:
    """Enrich stakeholder objections, feed quotes & action with live Gemini reasoning when enabled."""
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
    prompt = (
        "You are simulating diverse stakeholder reactions to a real-world proposal. "
        "Return ONLY valid JSON with keys: "
        "top_objections (array of 3 concise, domain-specific objections), "
        "recommended_action (1 concrete pre-launch action string), "
        "sample_feed (array of 5 objects with keys: hub, role, stance, text).\n"
        f"Scenario Title: {scenario.get('title')}\n"
        f"Domain: {scenario.get('domain')}\n"
        f"Stakeholder Hubs: {scenario.get('stakeholder_hubs')}\n"
        f"Entities: {scenario.get('entities')}\n"
        f"Brief: {scenario.get('source_excerpt')}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    try:
        if post_fn is not None:
            parsed = post_fn(url, body)
        else:
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = json.loads(resp.read().decode("utf-8", "replace"))
            txt = raw["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(txt)
        if isinstance(parsed, dict) and parsed.get("top_objections") and parsed.get("recommended_action"):
            return parsed
    except Exception:
        return None
    return None


def simulate_seeded_scenario(
    scenario: dict[str, Any],
    *,
    ticks: int = 24,
    use_live: bool = False,
    api_key: str = "",
    post_fn: Any = None,
) -> dict[str, Any]:
    """Run a deterministic multi-tick stakeholder simulation on a seeded scenario and produce a Decision Report."""
    import random

    rng = random.Random(int(scenario.get("seed") or 2026))
    hubs = list(scenario.get("stakeholder_hubs") or ["Core Group"])
    personas = list(scenario.get("personas") or [])
    entities = list(scenario.get("entities") or ["the proposal"])
    tension = float(scenario.get("initial_tension") or 0.45)
    domain = str(scenario.get("domain") or "General Collective Scenario")

    # Initialize each persona's sentiment (-1.0 to +1.0)
    states: list[dict[str, Any]] = []
    for p in personas:
        skep = float(p.get("skepticism") or 0.5)
        init_sent = max(-0.95, min(0.95, (0.55 - tension) + (0.5 - skep) * 0.55 + rng.uniform(-0.18, 0.18)))
        states.append({**p, "sentiment": init_sent, "rumor_hits": 0})

    timeline: list[dict[str, Any]] = []
    feed: list[dict[str, Any]] = []
    rumor_by_hub: dict[str, int] = {h: 0 for h in hubs}

    for t in range(1, max(4, ticks) + 1):
        hub_means = {}
        global_num = 0.0
        global_den = 0.0
        for h in hubs:
            hs = [s for s in states if s["hub"] == h]
            w_sum = sum(float(x.get("influence") or 1.0) for x in hs) or 1.0
            hub_means[h] = sum(x["sentiment"] * float(x.get("influence") or 1.0) for x in hs) / w_sum
            global_num += sum(x["sentiment"] * float(x.get("influence") or 1.0) for x in hs)
            global_den += w_sum
        global_viral = global_num / max(1.0, global_den)

        for s in states:
            role = s["role"]
            h_mean = hub_means[s["hub"]]
            stub = float(s.get("stubbornness") or 0.4)
            if role in ("Rumour Amplifier", "Viral Influencer"):
                delta = (-0.06 * tension if role == "Rumour Amplifier" else 0.04 * (0.5 - tension)) + rng.uniform(-0.08, 0.05)
                if tension >= 0.40 and t % 6 == 0 and len(feed) < 40:
                    rumor_by_hub[s["hub"]] = rumor_by_hub.get(s["hub"], 0) + 1
                    s["rumor_hits"] += 1
                    feed.append({
                        "tick": t,
                        "hub": s["hub"],
                        "role": role,
                        "stance": "Skeptical" if s["sentiment"] < 0 else "Support",
                        "text": f"{s.get('name', role)} ({s['hub']}): {s['focus_entity']} could trigger rapid shifts before safeguards are ready.",
                    })
            elif role in ("Evidence Auditor", "Independent Researcher", "Investigative Journalist"):
                delta = 0.03 * (1.0 - tension) + 0.14 * (h_mean - s["sentiment"])
                if t % 8 == 0 and len(feed) < 40:
                    feed.append({
                        "tick": t,
                        "hub": s["hub"],
                        "role": role,
                        "stance": "Support" if s["sentiment"] > 0.15 else "Undecided",
                        "text": f"{s.get('name', role)} ({s['hub']}): fact-checked metrics around {s['focus_entity']} to counter speculation.",
                    })
            else:
                # Blend local hub consensus + cross-hub viral signal, damped by stubbornness
                peer_pull = 0.18 * (h_mean - s["sentiment"]) + 0.07 * (global_viral - s["sentiment"])
                delta = (peer_pull + rng.uniform(-0.03, 0.03)) * (1.0 - stub * 0.55)
            s["sentiment"] = max(-1.0, min(1.0, s["sentiment"] + delta))

        sup = sum(1 for s in states if s["sentiment"] >= 0.15)
        skp = sum(1 for s in states if s["sentiment"] <= -0.15)
        und = len(states) - sup - skp
        if t in (1, ticks // 2, ticks):
            timeline.append({
                "tick": t,
                "support_pct": round(sup * 100 / max(1, len(states))),
                "skeptical_pct": round(skp * 100 / max(1, len(states))),
                "undecided_pct": round(und * 100 / max(1, len(states))),
            })

    total = max(1, len(states))
    sup_n = sum(1 for s in states if s["sentiment"] >= 0.15)
    skp_n = sum(1 for s in states if s["sentiment"] <= -0.15)
    support_pct = round(sup_n * 100 / total)
    skeptical_pct = round(skp_n * 100 / total)
    undecided_pct = max(0, 100 - support_pct - skeptical_pct)

    hub_breakdown = []
    for h in hubs:
        hs = [s for s in states if s["hub"] == h]
        avg_s = sum(x["sentiment"] for x in hs) / max(1, len(hs))
        lbl = "Supportive" if avg_s >= 0.15 else ("Resistant" if avg_s <= -0.15 else "Mixed / Cautious")
        hub_breakdown.append({"hub": h, "avg_sentiment": round(avg_s, 2), "label": lbl, "rumor_events": rumor_by_hub.get(h, 0)})

    worst_hubs = sorted(hub_breakdown, key=lambda x: x["avg_sentiment"])
    top_ent = entities[0] if entities else "the rollout"
    second_ent = entities[1] if len(entities) > 1 else top_ent

    top_objections = [
        f"{worst_hubs[0]['hub']} pushback: unclear impact & compliance burden around {top_ent}.",
        f"Rumor risk in {max(rumor_by_hub, key=rumor_by_hub.get)}: unverified claims spread faster than official guidance on {second_ent}.",
        "Wait-and-see hesitation from undecided groups asking for concrete proof or transition timelines.",
    ]

    if skeptical_pct >= 45:
        rec = f"High resistance ({skeptical_pct}% skeptical). Publish a clear FAQ & pilot with {worst_hubs[0]['hub']} before full rollout."
    elif undecided_pct >= 35:
        rec = f"Large undecided bloc ({undecided_pct}%). Share verifiable metrics on {top_ent} to convert cautious stakeholders."
    else:
        rec = f"Favorable reception ({support_pct}% support). Address {worst_hubs[0]['hub']} concerns early to prevent rumor drift."

    llm_powered = False
    final_feed = feed[-8:][::-1]
    if use_live or os.environ.get("MAYA_USE_LIVE_LLM") == "1" or api_key:
        gem = _optional_gemini_debate(scenario, api_key=api_key, post_fn=post_fn)
        if gem:
            llm_powered = True
            top_objections = [str(x) for x in gem.get("top_objections", top_objections)[:3]]
            rec = str(gem.get("recommended_action") or rec)
            if isinstance(gem.get("sample_feed"), list) and gem["sample_feed"]:
                final_feed = [
                    {
                        "tick": ticks,
                        "hub": str(it.get("hub") or hubs[0]),
                        "role": str(it.get("role") or "Stakeholder"),
                        "stance": str(it.get("stance") or "Mixed"),
                        "text": str(it.get("text") or ""),
                    }
                    for it in gem["sample_feed"][:6]
                    if isinstance(it, dict) and it.get("text")
                ] or final_feed

    return {
        "scenario_id": scenario.get("scenario_id", ""),
        "title": scenario.get("title", ""),
        "domain": domain,
        "ticks": ticks,
        "persona_count": len(states),
        "llm_powered": llm_powered,
        "decision_report": {
            "support_pct": support_pct,
            "skeptical_pct": skeptical_pct,
            "undecided_pct": undecided_pct,
            "top_objections": top_objections,
            "recommended_action": rec,
            "hub_breakdown": hub_breakdown,
        },
        "timeline": timeline,
        "sample_feed": final_feed,
    }
