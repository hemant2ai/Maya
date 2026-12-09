# Maya — Matrix Multiverse Agent Sandbox

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> **Live Matrix Watchtower:** https://hemant2ai.github.io/Maya/  
> **Scenario Sandbox:** https://hemant2ai.github.io/Maya/simple.html  
> **Technical Proofs & Logs:** https://hemant2ai.github.io/Maya/observatory.html

**Maya is an interactive sandbox for exploring how rule-based agents diffuse beliefs, enforce institutional rules, and diverge under external shocks across 3 parallel simulated universes.**

---

## What Problem Does Maya Solve?

Concepts like *"echo chambers,"* *"institutional trust,"* and *"rumor cascades"* are usually explained with static charts. Maya turns them into a **playable visual lab**:
- Compare **3 parallel universes** (*The Delta*, *Siliconia*, *Agora* — 100 agents each) side-by-side.
- Trigger a **God's-eye shock** (`+20%` risk) with verification rules **ON vs OFF** and watch whether the crowd's **Mean Belief** tracks **True Risk** or drifts into miscalibration.
- Click any agent node on the live Matrix canvas to inspect its role, district, belief risk, and latest thought.

## How the Watchtower Metrics Are Computed

| Metric | Range | Formula / Meaning |
| :--- | :--- | :--- |
| **True Risk** | `0–100%` | Underlying latent hazard in the universe (e.g., water salinity, alignment drift, or misinformation). |
| **Mean Belief** | `0–100%` | Arithmetic mean of `belief_risk` across all 100 agents in the active universe. |
| **Belief Gap** | `0–100 pts` | `|Mean Belief - True Risk|` — measures how miscalibrated the crowd is relative to ground truth. |
| **Tick Update** | Per tick | `Δbelief = 0.14 × (mean_belief - belief) + 0.22 × (true_risk - belief if Rule ON) + uniform_noise(-0.03, +0.03)` |

## Known Limits & Experimental Modes

- **Default Mode (Deterministic / Rule-Based):** By default (`MAYA_USE_LIVE_LLM` unset), Maya runs 100% locally using deterministic causal rules — zero API keys required and zero sentience/consciousness claims.
- **Experimental Live LLM Mode:** Setting `MAYA_USE_LIVE_LLM=1` and `GEMINI_API_KEY` routes backend benchmark decisions (`maya.py run`) through live Gemini API calls (incurring API usage) and records them to `cassette.jsonl`.
- **Sandbox Scope:** Designed as an educational/exploration sandbox, not a predictive oracle for real-world financial or social outcomes.
- **Technical Appendix (`RUN_REPORT.md`):** Documents the offline `Ed25519` signed-log and `N0..N3` null-baseline test suite (`12/12` unit tests passing in `tests/`), explicitly reporting both passing and non-significant metrics.

## Quickstart

```bash
# Serve the Matrix Universe Watchtower locally (http://127.0.0.1:8765/)
python maya.py serve --port 8765

# Run the full backend unit & acceptance test suite
python -m unittest discover -s tests -v
```

## Repository Structure

- [`index.html`](index.html) — Live Matrix Multiverse Watchtower (3 parallel universes, interactive canvas, God's-eye controls)
- [`simple.html`](simple.html) — Scenario Sandbox for testing custom briefs
- [`observatory.html`](observatory.html) — Technical Proofs & `RUN_REPORT.md` dashboard
- [`maya.py`](maya.py) — CLI entrypoint (`serve`, `run`, `verify`, `seed`, `interview`)
- [`maya_prime/`](maya_prime) — Ed25519 signed ledger, deterministic cassette replay, and `N0..N3` null baselines
- [`universe/`](universe) — Multiverse state generator and district/agent models
- [`tests/`](tests) — 12 acceptance & unit tests (`12/12` passing)

## Contributing

Found an interesting universe divergence, belief-propagation anomaly, or metric bug? Open an issue using the **[Simulation Observation / Anomaly](.github/ISSUE_TEMPLATE/simulation-observation.yml)** template.

