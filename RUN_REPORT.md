# Maya-Prime Run Report — `run-0001`

> **Scope Note:** Reported agents are strictly **simulated agents** (no claims of consciousness, sentience, or suffering). Cryptographic verification reflects a **tamper-evident signed log with external anchoring**, never validator quorum consensus.

## 1. Metadata

| Field | Value |
| :--- | :--- |
| **Run ID** | `run-0001` |
| **Seed** | `90210` |
| **Duration** | `96 ticks` (simulated hours) |
| **Population** | `40 simulated agents` across `6 Delta settlements` |
| **Model Routing** | `family-a/flash-local, family-b/pro-local, family-c/balanced-local` (`offline-causal-3family+cassette`) |
| **Deterministic Replay** | `PASS` (final hash `sha256:b16f0927c63...`) |
| **Latent Commit-Reveal** | `PASS` (`sha256:2d914899cc0...`) |

## 2. Ledger Integrity

| Check | Result |
| :--- | :--- |
| **Signed Events** | `902` |
| **Ed25519 Signature Failures** | `0` |
| **Hash Chain & Tick Merkle Verification** | `PASS` (`Ledger hash chain, Ed25519 signatures & tick Merkle roots verified`) |
| **External Anchor (Git Tag / Timestamp)** | `tag=maya/run-0001/t96` / `ots_sha=sha256:935bfa1a1...` |

## 3. Emergence Declarations (vs. Null Models N0..N3 & Sibling Seeds)

| Phenomenon | Run | N0 (Shuffled) | N1 (No Mem) | N2 (Broadcast) | N3 (Random) | Min Cliff's Delta | Sibling >= Null | Verdict |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `epistemic_accuracy` | `0.9592` | `0.8898` | `0.7017` | `0.8995` | `0.7906` | `0.975` | `100%` | **emergent** |
| `norm_adoption` | `0.9708` | `0.8415` | `0.3356` | `0.3341` | `0.2803` | `0.037` | `40%` | observed, not distinguished from null |
| `institution_count` | `1.0` | `0.8` | `0.0` | `0.0` | `0.0` | `0.200` | `0%` | observed, not distinguished from null |
| `idea_lineage_depth` | `7.0` | `7.65` | `8.8` | `8.45` | `1.0` | `0.000` | `50%` | observed, not distinguished from null |
| `largest_cascade` | `19.0` | `37.15` | `19.75` | `19.3` | `31.65` | `-1.000` | `0%` | observed, not distinguished from null |
| `polarization` | `0.6634` | `0.5135` | `0.3579` | `0.4878` | `0.3481` | `0.560` | `85%` | **emergent** |
| `reputation_gini` | `0.0507` | `0.0493` | `0.0493` | `0.0495` | `0.0569` | `-0.720` | `10%` | observed, not distinguished from null |

## 4. Institutions & World-Enforced Rules

- **Delta Water Verification Guild** (`rule_id=require_sample_on_water_claim`, founded at tick `10`, members=`5`): fines unverified water claims (`-2.0 credit`) directly inside the world engine.

## 5. Sakshi Observer Counterfactuals (20 Paired Forks)

- **Intervention:** `salinity_relief_and_revelation` at tick `32` in `Saltmarsh` (`20` forks with vs `20` without).

| Outcome Metric | With Intervention | Without Intervention | Mean Diff | Cliff's Delta (95% CI) | Significant |
| :--- | ---: | ---: | ---: | :--- | :--- |
| `epistemic_accuracy` | `0.9453` | `0.9422` | `+0.0031` | `0.138` (`[-0.215, 0.505]`) | `no` |
| `norm_adoption` | `0.9651` | `0.9648` | `+0.0003` | `0.028` (`[-0.307, 0.425]`) | `no` |
| `institution_count` | `1.0` | `1.0` | `+0.0000` | `0.000` (`[0.000, 0.000]`) | `no` |
| `largest_cascade` | `19.0` | `19.3` | `-0.3000` | `-0.085` (`[-0.468, 0.263]`) | `no` |

## 6. Model Fidelity Audit

| Check | Measured | Threshold | Status |
| :--- | ---: | ---: | :--- |
| Critique-action consistency | `100.0%` | `>= 90.0%` | `PASS` |
| Utterance diversity (`Self-BLEU-4`) | `0.0535` | `< 0.35` | `PASS` |
| Utterance diversity (`Distinct-3`) | `0.7594` | `> 0.70` | `PASS` |
| Hallucinated evidence rate | `0.00%` | `< 2.0%` | `PASS` |
| Persona drift | `0.2643` | `< 0.50` | `PASS` |

## 7. Failures, Non-Emergent Findings & Claims Policy

The following metrics **failed** the strict emergence declaration bar across all four nulls & 70% sibling seeds and are explicitly withheld from emergent claims: `norm_adoption` (`min Cliff's delta = 0.037`, sibling prevalence `40%`), `institution_count` (`min Cliff's delta = 0.200`, sibling prevalence `0%`), `idea_lineage_depth` (`min Cliff's delta = 0.000`, sibling prevalence `50%`), `largest_cascade` (`min Cliff's delta = -1.000`, sibling prevalence `0%`), `reputation_gini` (`min Cliff's delta = -0.720`, sibling prevalence `10%`).

- Any external **Revelation** broadcast from Sakshi is quarantined (`external_revelation=True`) and excluded from emergence metrics.
- If offline `family-*/local` causal models executed instead of live remote weights (`MAYA_USE_LIVE_LLM=1`), all generated decisions remain recorded inside `cassette.jsonl` for exact replay verification.
