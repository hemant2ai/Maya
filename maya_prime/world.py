"""The Demiurge: 6-settlement Delta geography, hidden ground-truth commit-reveal & resource physics."""

from __future__ import annotations

import hashlib
import math
import random
from typing import Any

from .ledger import canonical_json, sha256_prefixed

SETTLEMENTS: list[str] = ["Eastbank", "Mill Ford", "Saltmarsh", "Highridge", "Port Reed", "Ashgrove"]

SETTLEMENT_GRAPH: dict[str, dict[str, int]] = {
    "Eastbank": {"Mill Ford": 1, "Saltmarsh": 2, "Port Reed": 2},
    "Mill Ford": {"Eastbank": 1, "Highridge": 1, "Ashgrove": 2},
    "Saltmarsh": {"Eastbank": 2, "Port Reed": 1},
    "Highridge": {"Mill Ford": 1, "Ashgrove": 1},
    "Port Reed": {"Eastbank": 2, "Saltmarsh": 1, "Ashgrove": 2},
    "Ashgrove": {"Mill Ford": 2, "Highridge": 1, "Port Reed": 2},
}

DEFAULT_ATTENTION_BUDGET = 4


class DemiurgeWorld:
    """Simulated physical & economic environment evolving independently of any observer."""

    def __init__(self, *, seed: int, total_ticks: int) -> None:
        self.seed = seed
        self.total_ticks = total_ticks
        self.rng = random.Random(seed)
        self.commitment_salt = hashlib.sha256(f"maya-prime-salt:{seed}".encode("utf-8")).hexdigest()[:32]
        self.latent_trajectory = self._generate_latent_trajectory(seed, total_ticks)
        self.commitment_hash = sha256_prefixed(
            canonical_json({"salt": self.commitment_salt, "trajectory": self.latent_trajectory})
        )
        self.observations: dict[str, dict[str, Any]] = {}
        self.obs_counter = 0
        self.harvest_totals: dict[str, float] = {s: 0.0 for s in SETTLEMENTS}
        self.weather_history: list[float] = []

    @staticmethod
    def _generate_latent_trajectory(seed: int, total_ticks: int) -> dict[str, Any]:
        tr_rng = random.Random(seed ^ 0xA5A5F1)
        salinity: dict[str, list[float]] = {}
        base_sal = {"Eastbank": 1.32, "Mill Ford": 1.15, "Saltmarsh": 1.65, "Highridge": 0.85, "Port Reed": 1.25, "Ashgrove": 0.95}
        drift = {"Eastbank": 0.0085, "Mill Ford": 0.0025, "Saltmarsh": 0.004, "Highridge": 0.0005, "Port Reed": 0.003, "Ashgrove": 0.001}
        for s in SETTLEMENTS:
            series = []
            cur = base_sal[s]
            for t in range(total_ticks + 1):
                cur = max(0.5, min(3.5, cur + drift[s] + tr_rng.gauss(0.0, 0.015)))
                series.append(round(cur, 4))
            salinity[s] = series

        price_index: list[float] = []
        disease_prev: list[float] = []
        p_cur = 1.0
        d_cur = 0.04
        for t in range(total_ticks + 1):
            p_cur = max(0.6, min(2.8, p_cur + (0.002 if t > total_ticks // 4 else 0.0) + tr_rng.gauss(0.0, 0.02)))
            d_cur = max(0.01, min(0.45, d_cur + 0.0004 + tr_rng.gauss(0.0, 0.005)))
            price_index.append(round(p_cur, 4))
            disease_prev.append(round(d_cur, 4))

        return {"salinity": salinity, "price_index": price_index, "disease_prevalence": disease_prev}

    def true_salinity(self, settlement: str, tick: int) -> float:
        idx = max(0, min(tick, len(self.latent_trajectory["salinity"][settlement]) - 1))
        return float(self.latent_trajectory["salinity"][settlement][idx])

    def true_price_index(self, tick: int) -> float:
        idx = max(0, min(tick, len(self.latent_trajectory["price_index"]) - 1))
        return float(self.latent_trajectory["price_index"][idx])

    def normalized_salinity_risk(self, settlement: str, tick: int) -> float:
        """Map true salinity mS/cm into [0, 1] ground truth for epistemic belief comparison."""
        sal = self.true_salinity(settlement, tick)
        return round(max(0.0, min(1.0, (sal - 1.0) / 1.5)), 4)

    def sample_observation(self, settlement: str, tick: int, kind: str = "salinity") -> dict[str, Any]:
        self.obs_counter += 1
        obs_id = f"obs-{self.obs_counter:04d}"
        if kind == "price":
            true_v = self.true_price_index(tick)
            noisy = round(max(0.5, true_v + self.rng.gauss(0.0, 0.08)), 3)
            rec = {"obs_id": obs_id, "tick": tick, "settlement": settlement, "kind": "price", "reading": noisy, "unit": "idx"}
        else:
            true_v = self.true_salinity(settlement, tick)
            noisy = round(max(0.4, true_v + self.rng.gauss(0.0, 0.09)), 3)
            rec = {"obs_id": obs_id, "tick": tick, "settlement": settlement, "kind": "salinity", "reading": noisy, "unit": "mS/cm"}
        self.observations[obs_id] = rec
        return rec

    def step_economy_and_harvest(self, tick: int, agents: list[dict[str, Any]]) -> dict[str, Any]:
        """Hourly consumption & daily harvest yield = f(salinity, labor, weather_noise)."""
        weather = round(1.0 + self.rng.gauss(0.0, 0.10), 3)
        self.weather_history.append(weather)
        for ag in agents:
            if not ag.get("alive", True):
                continue
            ag["attention"] = DEFAULT_ATTENTION_BUDGET
            ag["resources"]["water"] = max(0.0, round(ag["resources"]["water"] - 0.15, 2))
            ag["resources"]["grain"] = max(0.0, round(ag["resources"]["grain"] - 0.12, 2))
            # Daily harvest every 24 hours
            if tick > 0 and tick % 24 == 0:
                sal = self.true_salinity(ag["settlement"], tick)
                labor = 1.4 if ag["occupation"] in ("farmer", "water_warden") else 0.6
                sal_penalty = max(0.25, 1.0 - max(0.0, sal - 1.3) * 0.45)
                yield_g = round(max(0.5, 4.5 * labor * sal_penalty * weather), 2)
                ag["resources"]["grain"] = round(ag["resources"]["grain"] + yield_g, 2)
                ag["resources"]["water"] = round(ag["resources"]["water"] + 3.8 * sal_penalty, 2)
                self.harvest_totals[ag["settlement"]] += yield_g
        return {"weather": weather, "price_index": self.true_price_index(tick)}

    def verify_commitment(self) -> bool:
        recalc = sha256_prefixed(
            canonical_json({"salt": self.commitment_salt, "trajectory": self.latent_trajectory})
        )
        return recalc == self.commitment_hash
