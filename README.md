# Maya — Multi-Agent Scenario Simulator & Verifiable Emergence Engine

> **Matrix Multiverse Watchtower (300 Agents, 3 Universes):** https://hemant2ai.github.io/Maya/matrix.html  
> **Interactive Sandbox & Story Portal:** https://hemant2ai.github.io/Maya/simple.html  
> **Sakshi Observatory (Full Science & Proofs View):** https://hemant2ai.github.io/Maya/  
> **Latest Benchmark Report:** [RUN_REPORT.md](RUN_REPORT.md)

Maya lets you **test how diverse stakeholders react to a startup launch, policy draft, or market event** before going live — scaling from **120 to 2,000 simulated personas** across 18 archetypes — backed by a **cryptographically verifiable emergence-science engine** (`Ed25519` signed logs, deterministic `cassette.jsonl` replay, and `N0..N3` null baselines).

---

## Why Is Maya Useful? (Honest Value & 60-Second Tutorial)

Think of Maya as a **flight simulator for collective reactions**:
- **Pre-Launch & Policy Stress-Testing (`maya.py seed --run`):** Paste any news brief, pricing change, or policy draft → Maya extracts entities, maps 6 stakeholder hubs, spawns **120–2,000 diverse personas** (skeptics, influencers, regulators, founders, retail users), simulates viral/rumor dynamics, and outputs a **Decision Report** (Support/Skeptical/Undecided %, Top Objections, Recommended Action).
- **Verifiable Multi-Agent Science (`maya.py run`):** Unlike black-box LLM demos, Maya's core Delta benchmark tests emergent coordination across **40 deeply instrumented agents** against **80 null-baseline runs (`N0..N3`)** with tamper-evident **Ed25519** signatures.

### 60-Second Tutorial

#### Option A: Try in Your Browser (Zero Install)
1. Open **[Interactive Sandbox](https://hemant2ai.github.io/Maya/simple.html)**.
2. **Simulate your own scenario:** Pick a preset (*RBI Stablecoin Rule*, *India AI Startup Launch*, *EV Subsidy Cut*) or paste your own text, choose **120 / 300 / 500 / 1000 Agents**, and click **Simulate & Get Decision Report**.
3. **Play the 96-hour Emergence Benchmark & Interview Agents:** Watch how the 40-agent benchmark uncovers hidden risk and passes rules, click any villager to **interview them** from their 4-tier memory, and test the **God's-Eye What-If Shock** slider.

#### Option B: Run Locally with Python
```bash
# 1. Start the interactive local sandbox (http://127.0.0.1:8765/simple.html)
python maya.py serve --port 8765

# 2. Simulate any custom scenario with 300 diverse personas + Decision Report
python maya.py seed --run --agents 300 --text "RBI proposes 100% INR reserve rules for Indian Stablecoin issuers..."

# 3. Interview any simulated agent from the terminal
python maya.py interview --agent agent-01 --question "Why did you make that decision?"
```

---

## Claims Policy & Non-Negotiables

1. **Simulated Agents Only:** No claims of consciousness, sentience, feelings, or suffering appear in the simulation, UI, logs, or docs. Every actor is a **simulated agent**.
2. **Statistical Bar for Emergence:** A phenomenon is labeled **`emergent`** strictly when ALL hold:
   - Cliff's delta >= `0.5` against **every** null model (`N0` shuffled, `N1` no-memory, `N2` global broadcast, `N3` random-action),
   - 95% bootstrap CI excludes `0`,
   - It clears the null median in >= `70%` of sibling seeds (`20` runs).
   Otherwise it is explicitly reported as **`observed, not distinguished from null`**.
3. **Tamper-Evident Signed Log (Not Consensus):** Ledger verification proves **tamper-evident event chaining, per-actor RFC 8032 Ed25519 signatures, hourly tick Merkle roots, and external git/timestamp anchoring** — never validator quorum consensus.
4. **Deterministic Replay & Hidden Ground Truth:** World latent salinity and price trajectories are committed via SHA-256 hash (`commit-reveal`) at tick 0 before any agent acts. All model decisions are recorded content-addressed in `cassette.jsonl` so `maya.py verify --run <ID>` replays identically to the exact `final_state_hash`.
5. **Quarantined Revelations:** External Sakshi observer inputs enter only through `DIVINE_INTERVENTION` events (`external_revelation=True`) and are permanently excluded from emergence metrics.

---

## Quickstart

```bash
# Run primary 96-tick simulation, 20x sibling replicates, 4x20 null models (N0..N3),
# 20 paired counterfactual forks, Ed25519 + replay verification, and Sakshi portal export:
python maya.py run

# Cryptographically verify Ed25519 signatures, Merkle roots, commit-reveal & deterministic replay:
python maya.py verify --run run-0001

# Demonstrate single-byte tamper detection in ledger.jsonl:
python maya.py tamper-demo --run run-0001

# Run full unit & acceptance test suite:
python -m unittest discover -s tests -v
```

### Live Model Routing (Optional)

By default, Maya-Prime runs deterministically using a local 3-family causal router (`family-a/flash-local`, `family-b/pro-local`, `family-c/balanced-local`) recorded into `cassette.jsonl`. Set `MAYA_USE_LIVE_LLM=1` and `GEMINI_API_KEY` to route decisions through live Gemini endpoints while preserving cassette recording and exact replay.

---

## Repository Structure

- [`maya.py`](maya.py) — CLI entrypoint (`run`, `verify`, `report`, `tamper-demo`)
- [`config.json`](config.json) — Pre-registered seed, tick budget, null suite counts, and statistical thresholds
- [`maya_prime/ed25519_pure.py`](maya_prime/ed25519_pure.py) — Zero-dependency RFC 8032 Ed25519 cryptography
- [`maya_prime/ledger.py`](maya_prime/ledger.py) — Per-actor signed append-only event log + tick Merkle roots + verification
- [`maya_prime/cassette.py`](maya_prime/cassette.py) — Content-addressed model request/response cassette for exact deterministic replay
- [`maya_prime/world.py`](maya_prime/world.py) — 6-settlement Delta engine (`DemiurgeWorld`) with latent salinity commit-reveal & harvests
- [`maya_prime/agents.py`](maya_prime/agents.py) — Sampled heterogeneous agents, 4-tier memory (`episodic`, `beliefs`, `trust`, `reflections`), and structured decisions
- [`maya_prime/institutions.py`](maya_prime/institutions.py) — Threaded Public Square & world-enforced rule fines
- [`maya_prime/metrics.py`](maya_prime/metrics.py) — Cliff's delta, bootstrap CIs, Self-BLEU-4, Distinct-3, consistency & evidence audits
- [`maya_prime/observer.py`](maya_prime/observer.py) — Sakshi counterfactual interventions, 20-fork summaries & Part B Markdown report generator
- [`maya_prime/runner.py`](maya_prime/runner.py) — Orchestration, verification & Sakshi portal JSON export (`data/maya_prime_portal.json`)
- [`index.html`](index.html) — Self-contained Sakshi Observatory web portal
- [`tests/test_maya_prime.py`](tests/test_maya_prime.py) — Acceptance test suite (cryptography, tamper detection, replay, null baseline safety, fidelity)

---

## Limitations & Failure Accounting

- **Offline vs Live Weights:** When `MAYA_USE_LIVE_LLM` is unset, utterances come from structured causal compositional synthesis across 3 local model profiles rather than remote weights; diversity and consistency thresholds (`Self-BLEU-4 < 0.35`, `Distinct-3 > 0.70`, consistency >= `90%`) are still enforced and audited per run.
- **Broadcast Null (`N2`) Cascades:** Because global broadcast removes spatial friction, localized cascade size often fails to beat `N2` and is transparently reported as `observed, not distinguished from null` in `RUN_REPORT.md`.
- **No External Claims Beyond Simulation Metrics:** High scores reflect internal epistemic and institutional dynamics under pre-registered simulation dynamics only.
---

## Mandatory Disclaimers & Open-Source Limitations

- **Simulated Agents Only:** All agents inside Maya-Prime are bounded deterministic/LLM-routed software processes with **zero consciousness, sentience, or subjective experience**.
- **Tamper-Evident Log (Not Quorum Consensus):** Cryptographic verification validates per-actor Ed25519 signatures, SHA-256 hash chaining, hourly Merkle roots, commit-reveal latent state, and cassette replay — not distributed validator quorum consensus.
- **Statistical Scope:** Emergence verdicts hold strictly under this repository's pre-registered null models (`N0..N3`) and simulation parameters; quarantined `REVELATION` inputs never count toward emergence metrics.
