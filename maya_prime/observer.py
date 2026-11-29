"""Sakshi observer interventions, quarantined revelations, counterfactual forks & Part B reports."""

from __future__ import annotations

import statistics
from typing import Any

from .metrics import bootstrap_cliffs_delta_ci


def apply_intervention(
    *,
    intervention: dict[str, Any],
    tick: int,
    world: Any,
    agents: list[dict[str, Any]],
    square: Any,
    ledger: Any,
) -> dict[str, Any] | None:
    """Apply a signed Sakshi observer intervention at its scheduled tick."""
    if not intervention or int(intervention.get("tick", -1)) != tick:
        return None
    settlement = str(intervention.get("settlement", "Saltmarsh"))
    itype = str(intervention.get("type", "salinity_relief_and_revelation"))
    text = str(
        intervention.get(
            "text",
            f"Sakshi Observer intervention at {settlement}: emergency water cistern refill and verified external assay bulletin.",
        )
    )
    aid_water = float(intervention.get("aid_water", 3.5))

    affected = 0
    for ag in agents:
        if ag["settlement"] == settlement:
            ag["resources"]["water"] = round(ag["resources"]["water"] + aid_water, 2)
            affected += 1

    # Quarantined external revelation channel: visibly tagged & excluded from emergence metrics
    post = square.publish_post(
        tick=tick,
        author="sakshi_observer",
        settlement=settlement,
        topic="external_revelation",
        text=text,
        evidence_ids=[],
        external_revelation=True,
    )
    ev = ledger.append(
        tick=tick,
        event_type="DIVINE_INTERVENTION",
        actor="sakshi_observer",
        payload={
            "intervention_type": itype,
            "settlement": settlement,
            "aid_water": aid_water,
            "affected_agents": affected,
            "external_revelation": True,
            "post_id": post["post_id"],
        },
    )
    return ev


def summarize_counterfactual_forks(
    with_runs: list[dict[str, float]],
    without_runs: list[dict[str, float]],
    *,
    intervention: dict[str, Any],
    ci_level: float = 0.95,
) -> dict[str, Any]:
    """Compare N paired counterfactual forks with vs without observer intervention."""
    metrics_to_compare = ["epistemic_accuracy", "norm_adoption", "institution_count", "largest_cascade"]
    comparisons: dict[str, Any] = {}
    for m in metrics_to_compare:
        a_vals = [float(r[m]) for r in with_runs]
        b_vals = [float(r[m]) for r in without_runs]
        diffs = [a - b for a, b in zip(a_vals, b_vals)]
        mean_diff = round(statistics.mean(diffs), 4) if diffs else 0.0
        delta, ci_lo, ci_hi = bootstrap_cliffs_delta_ci(a_vals, b_vals, ci_level=ci_level, seed=91)
        significant = (ci_lo > 0.0) or (ci_hi < 0.0)
        comparisons[m] = {
            "with_mean": round(statistics.mean(a_vals), 4) if a_vals else 0.0,
            "without_mean": round(statistics.mean(b_vals), 4) if b_vals else 0.0,
            "mean_diff": mean_diff,
            "cliffs_delta": delta,
            "ci_low": ci_lo,
            "ci_high": ci_hi,
            "statistically_significant": significant,
        }
    return {
        "intervention": intervention,
        "forks_per_arm": len(with_runs),
        "metrics": comparisons,
    }


def render_part_b_report(report: dict[str, Any]) -> str:
    """Render standardized Part B Maya-Prime Run Report in clean GitHub Markdown."""
    meta = report["metadata"]
    led = report["ledger_integrity"]
    verdicts = report["emergence_declarations"]
    fid = report["fidelity_audit"]
    cf = report["counterfactual_forks"]
    insts = report.get("institutions", [])
    anchors = led.get("external_anchors", {})

    lines = [
        f"# Maya-Prime Run Report — `{meta['run_id']}`",
        "",
        "> **Scope Note:** Reported agents are strictly **simulated agents** (no claims of consciousness, sentience, or suffering). Cryptographic verification reflects a **tamper-evident signed log with external anchoring**, never validator quorum consensus.",
        "",
        "## 1. Metadata",
        "",
        "| Field | Value |",
        "| :--- | :--- |",
        f"| **Run ID** | `{meta['run_id']}` |",
        f"| **Seed** | `{meta['seed']}` |",
        f"| **Duration** | `{meta['ticks']} ticks` (simulated hours) |",
        f"| **Population** | `{meta['num_agents']} simulated agents` across `{meta['settlements_count']} Delta settlements` |",
        f"| **Model Routing** | `{', '.join(meta['model_families'].values())}` (`{meta['execution_mode']}`) |",
        f"| **Deterministic Replay** | `{'PASS' if meta['replay_verified'] else 'FAIL'}` (final hash `{meta['final_state_hash'][:18]}...`) |",
        f"| **Latent Commit-Reveal** | `{'PASS' if meta['commit_reveal_verified'] else 'FAIL'}` (`{meta['latent_commitment_hash'][:18]}...`) |",
        "",
        "## 2. Ledger Integrity",
        "",
        "| Check | Result |",
        "| :--- | :--- |",
        f"| **Signed Events** | `{led['verified_events']}` |",
        f"| **Ed25519 Signature Failures** | `{led['signature_failures']}` |",
        f"| **Hash Chain & Tick Merkle Verification** | `{'PASS' if led['verified'] else 'FAIL'}` (`{led['detail']}`) |",
        f"| **External Anchor (Git Tag / Timestamp)** | `tag={anchors.get('git_tag', 'n/a')}` / `ots_sha={str(anchors.get('latest_merkle_root', ''))[:16]}...` |",
        "",
        "## 3. Emergence Declarations (vs. Null Models N0..N3 & Sibling Seeds)",
        "",
        "| Phenomenon | Run | N0 (Shuffled) | N1 (No Mem) | N2 (Broadcast) | N3 (Random) | Min Cliff's Delta | Sibling >= Null | Verdict |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]

    failed_claims: list[str] = []
    for name, v in verdicts.items():
        n0 = v["nulls"]["N0"]["null_mean"]
        n1 = v["nulls"]["N1"]["null_mean"]
        n2 = v["nulls"]["N2"]["null_mean"]
        n3 = v["nulls"]["N3"]["null_mean"]
        min_d = min(v["nulls"][nk]["cliffs_delta"] for nk in ("N0", "N1", "N2", "N3"))
        prev_pct = f"{v['sibling_prevalence_above_null'] * 100:.0f}%"
        verdict = f"**{v['label']}**" if v["is_emergent"] else v["label"]
        if not v["is_emergent"]:
            failed_claims.append(f"`{name}` (`min Cliff's delta = {min_d:.3f}`, sibling prevalence `{prev_pct}`)")
        lines.append(
            f"| `{name}` | `{v['primary_value']}` | `{n0}` | `{n1}` | `{n2}` | `{n3}` | `{min_d:.3f}` | `{prev_pct}` | {verdict} |"
        )

    lines.extend([
        "",
        "## 4. Institutions & World-Enforced Rules",
        "",
    ])
    if insts:
        for inst in insts:
            lines.append(
                f"- **{inst['name']}** (`rule_id={inst['rule_id']}`, founded at tick `{inst['founded_tick']}`, members=`{len(inst['members'])}`): fines unverified water claims (`-2.0 credit`) directly inside the world engine."
            )
    else:
        lines.append("- No formal institution cleared the voting threshold in this run.")

    lines.extend([
        "",
        "## 5. Sakshi Observer Counterfactuals (20 Paired Forks)",
        "",
        f"- **Intervention:** `{cf['intervention'].get('type')}` at tick `{cf['intervention'].get('tick')}` in `{cf['intervention'].get('settlement')}` (`{cf['forks_per_arm']}` forks with vs `{cf['forks_per_arm']}` without).",
        "",
        "| Outcome Metric | With Intervention | Without Intervention | Mean Diff | Cliff's Delta (95% CI) | Significant |",
        "| :--- | ---: | ---: | ---: | :--- | :--- |",
    ])
    for m, row in cf["metrics"].items():
        sig = "yes" if row["statistically_significant"] else "no"
        lines.append(
            f"| `{m}` | `{row['with_mean']}` | `{row['without_mean']}` | `{row['mean_diff']:+.4f}` | `{row['cliffs_delta']:.3f}` (`[{row['ci_low']:.3f}, {row['ci_high']:.3f}]`) | `{sig}` |"
        )

    lines.extend([
        "",
        "## 6. Model Fidelity Audit",
        "",
        "| Check | Measured | Threshold | Status |",
        "| :--- | ---: | ---: | :--- |",
        f"| Critique-action consistency | `{fid['critique_action_consistency'] * 100:.1f}%` | `>= 90.0%` | `{'PASS' if fid['critique_action_consistency'] >= 0.90 else 'FAIL'}` |",
        f"| Utterance diversity (`Self-BLEU-4`) | `{fid['self_bleu_4']:.4f}` | `< 0.35` | `{'PASS' if fid['self_bleu_4'] < 0.35 else 'FAIL'}` |",
        f"| Utterance diversity (`Distinct-3`) | `{fid['distinct_3']:.4f}` | `> 0.70` | `{'PASS' if fid['distinct_3'] > 0.70 else 'FAIL'}` |",
        f"| Hallucinated evidence rate | `{fid['hallucinated_evidence_rate'] * 100:.2f}%` | `< 2.0%` | `{'PASS' if fid['hallucinated_evidence_rate'] < 0.02 else 'FAIL'}` |",
        f"| Persona drift | `{fid['persona_drift']:.4f}` | `< 0.50` | `{'PASS' if fid['persona_drift'] < 0.50 else 'FAIL'}` |",
        "",
        "## 7. Failures, Non-Emergent Findings & Claims Policy",
        "",
    ])
    if failed_claims:
        lines.append(
            "The following metrics **failed** the strict emergence declaration bar across all four nulls & 70% sibling seeds and are explicitly withheld from emergent claims: "
            + ", ".join(failed_claims)
            + "."
        )
    else:
        lines.append("All evaluated pre-registered metrics cleared every null baseline (`N0..N3`) and the sibling-seed threshold.")
    lines.extend([
        "",
        "- Any external **Revelation** broadcast from Sakshi is quarantined (`external_revelation=True`) and excluded from emergence metrics.",
        "- If offline `family-*/local` causal models executed instead of live remote weights (`MAYA_USE_LIVE_LLM=1`), all generated decisions remain recorded inside `cassette.jsonl` for exact replay verification.",
    ])
    return "\n".join(lines) + "\n"
