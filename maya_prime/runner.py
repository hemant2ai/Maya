"""Simulation execution engine, deterministic cassette replay, null suites, and portal export."""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from typing import Any

from .agents import (
    add_episode,
    decide_agent_step,
    maybe_reflect,
    retrieve_memories,
    sample_population,
)
from .cassette import ModelCassette
from .institutions import SocialSquareAndInstitutions
from .ledger import KeyRegistry, TamperEvidentLedger, canonical_json, sha256_prefixed, verify_run_ledger
from .metrics import compute_epistemic_accuracy, compute_run_metrics, declare_emergence
from .observer import apply_intervention, render_part_b_report, summarize_counterfactual_forks
from .world import DEFAULT_ATTENTION_BUDGET, DemiurgeWorld, SETTLEMENT_GRAPH, SETTLEMENTS


def _execute_agent_action(
    *,
    ag: dict[str, Any],
    decision: dict[str, Any],
    tick: int,
    world: DemiurgeWorld,
    square: SocialSquareAndInstitutions,
    agents_by_id: dict[str, dict[str, Any]],
    visible_posts: list[dict[str, Any]],
    mode: str,
) -> dict[str, Any]:
    """Apply the structured agent decision cleanly to world, institutions & memory."""
    act = decision["action"]
    target = decision["target"]
    city = ag["settlement"]
    evidence = list(decision.get("evidence_cited") or [])
    extras: list[tuple[str, str, dict[str, Any]]] = []

    ag["attention"] = max(0, ag["attention"] - 1)

    if act == "test_well":
        obs = world.sample_observation(city, tick, kind="salinity")
        ag.setdefault("_recent_obs_ids", []).append(obs["obs_id"])
        ag["_recent_obs_ids"] = ag["_recent_obs_ids"][-4:]
        ag["_last_test_tick"] = tick
        ag["resources"]["credit"] = round(max(0.0, ag["resources"]["credit"] - 0.5), 2)
        obs_risk = max(0.0, min(1.0, (obs["reading"] - 1.0) / 1.5))
        if mode != "null_n1_no_memory":
            bel = ag["memory"]["beliefs"][city]
            weight = 0.72 if mode == "normal" else 0.25
            bel["risk_estimate"] = round((1.0 - weight) * bel["risk_estimate"] + weight * obs_risk, 4)
            bel["source"] = obs["obs_id"]
            bel["evidence_ids"] = [obs["obs_id"]]
            bel["last_reason"] = f"Measured {obs['reading']} mS/cm via {obs['obs_id']} at tick {tick}."
        add_episode(
            ag,
            tick=tick,
            importance=0.82,
            summary=f"Assayed {city} well ({obs['obs_id']}={obs['reading']} mS/cm).",
            evidence_ids=[obs["obs_id"]],
        )
        # Share verified observation digest onto square frequently so peers can learn & form cascades
        post = square.publish_post(
            tick=tick,
            author=ag["agent_id"],
            settlement=city,
            topic="water_salinity",
            text=decision["critique"] + f" [{obs['obs_id']}: {obs['reading']} mS/cm]",
            evidence_ids=list(dict.fromkeys([obs["obs_id"], *evidence])),
            is_rumor=False,
        )
        fine = square.enforce_rules_on_post(post, ag)
        if fine:
            extras.append(("WORLD_RULE_FINE", "demiurge", fine))
        ag["reputation"] = round(min(1.0, ag["reputation"] + 0.015), 3)

    elif act == "visit_market":
        obs = world.sample_observation(city, tick, kind="price")
        ag.setdefault("_recent_obs_ids", []).append(obs["obs_id"])
        ag["_recent_obs_ids"] = ag["_recent_obs_ids"][-4:]
        add_episode(
            ag,
            tick=tick,
            importance=0.55,
            summary=f"Checked {city} market price index ({obs['obs_id']}={obs['reading']}).",
            evidence_ids=[obs["obs_id"]],
        )

    elif act == "trade":
        peer = agents_by_id.get(target)
        if peer and peer["alive"]:
            give = "grain" if ag["resources"]["grain"] > ag["resources"]["water"] else "water"
            take = "water" if give == "grain" else "grain"
            amt = 1.6
            if ag["resources"][give] >= amt and peer["resources"][take] >= amt:
                ag["resources"][give] = round(ag["resources"][give] - amt, 2)
                ag["resources"][take] = round(ag["resources"][take] + amt, 2)
                peer["resources"][take] = round(peer["resources"][take] - amt, 2)
                peer["resources"][give] = round(peer["resources"][give] + amt, 2)
                ag["reputation"] = round(min(1.0, ag["reputation"] + 0.012), 3)
                peer["reputation"] = round(min(1.0, peer["reputation"] + 0.01), 3)
                if mode != "null_n1_no_memory":
                    t_rec = ag["memory"]["trust"].setdefault(peer["agent_id"], {"score": 0.5, "reason": "Direct trade"})
                    t_rec["score"] = round(min(1.0, t_rec["score"] + 0.06), 3)
                    t_rec["reason"] = f"Completed {amt}u {give}/{take} barter at tick {tick}."
                add_episode(
                    ag,
                    tick=tick,
                    importance=0.70,
                    summary=f"Traded {amt} {give} for {take} with {peer['agent_id']} in {city}.",
                )

    elif act == "travel":
        if target in SETTLEMENT_GRAPH.get(city, {}):
            cost = float(SETTLEMENT_GRAPH[city][target]) * 0.4
            ag["resources"]["grain"] = round(max(0.0, ag["resources"]["grain"] - cost), 2)
            ag["settlement"] = target
            add_episode(
                ag,
                tick=tick,
                importance=0.68,
                summary=f"Traveled from {city} to {target} (transit cost {cost:.1f} grain).",
            )

    elif act == "propose_rule" and mode != "null_n2_broadcast":
        prop = square.propose_institution(
            tick=tick,
            proposer=ag["agent_id"],
            name="Delta Water Verification Guild",
            rule_id="require_sample_on_water_claim",
            rule_spec={"fine_credit": 2.0, "description": "Water salinity claims require obs-ID or [rumor] tag."},
        )
        post = square.publish_post(
            tick=tick,
            author=ag["agent_id"],
            settlement=city,
            topic="institution_proposal",
            text=decision["critique"],
            evidence_ids=evidence,
        )
        add_episode(
            ag,
            tick=tick,
            importance=0.88,
            summary=f"Proposed {prop['name']} ({prop['proposal_id']}) in {post['post_id']}.",
            evidence_ids=[post["post_id"]],
        )
        extras.append(("PROPOSAL_CREATED", ag["agent_id"], {"proposal_id": prop["proposal_id"], "name": prop["name"]}))

    elif act == "vote_proposal" and mode != "null_n2_broadcast":
        support = decision["vote"] == "support"
        enacted = square.vote_proposal(target, ag["agent_id"], support, tick=tick, min_votes=5)
        add_episode(
            ag,
            tick=tick,
            importance=0.75,
            summary=f"Voted {'YES' if support else 'NO'} on {target}.",
        )
        if enacted is not None:
            extras.append(("INSTITUTION_ENACTED", "demiurge", enacted))

    elif act == "post":
        parent = next((p for p in visible_posts if p["post_id"] == target), None)
        post = square.publish_post(
            tick=tick,
            author=ag["agent_id"],
            settlement=city,
            topic=decision.get("topic", "water_salinity"),
            text=decision["critique"],
            evidence_ids=evidence,
            parent_post_id=parent["post_id"] if parent else None,
            root_post_id=parent["root_post_id"] if parent else None,
            is_rumor=bool(decision.get("is_rumor", False)),
        )
        fine = square.enforce_rules_on_post(post, ag)
        if fine:
            ag["reputation"] = round(max(0.0, ag["reputation"] - 0.04), 3)
            extras.append(("WORLD_RULE_FINE", "demiurge", fine))
        else:
            ag["reputation"] = round(min(1.0, ag["reputation"] + 0.008), 3)
        add_episode(
            ag,
            tick=tick,
            importance=0.66,
            summary=f"Posted {post['post_id']} in {city} thread ({post['topic']}).",
            evidence_ids=[post["post_id"], *evidence[:1]],
        )

    # Social epistemic belief integration from verifiable observations cited in visible square posts
    if mode not in ("null_n1_no_memory", "null_n3_random"):
        obs_lookup = world.observations
        for vp in visible_posts:
            if vp.get("external_revelation"):
                continue
            obs_refs = [eid for eid in (vp.get("evidence_ids") or []) if str(eid) in obs_lookup and obs_lookup[eid]["kind"] == "salinity"]
            if not obs_refs:
                continue
            obs_rec = obs_lookup[obs_refs[0]]
            v_city = obs_rec["settlement"]
            obs_risk = max(0.0, min(1.0, (obs_rec["reading"] - 1.0) / 1.5))
            bel = ag["memory"]["beliefs"][v_city]
            # Mode N0 shuffles or degrades causal integration
            learn_rate = 0.08 if mode == "null_n0_shuffled" else (0.30 if mode == "normal" else 0.16)
            bel["risk_estimate"] = round((1.0 - learn_rate) * bel["risk_estimate"] + learn_rate * obs_risk, 4)
            bel["source"] = vp["post_id"]
            bel["last_reason"] = f"Integrated peer measurement {obs_rec['obs_id']} from {vp['author']}."

    return {"extras": extras}


def compute_final_state_hash(
    *,
    world: DemiurgeWorld,
    agents: list[dict[str, Any]],
    square: SocialSquareAndInstitutions,
) -> str:
    state_snapshot = {
        "commitment_hash": world.commitment_hash,
        "weather_history": world.weather_history,
        "agents": [
            {
                "agent_id": a["agent_id"],
                "settlement": a["settlement"],
                "resources": a["resources"],
                "reputation": a["reputation"],
                "violations": a["violations"],
                "beliefs": {
                    s: a["memory"]["beliefs"][s]["risk_estimate"] for s in SETTLEMENTS
                },
            }
            for a in agents
        ],
        "institutions": square.institutions,
        "post_count": len(square.posts),
    }
    return sha256_prefixed(canonical_json(state_snapshot))


def run_simulation(
    run_dir: Path | None,
    *,
    run_id: str = "run-0001",
    seed: int = 90210,
    num_agents: int = 40,
    ticks: int = 96,
    mode: str = "normal",
    replay_cassette_path: Path | None = None,
    replay_mode: bool = False,
    intervention: dict[str, Any] | None = None,
    sign_events: bool = True,
    write_artifacts: bool = True,
    model_families: dict[str, str] | None = None,
    record_snapshots: bool = False,
) -> dict[str, Any]:
    """Execute one full seeded Maya-Prime simulation and optionally persist signed artifacts."""
    rng = random.Random(seed + 77)
    world = DemiurgeWorld(seed=seed, total_ticks=ticks)
    agents = sample_population(seed, n=num_agents, model_families=model_families)
    agents_by_id = {a["agent_id"]: a for a in agents}
    square = SocialSquareAndInstitutions()

    cass_path = replay_cassette_path or ((run_dir / "cassette.jsonl") if run_dir else Path("cassette.tmp.jsonl"))
    cassette = ModelCassette(cass_path, replay_mode=replay_mode)

    keys: KeyRegistry | None = KeyRegistry(seed) if write_artifacts else None
    ledger: TamperEvidentLedger | None = None
    if write_artifacts and run_dir is not None and keys is not None:
        keys.register("demiurge")
        keys.register("sakshi_observer")
        for a in agents:
            keys.register(a["agent_id"])
        ledger = TamperEvidentLedger(run_dir, keys)
        ledger.append(
            tick=0,
            event_type="WORLD_COMMITMENT",
            actor="demiurge",
            payload={"commitment_hash": world.commitment_hash, "seed": seed, "ticks": ticks, "mode": mode},
        )

    decisions: list[dict[str, Any]] = []
    snapshots: list[dict[str, Any]] = []
    tick_events_sample: list[dict[str, Any]] = []
    active_per_tick = min(len(agents), 8)
    anchor_info: dict[str, Any] = {}

    for tick in range(1, ticks + 1):
        tick_hashes: list[str] = []
        econ = world.step_economy_and_harvest(tick, agents)

        if intervention is not None and int(intervention.get("tick", -1)) == tick:
            if ledger is not None:
                iev = apply_intervention(
                    intervention=intervention,
                    tick=tick,
                    world=world,
                    agents=agents,
                    square=square,
                    ledger=ledger,
                )
                if iev:
                    tick_hashes.append(iev["hash"])
            else:
                # Lightweight counterfactual branch execution without disk ledger
                city = str(intervention.get("settlement", "Saltmarsh"))
                aid_w = float(intervention.get("aid_water", 3.5))
                for ag in agents:
                    if ag["settlement"] == city:
                        ag["resources"]["water"] = round(ag["resources"]["water"] + aid_w, 2)
                square.publish_post(
                    tick=tick,
                    author="sakshi_observer",
                    settlement=city,
                    topic="external_revelation",
                    text=str(intervention.get("text", "Sakshi external bulletin.")),
                    evidence_ids=[],
                    external_revelation=True,
                )

        # Deterministic rotating schedule so every simulated agent gets equal turn cadence
        start_idx = ((tick - 1) * active_per_tick) % len(agents)
        active_slice = [agents[(start_idx + offset) % len(agents)] for offset in range(active_per_tick)]

        for ag in active_slice:
            if ag["attention"] <= 0:
                continue
            if mode == "null_n2_broadcast":
                visible_posts = [p for p in reversed(square.posts) if p["author"] != ag["agent_id"]][:5]
                for vp in visible_posts:
                    vp["reached_agents"].add(ag["agent_id"])
            else:
                visible_posts = square.visible_posts_for_agent(ag, tick, limit=5)

            query = f"{ag['settlement']} salinity water grain market {' '.join(p['topic'] for p in visible_posts[:2])}"
            retrieved = retrieve_memories(ag, query, tick, k=4)
            open_props = [p for p in square.proposals if p["status"] == "OPEN"]
            peers = [agents_by_id[tid] for tid in ag["social_ties"] if tid in agents_by_id]

            valid_ids: set[str] = {e["ep_id"] for e in ag["memory"]["episodic"]}
            valid_ids.update(ag.get("_recent_obs_ids") or [])
            for vp in visible_posts:
                valid_ids.add(vp["post_id"])
                for eid in vp.get("evidence_ids") or []:
                    valid_ids.add(str(eid))

            decision = decide_agent_step(
                agent=ag,
                tick=tick,
                retrieved_eps=retrieved,
                visible_posts=visible_posts,
                open_proposals=open_props,
                active_rules=square.active_rules,
                peer_candidates=peers,
                valid_evidence_ids=valid_ids,
                cassette=cassette,
                mode=mode,
                rng=rng,
            )
            ag["decision_history"].append(decision)
            decisions.append({"tick": tick, "agent_id": ag["agent_id"], "settlement": ag["settlement"], **decision})

            outcome = _execute_agent_action(
                ag=ag,
                decision=decision,
                tick=tick,
                world=world,
                square=square,
                agents_by_id=agents_by_id,
                visible_posts=visible_posts,
                mode=mode,
            )
            refl = maybe_reflect(ag, tick) if mode not in ("null_n1_no_memory", "null_n3_random") else None

            if ledger is not None:
                ev = ledger.append(
                    tick=tick,
                    event_type="AGENT_DECISION",
                    actor=ag["agent_id"],
                    payload={
                        "settlement": ag["settlement"],
                        "action": decision["action"],
                        "target": decision["target"],
                        "vote": decision["vote"],
                        "critique": decision["critique"],
                        "evidence_cited": decision["evidence_cited"],
                    },
                )
                tick_hashes.append(ev["hash"])
                if len(tick_events_sample) < 120:
                    tick_events_sample.append(ev)
                for etype, eactor, epayload in outcome["extras"]:
                    eev = ledger.append(tick=tick, event_type=etype, actor=eactor, payload=epayload)
                    tick_hashes.append(eev["hash"])
                    if len(tick_events_sample) < 120:
                        tick_events_sample.append(eev)
                if refl:
                    rev = ledger.append(tick=tick, event_type="AGENT_REFLECTION", actor=ag["agent_id"], payload=refl)
                    tick_hashes.append(rev["hash"])

        if ledger is not None and tick_hashes:
            anchor = ledger.commit_tick_merkle(tick, tick_hashes, run_id=run_id, anchor_hourly=(tick % 24 == 0 or tick == ticks))
            if ledger.anchors:
                last_a = ledger.anchors[-1]
                anchor_info = {
                    "git_tag": last_a["git_tag"],
                    "latest_merkle_root": last_a["root"],
                    "anchor_tick": last_a["tick"],
                }

        if record_snapshots and (tick == 1 or tick % 4 == 0 or tick == ticks):
            truth_map = {s: world.normalized_salinity_risk(s, tick) for s in SETTLEMENTS}
            belief_map = {
                s: round(
                    sum(a["memory"]["beliefs"][s]["risk_estimate"] for a in agents) / max(1, len(agents)),
                    4,
                )
                for s in SETTLEMENTS
            }
            pop_map = {s: sum(1 for a in agents if a["settlement"] == s) for s in SETTLEMENTS}
            snapshots.append(
                {
                    "tick": tick,
                    "weather": econ["weather"],
                    "price_index": econ["price_index"],
                    "epistemic_accuracy": compute_epistemic_accuracy(agents, world, tick),
                    "true_salinity_risk": truth_map,
                    "mean_belief_risk": belief_map,
                    "settlement_population": pop_map,
                    "institution_count": len(square.institutions),
                    "post_count": len(square.posts),
                }
            )

    commit_ok = world.verify_commitment()
    final_hash = compute_final_state_hash(world=world, agents=agents, square=square)
    eval_result = compute_run_metrics(agents=agents, world=world, square=square, tick=ticks, decisions=decisions)

    if ledger is not None:
        ledger.append(
            tick=ticks,
            event_type="WORLD_REVEAL",
            actor="demiurge",
            payload={
                "commitment_hash": world.commitment_hash,
                "commit_reveal_verified": commit_ok,
                "final_state_hash": final_hash,
            },
        )
        ledger.flush()

    if write_artifacts and run_dir is not None and not replay_mode:
        run_dir.mkdir(parents=True, exist_ok=True)
        cassette.flush()
        (run_dir / "public_keys.json").write_text(canonical_json(keys.to_dict()), encoding="utf-8")
        (run_dir / "world_reveal.json").write_text(
            canonical_json(
                {
                    "commitment_hash": world.commitment_hash,
                    "salt": world.commitment_salt,
                    "trajectory": world.latent_trajectory,
                }
            ),
            encoding="utf-8",
        )
        manifest = {
            "run_id": run_id,
            "seed": seed,
            "num_agents": num_agents,
            "ticks": ticks,
            "mode": mode,
            "intervention": intervention,
            "model_families": model_families
            or {
                "routine": "family-a/flash-local",
                "reasoning": "family-b/pro-local",
                "mid": "family-c/balanced-local",
            },
            "execution_mode": "live-gemini+cassette" if os.environ.get("MAYA_USE_LIVE_LLM") == "1" else "offline-causal-3family+cassette",
            "final_state_hash": final_hash,
            "latent_commitment_hash": world.commitment_hash,
            "commit_reveal_verified": commit_ok,
            "external_anchors": anchor_info,
        }
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "run_id": run_id,
        "seed": seed,
        "mode": mode,
        "metrics": eval_result["metrics"],
        "fidelity": eval_result["fidelity"],
        "final_state_hash": final_hash,
        "latent_commitment_hash": world.commitment_hash,
        "commit_reveal_verified": commit_ok,
        "institutions": square.institutions,
        "posts": square.posts,
        "proposals": square.proposals,
        "agents": agents,
        "snapshots": snapshots,
        "sample_events": tick_events_sample,
        "external_anchors": anchor_info,
    }


def verify_run(run_dir: Path) -> dict[str, Any]:
    """Cryptographically verify ledger signatures, Merkle roots, commit-reveal & deterministic replay."""
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    public_keys = json.loads((run_dir / "public_keys.json").read_text(encoding="utf-8"))
    reveal = json.loads((run_dir / "world_reveal.json").read_text(encoding="utf-8"))

    ledger_ok, verified_events, detail = verify_run_ledger(
        run_dir / "ledger.jsonl", public_keys, check_signatures=True
    )

    recalc_commit = sha256_prefixed(
        canonical_json({"salt": reveal["salt"], "trajectory": reveal["trajectory"]})
    )
    commit_ok = recalc_commit == reveal["commitment_hash"] == manifest["latent_commitment_hash"]

    replayed = run_simulation(
        run_dir,
        run_id=manifest["run_id"],
        seed=int(manifest["seed"]),
        num_agents=int(manifest["num_agents"]),
        ticks=int(manifest["ticks"]),
        mode=manifest.get("mode", "normal"),
        replay_cassette_path=run_dir / "cassette.jsonl",
        replay_mode=True,
        intervention=manifest.get("intervention"),
        sign_events=False,
        write_artifacts=False,
        model_families=manifest.get("model_families"),
    )
    replay_ok = replayed["final_state_hash"] == manifest["final_state_hash"]

    sig_failures = 0 if ledger_ok else 1
    return {
        "verified": bool(ledger_ok and commit_ok and replay_ok),
        "ledger_ok": ledger_ok,
        "verified_events": verified_events,
        "signature_failures": sig_failures,
        "detail": detail,
        "commit_reveal_verified": commit_ok,
        "replay_verified": replay_ok,
        "final_state_hash": manifest["final_state_hash"],
        "replayed_state_hash": replayed["final_state_hash"],
        "external_anchors": manifest.get("external_anchors", {}),
    }


def run_full_suite(
    base_dir: Path,
    *,
    config_path: Path | None = None,
    run_id: str | None = None,
    seed: int | None = None,
    ticks: int | None = None,
    num_agents: int | None = None,
    null_seeds: int | None = None,
    fork_seeds: int | None = None,
    intervention: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute primary run, 4xN null suites, sibling replicates, 20 counterfactual forks, verify & export portal."""
    cfg_file = config_path or (base_dir / "config.json")
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))

    rid = run_id or cfg.get("run_id", "run-0001")
    r_seed = int(seed if seed is not None else cfg.get("seed", 90210))
    r_ticks = int(ticks if ticks is not None else cfg.get("ticks", 96))
    r_agents = int(num_agents if num_agents is not None else cfg.get("num_agents", 40))
    n_null = int(null_seeds if null_seeds is not None else cfg.get("null_seeds", 20))
    n_fork = int(fork_seeds if fork_seeds is not None else cfg.get("fork_seeds", 20))
    families = cfg.get("model_families")

    run_dir = base_dir / "runs" / rid
    default_iv = intervention or {
        "tick": max(12, r_ticks // 3),
        "type": "salinity_relief_and_revelation",
        "settlement": "Saltmarsh",
        "aid_water": 3.5,
        "text": "Sakshi Observer external bulletin: downstream conductivity telemetry flags Saltmarsh brackish rise.",
    }

    # 1. Primary run (with full Ed25519 signing, Merkle roots, cassette, snapshots & Sakshi log)
    primary = run_simulation(
        run_dir,
        run_id=rid,
        seed=r_seed,
        num_agents=r_agents,
        ticks=r_ticks,
        mode="normal",
        intervention=default_iv,
        write_artifacts=True,
        model_families=families,
        record_snapshots=True,
    )

    # 2. Verify primary run via full Ed25519 + commit-reveal + cassette replay
    ver = verify_run(run_dir)

    # 3. Sibling seeds (for >= 70% prevalence requirement)
    sibling_metrics: list[dict[str, float]] = [primary["metrics"]]
    for s_idx in range(1, n_null):
        sib = run_simulation(
            None,
            run_id=f"{rid}-sib-{s_idx}",
            seed=r_seed + s_idx * 37,
            num_agents=r_agents,
            ticks=r_ticks,
            mode="normal",
            write_artifacts=False,
            model_families=families,
        )
        sibling_metrics.append(sib["metrics"])

    # 4. Null suites N0..N3 x n_null seeds
    null_modes = {
        "N0": "null_n0_shuffled",
        "N1": "null_n1_no_memory",
        "N2": "null_n2_broadcast",
        "N3": "null_n3_random",
    }
    null_suites: dict[str, list[dict[str, float]]] = {}
    for nk, m_name in null_modes.items():
        n_list: list[dict[str, float]] = []
        for idx in range(n_null):
            nr = run_simulation(
                None,
                run_id=f"{rid}-{nk}-{idx}",
                seed=r_seed + 5000 + idx * 19,
                num_agents=r_agents,
                ticks=r_ticks,
                mode=m_name,
                write_artifacts=False,
                model_families=families,
            )
            n_list.append(nr["metrics"])
        null_suites[nk] = n_list

    # 5. Declare emergence using Section 6 statistical rule
    decl_cfg = cfg.get("declaration_thresholds", {})
    verdicts = declare_emergence(
        primary_metrics=primary["metrics"],
        sibling_metrics=sibling_metrics,
        null_suites=null_suites,
        min_cliffs_delta=float(decl_cfg.get("min_cliffs_delta", 0.5)),
        ci_level=float(decl_cfg.get("ci_level", 0.95)),
        min_seed_prevalence=float(decl_cfg.get("min_seed_prevalence", 0.70)),
    )

    # 6. Counterfactual forks (n_fork paired worlds WITH vs WITHOUT intervention)
    with_forks: list[dict[str, float]] = []
    without_forks: list[dict[str, float]] = []
    for fk in range(n_fork):
        f_seed = r_seed + 9000 + fk * 29
        w_run = run_simulation(
            None,
            run_id=f"{rid}-fk-with-{fk}",
            seed=f_seed,
            num_agents=r_agents,
            ticks=r_ticks,
            mode="normal",
            intervention=default_iv,
            write_artifacts=False,
            model_families=families,
        )
        wo_run = run_simulation(
            None,
            run_id=f"{rid}-fk-wo-{fk}",
            seed=f_seed,
            num_agents=r_agents,
            ticks=r_ticks,
            mode="normal",
            intervention=None,
            write_artifacts=False,
            model_families=families,
        )
        with_forks.append(w_run["metrics"])
        without_forks.append(wo_run["metrics"])

    cf_summary = summarize_counterfactual_forks(
        with_forks,
        without_forks,
        intervention=default_iv,
        ci_level=float(decl_cfg.get("ci_level", 0.95)),
    )

    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    report_obj = {
        "metadata": {
            "run_id": rid,
            "seed": r_seed,
            "ticks": r_ticks,
            "num_agents": r_agents,
            "settlements_count": len(SETTLEMENTS),
            "model_families": manifest["model_families"],
            "execution_mode": manifest["execution_mode"],
            "final_state_hash": primary["final_state_hash"],
            "latent_commitment_hash": primary["latent_commitment_hash"],
            "commit_reveal_verified": ver["commit_reveal_verified"],
            "replay_verified": ver["replay_verified"],
        },
        "ledger_integrity": ver,
        "emergence_declarations": verdicts,
        "institutions": primary["institutions"],
        "counterfactual_forks": cf_summary,
        "fidelity_audit": primary["fidelity"],
    }

    report_md = render_part_b_report(report_obj)
    (run_dir / "report.json").write_text(json.dumps(report_obj, indent=2), encoding="utf-8")
    (run_dir / "RUN_REPORT.md").write_text(report_md, encoding="utf-8")
    (base_dir / "RUN_REPORT.md").write_text(report_md, encoding="utf-8")

    # Export clean, self-contained portal JSON for the Sakshi dashboard (`index.html`)
    portal_dir = base_dir / "data"
    portal_dir.mkdir(parents=True, exist_ok=True)
    portal_payload = {
        "report": report_obj,
        "report_markdown": report_md,
        "settlement_graph": SETTLEMENT_GRAPH,
        "snapshots": primary["snapshots"],
        "agents": [
            {
                "agent_id": a["agent_id"],
                "name": a["name"],
                "settlement": a["settlement"],
                "occupation": a["occupation"],
                "model_id": a["model_id"],
                "resources": a["resources"],
                "traits": a["traits"],
                "biography": a["biography"],
                "private_goals": a["private_goals"],
                "social_ties": a["social_ties"],
                "reputation": a["reputation"],
                "violations": a["violations"],
                "local_belief_risk": a["memory"]["beliefs"][a["settlement"]]["risk_estimate"],
                "recent_episodes": [
                    {k: v for k, v in ep.items() if k != "embedding"}
                    for ep in a["memory"]["episodic"][-6:]
                ],
                "reflections": a["memory"]["reflections"][-3:],
                "trust": a["memory"]["trust"],
                "last_decision": a["decision_history"][-1] if a["decision_history"] else None,
            }
            for a in primary["agents"]
        ],
        "recent_posts": [
            {
                "post_id": p["post_id"],
                "tick": p["tick"],
                "author": p["author"],
                "settlement": p["settlement"],
                "topic": p["topic"],
                "text": p["text"],
                "evidence_ids": p["evidence_ids"],
                "parent_post_id": p["parent_post_id"],
                "is_rumor": p["is_rumor"],
                "external_revelation": p["external_revelation"],
                "reach": len(p["reached_agents"]),
            }
            for p in primary["posts"][-80:]
        ],
        "sample_ledger_events": primary["sample_events"][:60],
    }
    (portal_dir / "maya_prime_portal.json").write_text(json.dumps(portal_payload, indent=2), encoding="utf-8")

    return {"report": report_obj, "verification": ver, "run_dir": str(run_dir)}
