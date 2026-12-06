"""Maya-Prime CLI: run simulations, verify tamper-evident logs + replay, and explore forks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from maya_prime.runner import run_full_suite, run_simulation, verify_run
from maya_prime.multiverse import fork_universe_timeline, tick_multiverse
from maya_prime.seeder import build_scenario_from_text, interview_agent, simulate_seeded_scenario, simulate_what_if


ROOT_DIR = Path(__file__).resolve().parent


def _resolve_run_dir(run_arg: str) -> Path:
    p = Path(run_arg)
    if p.exists() and (p / "manifest.json").exists():
        return p
    candidate = ROOT_DIR / "runs" / run_arg
    if candidate.exists():
        return candidate
    return p


def cmd_run(args: argparse.Namespace) -> int:
    res = run_full_suite(
        ROOT_DIR,
        config_path=ROOT_DIR / "config.json",
        run_id=args.run_id,
        seed=args.seed,
        ticks=args.ticks,
        num_agents=args.agents,
        null_seeds=args.null_seeds,
        fork_seeds=args.fork_seeds,
    )
    rep = res["report"]
    ver = res["verification"]
    fid = rep["fidelity_audit"]
    print(f"Run ID: {rep['metadata']['run_id']}")
    print(f"Final state hash: {rep['metadata']['final_state_hash']}")
    print(f"Verify ledger+commit+replay: {'PASS' if ver['verified'] else 'FAIL'} ({ver['verified_events']} events)")
    print(
        f"Fidelity -> consistency={fid['critique_action_consistency']:.3f}, "
        f"self_bleu_4={fid['self_bleu_4']:.4f}, distinct_3={fid['distinct_3']:.4f}, "
        f"hallucinated={fid['hallucinated_evidence_rate']:.4f}"
    )
    print("Emergence Verdicts:")
    for k, v in rep["emergence_declarations"].items():
        print(f"  - {k}: {v['label']} (run={v['primary_value']}, prevalence={v['sibling_prevalence_above_null']:.2f})")
    return 0 if ver["verified"] else 1


def cmd_verify(args: argparse.Namespace) -> int:
    run_dir = _resolve_run_dir(args.run)
    if not (run_dir / "manifest.json").exists():
        print(f"FAIL: run directory not found or incomplete: {run_dir}", file=sys.stderr)
        return 2
    ver = verify_run(run_dir)
    print(json.dumps(ver, indent=2))
    return 0 if ver["verified"] else 1


def cmd_report(args: argparse.Namespace) -> int:
    run_dir = _resolve_run_dir(args.run)
    md_path = run_dir / "RUN_REPORT.md"
    if not md_path.exists():
        print(f"Report not found at {md_path}", file=sys.stderr)
        return 2
    print(md_path.read_text(encoding="utf-8"))
    return 0


def cmd_tamper_demo(args: argparse.Namespace) -> int:
    """Demonstrate single-byte tamper detection without permanently corrupting the main run."""
    import shutil
    import tempfile

    src_dir = _resolve_run_dir(args.run)
    with tempfile.TemporaryDirectory() as tmp:
        copy_dir = Path(tmp) / "tampered_run"
        shutil.copytree(src_dir, copy_dir)
        before = verify_run(copy_dir)
        ledger_file = copy_dir / "ledger.jsonl"
        raw = bytearray(ledger_file.read_bytes())
        # Flip one ASCII character inside a mid-file JSON line while leaving valid file structure intact
        mid = len(raw) // 2
        while mid < len(raw) - 2 and raw[mid] in (ord("\n"), ord("\r"), ord('"'), ord("\\")):
            mid += 1
        raw[mid] = ord("Z") if raw[mid] != ord("Z") else ord("Y")
        ledger_file.write_bytes(bytes(raw))
        after = verify_run(copy_dir)
        print(f"Before 1-byte edit: verified={before['verified']} ({before['detail']})")
        print(f"After  1-byte edit: verified={after['verified']} ({after['detail']})")
        return 0 if (before["verified"] and not after["verified"]) else 1


def cmd_seed(args: argparse.Namespace) -> int:
    text = args.text or ""
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    if not text.strip():
        print("Provide --text or --file with scenario content.", file=sys.stderr)
        return 2
    scn = build_scenario_from_text(text, title=args.title or "", seed=args.seed, num_agents=args.agents)
    if args.run:
        scn["simulation"] = simulate_seeded_scenario(scn, ticks=args.ticks, use_live=args.live)
    out_path = Path(args.out) if args.out else (ROOT_DIR / "data" / "seeded_scenario.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(scn, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Seeded Scenario: {scn['title']} ({scn['domain']})")
    print(f"Entities ({len(scn['entities'])}): {', '.join(scn['entities'])}")
    print(f"Stakeholder Hubs ({len(scn['stakeholder_hubs'])}): {', '.join(scn['stakeholder_hubs'])}")
    print(f"Generated {scn['persona_count']} personas -> {out_path}")
    if args.run:
        dr = scn["simulation"]["decision_report"]
        print(f"Simulation ({args.ticks} ticks) -> Support: {dr['support_pct']}% | Skeptical: {dr['skeptical_pct']}% | Undecided: {dr['undecided_pct']}%")
        print(f"Recommended Action: {dr['recommended_action']}")
    return 0


def cmd_interview(args: argparse.Namespace) -> int:
    portal_path = ROOT_DIR / "data" / "maya_prime_portal.json"
    if not portal_path.exists():
        print(f"Portal JSON not found at {portal_path}. Run `python maya.py run` first.", file=sys.stderr)
        return 2
    portal = json.loads(portal_path.read_text(encoding="utf-8"))
    agents = portal.get("agents") or []
    target = next((a for a in agents if a.get("agent_id") == args.agent or a.get("name", "").lower() == args.agent.lower()), None)
    if not target:
        print(f"Agent '{args.agent}' not found.", file=sys.stderr)
        return 2
    res = interview_agent(target, args.question, portal_data=portal)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_multiverse_tick(args: argparse.Namespace) -> int:
    state_path = ROOT_DIR / "data" / "multiverse_state.json"
    st = tick_multiverse(state_path, steps=args.steps, agents_per_universe=args.agents)
    print(f"Multiverse Updated -> {st['total_agents']} autonomous agents across {len(st['universes'])} universes")
    for uid, u in st["universes"].items():
        h = u["history"][-1] if u["history"] else {}
        print(f"  - {u['name']}: Epoch {u['epoch']} | Truth={h.get('truth_accuracy', 0):.3f} | Stability={h.get('stability', 0):.3f} | Rule={u['rule_active']}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    portal_path = ROOT_DIR / "data" / "maya_prime_portal.json"
    mv_path = ROOT_DIR / "data" / "multiverse_state.json"

    class MayaHandler(SimpleHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/api/multiverse":
                st = json.loads(mv_path.read_text(encoding="utf-8")) if mv_path.exists() else tick_multiverse(mv_path, steps=1)
                self._send_json(200, st)
                return
            super().do_GET()

        def do_POST(self) -> None:
            ln = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(ln).decode("utf-8")) if ln > 0 else {}
            if self.path == "/api/multiverse/tick":
                st = tick_multiverse(mv_path, steps=max(1, min(20, int(body.get("steps") or 1))))
                self._send_json(200, st)
                return
            if self.path == "/api/multiverse/fork":
                st = json.loads(mv_path.read_text(encoding="utf-8")) if mv_path.exists() else tick_multiverse(mv_path, steps=1)
                uid = str(body.get("universe_id") or "the-delta")
                u = st["universes"].get(uid)
                if not u:
                    self._send_json(404, {"error": "Universe not found"})
                    return
                res = fork_universe_timeline(u, str(body.get("intervention") or "truth_reveal"), str(body.get("district") or u["districts"][0]), steps=int(body.get("steps") or 12))
                self._send_json(200, res)
                return
            if self.path == "/api/seed":
                try:
                    scn = build_scenario_from_text(str(body.get("text") or ""), title=str(body.get("title") or ""), num_agents=int(body.get("agents") or 120))
                    if body.get("run", True):
                        scn["simulation"] = simulate_seeded_scenario(
                            scn,
                            ticks=int(body.get("ticks") or 24),
                            use_live=bool(body.get("use_live", False)),
                            api_key=str(body.get("api_key") or ""),
                        )
                    self._send_json(200, scn)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return
            portal = json.loads(portal_path.read_text(encoding="utf-8")) if portal_path.exists() else {}
            if self.path == "/api/interview":
                aid = str(body.get("agent_id") or "")
                ag = next((a for a in portal.get("agents", []) if a.get("agent_id") == aid), None)
                if not ag:
                    self._send_json(404, {"error": "Agent not found"})
                    return
                self._send_json(200, interview_agent(ag, str(body.get("question") or ""), portal_data=portal))
                return
            if self.path == "/api/whatif":
                self._send_json(200, simulate_what_if(portal, str(body.get("settlement") or ""), float(body.get("delta") or 0.0)))
                return
            self._send_json(404, {"error": "Unknown endpoint"})

    handler = partial(MayaHandler, directory=str(ROOT_DIR))
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Maya Interactive Sandbox running at http://127.0.0.1:{args.port}/simple.html (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="maya.py", description="Maya-Prime Artificial World & Emergence Engine")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run primary simulation, null models N0..N3, counterfactuals & verification")
    p_run.add_argument("--run-id", default=None)
    p_run.add_argument("--seed", type=int, default=None)
    p_run.add_argument("--ticks", type=int, default=None)
    p_run.add_argument("--agents", type=int, default=None)
    p_run.add_argument("--null-seeds", type=int, default=None)
    p_run.add_argument("--fork-seeds", type=int, default=None)
    p_run.set_defaults(func=cmd_run)

    p_ver = sub.add_parser("verify", help="Verify Ed25519 signatures, Merkle roots, commit-reveal & deterministic replay")
    p_ver.add_argument("--run", required=True, help="Run ID (e.g. run-0001) or path")
    p_ver.set_defaults(func=cmd_verify)

    p_rep = sub.add_parser("report", help="Print Part B Markdown run report")
    p_rep.add_argument("--run", required=True)
    p_rep.set_defaults(func=cmd_report)

    p_tam = sub.add_parser("tamper-demo", help="Verify a single-byte tamper in ledger.jsonl is immediately caught")
    p_tam.add_argument("--run", default="run-0001")
    p_tam.set_defaults(func=cmd_tamper_demo)

    p_seed = sub.add_parser("seed", help="Seed and simulate a custom scenario (entities, hubs, personas) from text or file")
    p_seed.add_argument("--text", default="", help="Scenario brief text")
    p_seed.add_argument("--file", default="", help="Path to scenario brief text file")
    p_seed.add_argument("--title", default="", help="Optional scenario title")
    p_seed.add_argument("--seed", type=int, default=2026)
    p_seed.add_argument("--agents", type=int, default=120, help="Number of diverse personas to spawn (12-2000)")
    p_seed.add_argument("--run", action="store_true", help="Run stakeholder simulation and print Decision Report")
    p_seed.add_argument("--live", action="store_true", help="Use GEMINI_API_KEY for domain-specific objections & stakeholder quotes")
    p_seed.add_argument("--ticks", type=int, default=24, help="Simulation ticks when --run is set")
    p_seed.add_argument("--out", default="", help="Output JSON path (default: data/seeded_scenario.json)")
    p_seed.set_defaults(func=cmd_seed)

    p_int = sub.add_parser("interview", help="Interview a simulated agent grounded in its 4-tier memory")
    p_int.add_argument("--agent", required=True, help="Agent ID or name")
    p_int.add_argument("--question", required=True, help="Question to ask")
    p_int.set_defaults(func=cmd_interview)

    p_mv = sub.add_parser("multiverse-tick", help="Advance all 3 parallel universes (300+ agents) & save data/multiverse_state.json")
    p_mv.add_argument("--steps", type=int, default=3, help="Number of ticks to advance")
    p_mv.add_argument("--agents", type=int, default=100, help="Agents per universe when initializing")
    p_mv.set_defaults(func=cmd_multiverse_tick)

    p_srv = sub.add_parser("serve", help="Start local interactive Maya Matrix server")
    p_srv.add_argument("--port", type=int, default=8765)
    p_srv.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
