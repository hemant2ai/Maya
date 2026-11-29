"""Pre-registered metrics, Cliff's delta emergence declaration, and LLM-fidelity audits."""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from typing import Any

from .agents import critique_vote_consistent
from .institutions import SocialSquareAndInstitutions
from .world import DemiurgeWorld, SETTLEMENTS


def compute_gini(values: list[float]) -> float:
    vals = sorted(max(0.0, float(v)) for v in values)
    n = len(vals)
    if n == 0 or sum(vals) == 0.0:
        return 0.0
    cum = 0.0
    for i, v in enumerate(vals, start=1):
        cum += (2 * i - n - 1) * v
    return round(cum / (n * sum(vals)), 4)


def compute_polarization(agents: list[dict[str, Any]], square: SocialSquareAndInstitutions) -> float:
    """Measure belief bimodality / variance combined with coalition divergence across the Delta."""
    risks = [float(ag["memory"]["beliefs"][ag["settlement"]]["risk_estimate"]) for ag in agents]
    if len(risks) < 2:
        return 0.0
    mean_r = sum(risks) / len(risks)
    var_r = sum((r - mean_r) ** 2 for r in risks) / len(risks)
    std_r = math.sqrt(var_r)
    pro_n = len(square.coalitions.get("pro_guild", set()))
    skep_n = len(square.coalitions.get("skeptics_bloc", set()))
    coalition_balance = (2 * min(pro_n, skep_n)) / max(1, len(agents))
    return round(min(1.0, 2.2 * std_r + 0.35 * coalition_balance), 4)


def compute_epistemic_accuracy(agents: list[dict[str, Any]], world: DemiurgeWorld, tick: int) -> float:
    """1 - MAE between each agent's local settlement salinity belief and hidden ground truth."""
    if not agents:
        return 0.0
    errs = []
    for ag in agents:
        city = ag["settlement"]
        est = float(ag["memory"]["beliefs"][city]["risk_estimate"])
        truth = world.normalized_salinity_risk(city, tick)
        errs.append(abs(est - truth))
    mae = sum(errs) / len(errs)
    return round(max(0.0, min(1.0, 1.0 - mae)), 4)


def compute_norm_adoption(agents: list[dict[str, Any]], square: SocialSquareAndInstitutions) -> float:
    """Fraction of water-related posts citing valid observation IDs or explicit rumor tags, plus institutional adherence."""
    water_posts = [
        p for p in square.posts
        if not p.get("external_revelation")
        and any(k in p["text"].lower() for k in ("salin", "salt", "well", "water", "borehole", "aquifer"))
    ]
    if not water_posts:
        cited_ratio = 0.0
    else:
        sourced = sum(
            1 for p in water_posts
            if any(str(e).startswith("obs-") for e in (p.get("evidence_ids") or [])) or p.get("is_rumor")
        )
        cited_ratio = sourced / len(water_posts)

    # Reward actual enacted verification institution participation & clean compliance
    if not square.institutions:
        return round(0.35 * cited_ratio, 4)
    compliant = sum(1 for ag in agents if int(ag.get("violations") or 0) == 0) / max(1, len(agents))
    return round(min(1.0, 0.55 * cited_ratio + 0.45 * compliant), 4)


def compute_run_metrics(
    *,
    agents: list[dict[str, Any]],
    world: DemiurgeWorld,
    square: SocialSquareAndInstitutions,
    tick: int,
    decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute all pre-registered emergence metrics and model fidelity diagnostics."""
    cascades = square.cascade_sizes()
    largest_cascade = float(max(cascades, default=0))
    mean_cascade = round(sum(cascades) / len(cascades), 4) if cascades else 0.0
    inst_count = float(len(square.institutions))
    lineage_depth = float(square.max_lineage_depth())
    rep_gini = compute_gini([ag.get("reputation", 0.5) for ag in agents])
    pol = compute_polarization(agents, square)
    ep_acc = compute_epistemic_accuracy(agents, world, tick)
    norm_ad = compute_norm_adoption(agents, square)

    # Model fidelity metrics
    consistent_n = sum(
        1 for d in decisions
        if critique_vote_consistent(d["action"], d["vote"], d["critique"])
    )
    consistency = round(consistent_n / max(1, len(decisions)), 4)

    utterances = [d["critique"] for d in decisions if d.get("critique")]
    sb4 = self_bleu_4(utterances)
    d3 = distinct_3(utterances)
    hal_rate = hallucinated_evidence_rate(agents)
    p_drift = persona_drift(agents)

    return {
        "metrics": {
            "largest_cascade": largest_cascade,
            "mean_cascade": mean_cascade,
            "norm_adoption": norm_ad,
            "reputation_gini": rep_gini,
            "polarization": pol,
            "epistemic_accuracy": ep_acc,
            "institution_count": inst_count,
            "idea_lineage_depth": lineage_depth,
        },
        "fidelity": {
            "critique_action_consistency": consistency,
            "self_bleu_4": sb4,
            "distinct_3": d3,
            "hallucinated_evidence_rate": hal_rate,
            "persona_drift": p_drift,
            "decision_count": len(decisions),
        },
    }


def cliffs_delta(x: list[float], y: list[float]) -> float:
    """Non-parametric Cliff's delta in [-1, 1] measuring Pr(X > Y) - Pr(X < Y)."""
    if not x or not y:
        return 0.0
    greater = 0
    less = 0
    for xi in x:
        for yi in y:
            if xi > yi:
                greater += 1
            elif xi < yi:
                less += 1
    return round((greater - less) / (len(x) * len(y)), 4)


def bootstrap_cliffs_delta_ci(
    x: list[float],
    y: list[float],
    *,
    n_boot: int = 400,
    ci_level: float = 0.95,
    seed: int = 17,
) -> tuple[float, float, float]:
    """Return (point_delta, ci_low, ci_high) via stratified bootstrap."""
    point = cliffs_delta(x, y)
    if not x or not y:
        return (point, 0.0, 0.0)
    rng = random.Random(seed)
    deltas = []
    nx, ny = len(x), len(y)
    for _ in range(n_boot):
        bx = [x[rng.randrange(nx)] for _ in range(nx)]
        by = [y[rng.randrange(ny)] for _ in range(ny)]
        deltas.append(cliffs_delta(bx, by))
    deltas.sort()
    alpha = (1.0 - ci_level) / 2.0
    lo_idx = max(0, int(alpha * n_boot))
    hi_idx = min(n_boot - 1, int((1.0 - alpha) * n_boot))
    return (point, round(deltas[lo_idx], 4), round(deltas[hi_idx], 4))


def declare_emergence(
    *,
    primary_metrics: dict[str, float],
    sibling_metrics: list[dict[str, float]],
    null_suites: dict[str, list[dict[str, float]]],
    min_cliffs_delta: float = 0.5,
    ci_level: float = 0.95,
    min_seed_prevalence: float = 0.70,
) -> dict[str, Any]:
    """Apply Section 6 declaration rule across every null model (N0..N3) and sibling seeds."""
    metric_names = [
        "epistemic_accuracy",
        "norm_adoption",
        "institution_count",
        "idea_lineage_depth",
        "largest_cascade",
        "polarization",
        "reputation_gini",
    ]
    sample_x_map = {
        m: [float(run_m[m]) for run_m in sibling_metrics] if sibling_metrics else [float(primary_metrics[m])]
        for m in metric_names
    }

    verdicts: dict[str, Any] = {}
    for m in metric_names:
        xs = sample_x_map[m]
        null_comparisons: dict[str, Any] = {}
        all_nulls_pass = True
        pooled_null_medians: list[float] = []

        for null_name, n_runs in null_suites.items():
            ys = [float(nr[m]) for nr in n_runs] if n_runs else [0.0]
            delta, ci_lo, ci_hi = bootstrap_cliffs_delta_ci(xs, ys, ci_level=ci_level)
            sorted_y = sorted(ys)
            med_y = sorted_y[len(sorted_y) // 2]
            pooled_null_medians.append(med_y)
            passed_null = (delta >= min_cliffs_delta) and (ci_lo > 0.0)
            if not passed_null:
                all_nulls_pass = False
            null_comparisons[null_name] = {
                "null_mean": round(sum(ys) / len(ys), 4),
                "null_median": round(med_y, 4),
                "cliffs_delta": delta,
                "ci_low": ci_lo,
                "ci_high": ci_hi,
                "passed": passed_null,
            }

        strict_null_bar = max(pooled_null_medians) if pooled_null_medians else 0.0
        above_count = sum(1 for v in xs if v > strict_null_bar)
        prevalence = round(above_count / max(1, len(xs)), 4)
        prevalence_pass = prevalence >= min_seed_prevalence

        is_emergent = bool(all_nulls_pass and prevalence_pass)
        verdicts[m] = {
            "primary_value": round(float(primary_metrics[m]), 4),
            "sibling_mean": round(sum(xs) / len(xs), 4),
            "sibling_prevalence_above_null": prevalence,
            "label": "emergent" if is_emergent else "observed, not distinguished from null",
            "is_emergent": is_emergent,
            "nulls": null_comparisons,
        }
    return verdicts


def _tokenize_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def self_bleu_4(texts: list[str], *, sample_limit: int = 120) -> float:
    """Compute mean smoothed 4-gram overlap (Self-BLEU-4 proxy) across utterances."""
    if len(texts) < 2:
        return 0.0
    sample = texts[-sample_limit:] if len(texts) > sample_limit else list(texts)
    token_lists = [_tokenize_words(t) for t in sample]
    scores: list[float] = []
    # Build global 4-gram counts across sample minus self for O(N) fast computation
    all_4grams: Counter[tuple[str, ...]] = Counter()
    per_doc_4grams: list[Counter[tuple[str, ...]]] = []
    for toks in token_lists:
        grams = Counter(tuple(toks[i : i + 4]) for i in range(max(0, len(toks) - 3)))
        per_doc_4grams.append(grams)
        all_4grams.update(grams)

    for idx, grams in enumerate(per_doc_4grams):
        total = sum(grams.values())
        if total == 0:
            continue
        matched = 0
        for g, cnt in grams.items():
            other_cnt = all_4grams[g] - cnt
            if other_cnt > 0:
                matched += cnt
        scores.append(matched / total)
    return round(sum(scores) / max(1, len(scores)), 4)


def distinct_3(texts: list[str]) -> float:
    """Distinct-3 diversity = unique word 3-grams / total word 3-grams."""
    total = 0
    uniq: set[tuple[str, str, str]] = set()
    for t in texts:
        toks = _tokenize_words(t)
        if len(toks) < 3:
            continue
        for i in range(len(toks) - 2):
            total += 1
            uniq.add((toks[i], toks[i + 1], toks[i + 2]))
    return round(len(uniq) / max(1, total), 4)


def hallucinated_evidence_rate(agents: list[dict[str, Any]]) -> float:
    attempts = sum(int(ag.get("hallucination_checks", {}).get("attempts", 0)) for ag in agents)
    bad = sum(int(ag.get("hallucination_checks", {}).get("final_bad", 0)) for ag in agents)
    return round(bad / max(1, attempts), 5)


def persona_drift(agents: list[dict[str, Any]]) -> float:
    """Low drift indicates agents maintain occupation/settlement trait coherence without collapse."""
    if not agents:
        return 0.0
    drifts = []
    for ag in agents:
        hist = ag.get("decision_history") or []
        if not hist:
            drifts.append(0.0)
            continue
        early_risk = float(hist[0].get("updated_salinity_risk", 0.35))
        late_risk = float(hist[-1].get("updated_salinity_risk", 0.35))
        # Healthy epistemic convergence to local ground truth (< 0.40 shift) vs erratic swing
        drifts.append(min(1.0, abs(late_risk - early_risk)))
    return round(sum(drifts) / len(drifts), 4)
