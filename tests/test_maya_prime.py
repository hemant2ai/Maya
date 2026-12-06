"""Acceptance test suite for Maya-Prime v2 (criteria 1-8)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from maya_prime.ed25519_pure import derive_keypair, sign, verify
from maya_prime.metrics import declare_emergence
from maya_prime.runner import run_simulation, verify_run


class MayaPrimeAcceptanceTests(unittest.TestCase):
    def test_01_rfc8032_ed25519_vector_1(self) -> None:
        seed = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        expected_pk = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        expected_sig = bytes.fromhex(
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
        )
        sk, pk = derive_keypair(seed)
        self.assertEqual(pk, expected_pk)
        self.assertEqual(sign(sk, pk, b""), expected_sig)
        self.assertTrue(verify(pk, b"", expected_sig))
        self.assertFalse(verify(pk, b"x", expected_sig))

    def test_02_fresh_run_verify_and_exact_cassette_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rdir = Path(tmp) / "run-test"
            res = run_simulation(
                rdir,
                run_id="run-test",
                seed=12345,
                num_agents=18,
                ticks=36,
                mode="normal",
                intervention={"tick": 16, "settlement": "Saltmarsh", "aid_water": 2.5},
                write_artifacts=True,
                record_snapshots=True,
            )
            self.assertTrue(res["commit_reveal_verified"])
            ver = verify_run(rdir)
            self.assertTrue(ver["verified"], f"Verification failed: {ver}")
            self.assertTrue(ver["replay_verified"])
            self.assertEqual(ver["final_state_hash"], ver["replayed_state_hash"])

            # Fidelity checks inside tolerance
            fid = res["fidelity"]
            self.assertGreaterEqual(fid["critique_action_consistency"], 0.90)
            self.assertLess(fid["self_bleu_4"], 0.35)
            self.assertGreater(fid["distinct_3"], 0.70)
            self.assertLess(fid["hallucinated_evidence_rate"], 0.02)

            # Single-byte tamper in ledger.jsonl MUST fail verify_run
            tamper_dir = Path(tmp) / "run-tamper"
            shutil.copytree(rdir, tamper_dir)
            ledger = tamper_dir / "ledger.jsonl"
            buf = bytearray(ledger.read_bytes())
            pos = len(buf) // 2
            while pos < len(buf) - 2 and buf[pos] in (10, 13, 34, 92):
                pos += 1
            buf[pos] = ord("Q") if buf[pos] != ord("Q") else ord("W")
            ledger.write_bytes(bytes(buf))
            ver_bad = verify_run(tamper_dir)
            self.assertFalse(ver_bad["verified"])
            self.assertFalse(ver_bad["ledger_ok"])

    def test_03_random_n3_baseline_is_never_labeled_emergent(self) -> None:
        n3_runs = [
            run_simulation(
                None,
                run_id=f"n3-{i}",
                seed=700 + i,
                num_agents=18,
                ticks=36,
                mode="null_n3_random",
                write_artifacts=False,
            )["metrics"]
            for i in range(6)
        ]
        verdicts = declare_emergence(
            primary_metrics=n3_runs[0],
            sibling_metrics=n3_runs,
            null_suites={"N0": n3_runs, "N1": n3_runs, "N2": n3_runs, "N3": n3_runs},
            min_cliffs_delta=0.5,
            ci_level=0.95,
            min_seed_prevalence=0.70,
        )
        for metric_name, v in verdicts.items():
            self.assertFalse(v["is_emergent"], f"N3 random baseline falsely labeled emergent on {metric_name}")
            self.assertEqual(v["label"], "observed, not distinguished from null")

    def test_04_committed_run_0001_if_present_verifies(self) -> None:
        rdir = Path(__file__).resolve().parent.parent / "runs" / "run-0001"
        if rdir.exists():
            ver = verify_run(rdir)
            self.assertTrue(ver["verified"], f"runs/run-0001 verification failed: {ver}")

    def test_05_seeder_interview_and_what_if(self) -> None:
        from maya_prime.seeder import build_scenario_from_text, interview_agent, simulate_seeded_scenario, simulate_what_if

        scn = build_scenario_from_text("RBI proposes 100% INR reserve rules for Indian Stablecoin issuers and Fintech UPI apps.")
        self.assertEqual(scn["domain"], "Fintech & Regulation")
        self.assertIn("RBI", scn["entities"])
        self.assertEqual(scn["persona_count"], 120)

        scn_big = build_scenario_from_text("Sarvam AI launches open-weight voice agents for Bharat.", num_agents=300)
        self.assertEqual(scn_big["persona_count"], 300)
        sim_big = simulate_seeded_scenario(scn_big, ticks=24)
        self.assertEqual(sim_big["persona_count"], 300)
        self.assertFalse(sim_big["llm_powered"])

        sim_live = simulate_seeded_scenario(
            scn_big,
            ticks=12,
            use_live=True,
            api_key="test-key",
            post_fn=lambda u, b: {
                "top_objections": ["Latency on rural 4G networks", "Enterprise data residency", "Pricing clarity"],
                "recommended_action": "Publish 4G latency benchmarks and SOC2 roadmap before launch.",
                "sample_feed": [{"hub": "Enterprise Buyers", "role": "CTO", "stance": "Skeptical", "text": "Need on-prem option."}],
            },
        )
        self.assertTrue(sim_live["llm_powered"])
        self.assertEqual(sim_live["decision_report"]["top_objections"][0], "Latency on rural 4G networks")
        self.assertEqual(sim_live["sample_feed"][0]["role"], "CTO")

        sim = simulate_seeded_scenario(scn, ticks=24)
        dr = sim["decision_report"]
        self.assertEqual(dr["support_pct"] + dr["skeptical_pct"] + dr["undecided_pct"], 100)
        self.assertTrue(dr["top_objections"])
        self.assertTrue(dr["recommended_action"])
        self.assertEqual(len(dr["hub_breakdown"]), 6)

        ag = {
            "agent_id": "ag-01",
            "name": "Asha Rao",
            "settlement": "Saltmarsh",
            "occupation": "well_tester",
            "local_belief_risk": 0.62,
            "reputation": 0.8,
            "violations": 0,
            "trust": {"ag-02": 0.91},
            "recent_episodes": [{"tick": 5, "summary": "Tested Saltmarsh well.", "evidence_ids": ["obs-5"]}],
            "reflections": ["Salinity is rising."],
            "last_decision": {"action": "test_well", "critique": "Verified sample obs-5."},
        }
        rep = interview_agent(ag, "Who do you trust most?")
        self.assertIn("ag-02", rep["answer"])
        self.assertEqual(rep["cited_evidence"], ["obs-5"])

        wf = simulate_what_if(
            {"snapshots": [{"mean_belief_risk": {"Saltmarsh": 0.2, "Eastbank": 0.2}}], "settlement_graph": {"Saltmarsh": {"Eastbank": 0.5}}},
            "Saltmarsh",
            0.2,
        )
        self.assertEqual(wf["projected_risk"]["Saltmarsh"], 0.4)
        self.assertGreater(wf["projected_risk"]["Eastbank"], 0.2)

    def test_06_multiverse_and_timeline_fork(self) -> None:
        from maya_prime.multiverse import fork_universe_timeline, init_multiverse, tick_multiverse

        st = init_multiverse(agents_per_universe=100, seed=42)
        self.assertEqual(st["total_agents"], 300)
        self.assertEqual(set(st["universes"].keys()), {"the-delta", "siliconia", "agora"})
        for u in st["universes"].values():
            self.assertEqual(len(u["agents"]), 100)
            self.assertEqual(u["epoch"], 6)

        with tempfile.TemporaryDirectory() as tmp:
            mpath = Path(tmp) / "multiverse_state.json"
            st2 = tick_multiverse(mpath, steps=2, agents_per_universe=50)
            self.assertEqual(st2["total_agents"], 150)
            self.assertEqual(st2["universes"]["siliconia"]["epoch"], 7)

        fk = fork_universe_timeline(st["universes"]["siliconia"], "truth_reveal", "Core-0", steps=8)
        self.assertEqual(len(fk["timeline_a"]), 8)
        self.assertEqual(len(fk["timeline_b"]), 8)
        self.assertIn("truth_accuracy_delta", fk["divergence"])


if __name__ == "__main__":
    unittest.main()
