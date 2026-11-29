import json
import tempfile
import unittest
from pathlib import Path

from universe import embeddings, engine, ledger, personas


class TestUniverseWithinUniverse(unittest.TestCase):
    def test_semantic_embeddings_and_cosine_similarity(self) -> None:
        v_ai_1 = embeddings.embed_text("autonomous ai agents compute orbital silicon")
        v_ai_2 = embeddings.embed_text("synthetic autonomous ai model compute infrastructure")
        v_skeptic = embeddings.embed_text("audit warning bubble failure risk skeptic")

        self.assertEqual(len(v_ai_1), embeddings.DIM)
        self.assertGreater(embeddings.cosine_similarity(v_ai_1, v_ai_2), embeddings.cosine_similarity(v_ai_1, v_skeptic))
        self.assertIn("ai_autonomy", embeddings.dominant_concepts("autonomous ai agent compute"))

    def test_persona_bias_divergence_and_memory_graph(self) -> None:
        media = {
            "id": "m-test-1",
            "title": "Autonomous AI orbital silicon swarm reaches 10x compute",
            "text": "autonomous ai agents orbital silicon compute abundance",
            "author_id": "seed-stream",
            "concepts": ["ai_autonomy", "hardware_infra"],
            "upvotes": 4,
            "downvotes": 0,
            "depth": 0,
        }
        mem: dict = {}
        nova = personas.DEFAULT_PERSONAS[0]
        kaelen = personas.DEFAULT_PERSONAS[1]

        ev_nova = personas.evaluate_against_persona(nova, media, mem)
        ev_kaelen = personas.evaluate_against_persona(kaelen, media, mem)
        self.assertGreater(ev_nova["resonance"], ev_kaelen["resonance"])
        self.assertEqual(ev_nova["vote"], 1)
        self.assertIn("m-test-1", mem["nova-7"]["seen_ids"])
        self.assertIn("seed-stream", mem["nova-7"]["trust"])

    def test_sha256_ledger_verification_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lpath = Path(tmp) / "ledger.jsonl"
            ledger.append_event(lpath, tick=1, event_type="MEDIA_INGESTED", actor_id="seed", target_id="m1", data={"title": "Test"})
            ledger.append_event(lpath, tick=1, event_type="VOTE_CAST", actor_id="nova-7", target_id="m1", data={"vote": 1})

            ok, count, _ = ledger.verify_ledger(lpath)
            self.assertTrue(ok)
            self.assertEqual(count, 2)

            # Corrupt payload in line 2 and confirm verification fails
            lines = lpath.read_text(encoding="utf-8").splitlines()
            bad = json.loads(lines[1])
            bad["data"]["vote"] = -99
            lines[1] = json.dumps(bad)
            lpath.write_text("\n".join(lines) + "\n", encoding="utf-8")

            ok2, _, msg = ledger.verify_ledger(lpath)
            self.assertFalse(ok2)
            self.assertIn("Tampered", msg)

    def test_multi_tick_simulation_spawns_remixes_and_trends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ddir = Path(tmp)
            state = {}
            for _ in range(4):
                state = engine.run_tick(ddir)

            self.assertEqual(state["tick"], 4)
            self.assertTrue(state["ledger"]["verified"])
            self.assertGreater(state["ledger"]["total_events"], 20)
            self.assertGreaterEqual(state["metrics"]["total_remixes"], 1)
            self.assertTrue((ddir / "universe_state.json").exists())
            self.assertTrue((ddir / "memory_graph.json").exists())


if __name__ == "__main__":
    unittest.main()
