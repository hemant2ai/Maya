import json
import tempfile
import unittest
from pathlib import Path

from universe import consensus, dag_ledger, embeddings, engine, ledger, personas, streams, visualizer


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
                state = engine.run_tick(ddir, stream_mode="simulated")

            self.assertEqual(state["tick"], 4)
            self.assertTrue(state["ledger"]["verified"])
            self.assertGreater(state["ledger"]["total_events"], 20)
            self.assertGreaterEqual(state["metrics"]["total_remixes"], 1)
            self.assertTrue((ddir / "universe_state.json").exists())
            self.assertTrue((ddir / "memory_graph.json").exists())

    def test_realtime_stream_ingestion_and_deduplication(self) -> None:
        def fake_json(url: str):
            if "topstories" in url:
                return [101, 102]
            if "item/101" in url:
                return {"id": 101, "title": "AI agents build protocol", "by": "alice", "score": 42, "url": "https://ex.com/101"}
            if "item/102" in url:
                return {"id": 102, "title": "Old seen story", "by": "bob", "score": 10}
            return None

        def fake_text(url: str) -> str:
            return (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<feed xmlns="http://www.w3.org/2005/Atom">'
                "<entry><id>https://arxiv.org/abs/2611.99999</id><title>Emergent Memory Graphs</title>"
                "<summary>Synthetic agents verify ledgers.</summary><author><name>Dr. Rao</name></author></entry>"
                "</feed>"
            )

        polled = streams.poll_realtime_streams({"hn:102"}, fetch_json=fake_json, fetch_text=fake_text)
        self.assertEqual([x["external_key"] for x in polled], ["hn:101", "arxiv:2611.99999"])

        with tempfile.TemporaryDirectory() as tmp:
            ddir = Path(tmp)
            s1 = engine.run_tick(ddir, stream_mode="live", prefetched_stream=polled)
            s2 = engine.run_tick(ddir, stream_mode="live", prefetched_stream=polled)
            self.assertEqual(s1["metrics"]["external_live_items"], 1)
            self.assertEqual(s2["metrics"]["external_live_items"], 2)
            self.assertTrue(s2["ledger"]["verified"])
            self.assertTrue(s2["dag"]["verified"])
            self.assertTrue(s2["dag"]["latest_block_root"])

    def test_sharded_dag_consensus_quorum_and_block_validation_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ddir = Path(tmp)
            dag_dir = ddir / "dag_shards"
            ledger_path = ddir / "ledger.jsonl"
            blocks_path = ddir / "consensus_blocks.json"

            # Concurrent shards with cross-shard parent edges
            g1 = dag_ledger.append_dag_node(
                dag_dir, shard_id="global-stream", tick=1, event_type="MEDIA_INGESTED", actor_id="seed", target_id="m1", data={"title": "Shard test"}
            )
            p1 = dag_ledger.append_dag_node(
                dag_dir, shard_id="nova-7", tick=1, event_type="REMIX_SPAWNED", actor_id="nova-7", target_id="m1",
                cross_parents=[g1["node_hash"]], data={"vote": 1, "resonance": 0.65}
            )
            p2 = dag_ledger.append_dag_node(
                dag_dir, shard_id="kaelen-vex", tick=1, event_type="CRITICAL_ANALYSIS", actor_id="kaelen-vex", target_id="m1",
                cross_parents=[g1["node_hash"]], data={"vote": -1, "resonance": -0.1}
            )

            dag_ok, dag_meta = dag_ledger.verify_dag(dag_dir)
            self.assertTrue(dag_ok)
            self.assertEqual(dag_meta["total_shards"], 3)
            self.assertEqual(dag_meta["total_nodes"], 3)

            validators = [p.persona_id for p in personas.DEFAULT_PERSONAS]
            known = {g1["node_hash"]}
            qres = consensus.run_cross_shard_consensus([p1, p2], validators, known)
            self.assertEqual(qres["finalized_count"], 2)

            # Tampered / out-of-bounds vertex must fail zero-trust quorum
            forged = {**p1, "data": {"vote": 99, "resonance": 4.2}}
            bad_q = consensus.run_cross_shard_consensus([forged], validators, set(known))
            self.assertEqual(bad_q["finalized_count"], 0)

            ledger.append_event(ledger_path, tick=1, event_type="MEDIA_INGESTED", actor_id="seed", target_id="m1", data={"title": "Shard test"})
            blk = consensus.validate_and_anchor_block(
                tick=1, dag_dir=dag_dir, ledger_path=ledger_path, blocks_path=blocks_path, consensus_res=qres
            )
            self.assertTrue(blk["hooks_passed"])
            blk_ok, blk_cnt, _ = consensus.verify_block_chain(blocks_path)
            self.assertTrue(blk_ok)
            self.assertEqual(blk_cnt, 1)

            svg_p = ddir / "maya_observatory.svg"
            s = engine.run_tick(ddir, stream_mode="simulated")
            visualizer.render_dag_and_metrics_svg(s, svg_p)
            svg_txt = svg_p.read_text(encoding="utf-8")
            self.assertIn("<svg", svg_txt)
            self.assertIn("SHARDED DAG", svg_txt)
            self.assertEqual(len(s["agent_pulse"]), len(personas.DEFAULT_PERSONAS))
            self.assertTrue(s["simple_feed"])
            self.assertIn("plain_status", s["simple_feed"][0])


if __name__ == "__main__":
    unittest.main()
