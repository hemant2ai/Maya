"""Maya-Prime CLI: run simulations, verify tamper-evident logs + replay, and explore forks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from maya_prime.runner import run_full_suite, run_simulation, verify_run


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

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
