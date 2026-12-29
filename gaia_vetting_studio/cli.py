"""CLI entry point for ``gaia-vetting-studio``."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from .simulator import compare_naive_vs_vetted, list_presets, simulate_glare_scenario

INDEX_HTML = Path(__file__).resolve().with_name("index.html")
if not INDEX_HTML.is_file() and (INDEX_HTML.parents[1] / "gaia_vetting_studio" / "simulator.py").is_file():
    root = INDEX_HTML.parents[1]
    if (root / "pyproject.toml").is_file():
        INDEX_HTML = root / "index.html"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="gaia-vetting-studio: 7 synthetic scenarios, 23-trap atlas & offline HTML5 explorer.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-traps", help="List all 23 empirically documented survey traps.")

    p_sim = sub.add_parser("simulate", help="Compare Naive vs gaia-vetting on a synthetic trap scenario.")
    p_sim.add_argument("--scenario", default="oid_offset", choices=[
        "clean_eb", "faint_limit_bias", "single_frame_glint", "oid_offset",
        "lunar_beat", "dither_dropout", "sparse_chance_dip",
    ])
    p_sim.add_argument("--seed", type=int, default=42)
    p_sim.add_argument("--json", action="store_true")

    p_gl = sub.add_parser("glare", help="Compute 585/860 nm Planck glare ratio vs bolometric ratio.")
    p_gl.add_argument("--mg0", type=float, default=-0.8)
    p_gl.add_argument("--bprp0", type=float, default=-0.15)
    p_gl.add_argument("--m1", type=float, default=4.0)
    p_gl.add_argument("--m2", type=float, default=3.0)
    p_gl.add_argument("--period", type=float, default=120.0)
    p_gl.add_argument("--solution-type", default="SB1")

    sub.add_parser("open", help="Open the offline single-file HTML5 studio in the default browser.")

    args = parser.parse_args(argv)
    if args.cmd == "list-traps":
        for p in list_presets():
            print(f"Trap #{p.trap_number:02d}: {p.title} [{', '.join(p.surveys)}]")
        return 0
    if args.cmd == "simulate":
        res = compare_naive_vs_vetted(args.scenario, seed=args.seed)
        if args.json:
            print(json.dumps(res.to_dict(), indent=2))
        else:
            print("Synthetic demonstration. The scenario and injected parameters guide the diagnostics.")
            print(f"Scenario: {res.scenario} (seed={res.seed}, n={res.n_points})")
            print(f"  Naive:  {res.naive_verdict} -> {res.naive_flags}")
            print(f"  Vetted: {res.vetted_verdict} -> {res.vetted_flags}")
        return 0
    if args.cmd == "glare":
        print(json.dumps(simulate_glare_scenario(
            abs_g_mag_dered=args.mg0, bp_rp_dered=args.bprp0, m1_msun=args.m1,
            m2_lower_msun=args.m2, period_d=args.period, solution_type=args.solution_type,
        ), indent=2))
        return 0
    if args.cmd == "open":
        if not INDEX_HTML.is_file():
            print(f"Studio HTML missing: {INDEX_HTML}", file=sys.stderr)
            return 1
        if not webbrowser.open(INDEX_HTML.resolve().as_uri()):
            print(f"Please open {INDEX_HTML} manually", file=sys.stderr)
            return 1
        print(f"Browser launch requested for {INDEX_HTML}")
        return 0
    return 1
