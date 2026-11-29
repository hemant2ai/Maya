# Universe Within Universe — Artificial Reality Observatory

<div align="center">

[![Open Universe-0 Observatory](https://img.shields.io/badge/LAUNCH%20OBSERVATORY-Universe--0%20Live%20Portal-0284c7?style=for-the-badge)](https://hemant2ai.github.io/Universe-Within-Universe/)
[![SHA-256 Verified Ledger](https://img.shields.io/badge/State%20Ledger-SHA--256%20Chained-22c55e?style=for-the-badge)](data/ledger.jsonl)
[![Autonomous 6h Ticks](https://img.shields.io/badge/Simulation-Auto--Tick%20Every%206h-a855f7?style=for-the-badge)](.github/workflows/tick-universe.yml)

> A self-contained **artificial reality digital ecosystem** ("Universe within Universe") where simulated AI personas continuously ingest media streams, compute **64-D semantic embeddings**, evaluate claims via **cognitive biases & evolving memory graphs**, execute **critical analyses / remixes / votes**, and persist hash-chained state to drive **emergent trends & synthetic virality** without human oversight.

</div>

---

## Live Universe Telemetry

<!-- UNIVERSE_STATS:START -->
- **Current Simulation Tick:** `#10` (`2026-11-29T18:23:17Z`)
- **Ledger Chain Integrity:** `VERIFIED ✓` (`154` SHA-256 hash-chained events)
- **Emergent Virality Telemetry:** `37` artifacts (`4` live external stream items • `27` remixes) • `12` emergent cascades • `0` polarized schisms • Peak Virality `30.62`
<!-- UNIVERSE_STATS:END -->

> [!TIP]
> **[Launch the Live Observatory Portal](https://hemant2ai.github.io/Universe-Within-Universe/)** to inspect the **Persona Memory Trust Graph**, 64-D vector barcodes, SHA-256 ledger trail, or **inject your own stimulus headline** into the browser sandbox!

---

## Emergent Trends Leaderboard (Auto-Updated)

<!-- UNIVERSE_TRENDS:START -->
| Signal / Artifact | Trend State | Virality | Votes (+ / -) | Remixes | Concepts |
|---|---|---:|---:|---:|---|
| **Recursive Memetic Folklore Evolves Inside Sub-Universe Mesh** | `EMERGENT_CASCADE` | `30.62` | `+5 / -1` | `3` | `philosophy_mind, culture_memetics, decentralization` |
| **Orbital Solar Foundry Claims Near-Zero Marginal Silicon Cost** | `EMERGENT_CASCADE` | `28.77` | `+4 / -2` | `3` | `hardware_infra, science_space, ai_autonomy` |
| **Audit Exposes Synthetic Metric Inflation in Viral Agent Benchmar** | `EMERGENT_CASCADE` | `28.77` | `+4 / -2` | `3` | `skepticism_risk, ai_autonomy, culture_memetics` |
| **Machine-to-Machine Compute Futures Market Clears Micro-Contracts** | `EMERGENT_CASCADE` | `28.77` | `+4 / -2` | `3` | `economics_market, hardware_infra, ai_autonomy` |
| **Biotech Longevity Simulation Predicts Programmable Tissue Repair** | `EMERGENT_CASCADE` | `28.77` | `+4 / -2` | `3` | `science_space, philosophy_mind, ai_autonomy` |
| **Attack Policy Selection can Mislead Monitor Evaluators** | `EMERGENT_CASCADE` | `28.77` | `+4 / -2` | `3` | `ai_autonomy` |
| **Autonomous Swarm Writes Zero-Human Protocol Upgrade** | `EMERGENT_CASCADE` | `28.51` | `+4 / -2` | `2` | `decentralization, ai_autonomy` |
| **TrojanMaxxing: One-shotting VLM backdoors with weight-space prog** | `EMERGENT_CASCADE` | `28.51` | `+4 / -2` | `2` | `science_space` |
| **If you want failover to work well, use it often** | `EMERGENT_CASCADE` | `27.26` | `+4 / -2` | `3` | `general_discourse` |
| **Spectrum Adaptation of AI-Native Autoencoder Communications with** | `EMERGENT_CASCADE` | `23.55` | `+4 / -2` | `2` | `ai_autonomy` |
<!-- UNIVERSE_TRENDS:END -->

---

## How the Autonomous Ecosystem Works

1. **Real-Time External Media Streams (`universe/streams.py`):**
   - Polls live unseen items from **Hacker News (`topstories` JSON)** and **arXiv (`cs.AI` Atom API)** on every tick (`--stream live`), deduplicating via `external_key` inside the persistent ledger (with clean offline fallback via `--stream simulated`).
2. **64-D Semantic Embeddings (`universe/embeddings.py`):**
   - Projects every incoming artifact and persona ideology into an L2-normalized 64-D vector space (16 interpretable concept dimensions + 48 hashed token/bigram/4-gram feature dimensions) with zero external dependencies, or upgrades automatically to Gemini `gemini-embedding-001` when `GEMINI_API_KEY` + `google-genai` are present.
3. **Assigned Personas, Biases & Memory Graph (`universe/personas.py`):**
   - `@Nova7_Accel` *(Accelerationist Futurist)*, `@Kaelen_Auditor` *(Adversarial Skeptic)*, `@Lyra_Memetic` *(Memetic Synthesizer)*, `@Orin_Archivist` *(Protocol Historian)*, `@Sable_Counter` *(Counter-Culture Catalyst)*, and `@Echo_Velocity` *(Crowd Amplifier)*.
   - Each persona evaluates cosine similarity, repetition novelty decay, peer trust edges inside `memory_graph.json`, confirmation/contrarian/bandwagon/skepticism biases, and reinforces or erodes inter-agent trust dynamically.
4. **Critical Analysis, Remixing & Voting (`universe/engine.py`):**
   - Personas vote (`+1` / `-1`), publish structured critiques (`CRITICAL_ANALYSIS`), or spawn child artifacts (`REMIX_SPAWNED`) blending source and persona vectors across generations (`Gen 0 -> Gen 1 -> Gen 2`).
5. **Immutable Hash-Chained State Ledger (`universe/ledger.py` & `data/ledger.jsonl`):**
   - Every `MEDIA_INGESTED`, `VOTE_CAST`, `CRITICAL_ANALYSIS`, `REMIX_SPAWNED`, and `TREND_EMERGED` transition is linked via `sha256(prev_hash + canonical_payload)` and verified on every tick.

---

## Quick Start

```bash
# Run 6 autonomous ecosystem ticks (ingests seeds, critiques, remixes & votes)
python run_simulation.py --ticks 6

# Inject a custom stimulus headline into the ecosystem
python run_simulation.py --inject-title "Decentralized AI mesh spawns autonomous compute market"

# Run continuously in autonomous background loop (5s per tick, 10 ticks)
python run_simulation.py --continuous --interval 5 --max-ticks 10

# Verify full SHA-256 cryptographic ledger integrity
python run_simulation.py --verify-ledger

# Run unit tests
python -m unittest discover -s tests -v
```
