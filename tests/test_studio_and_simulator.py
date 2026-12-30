"""Offline unit & static-hygiene tests for ``gaia-vetting-studio`` (24+ checks)."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pytest

STUDIO_ROOT = Path(__file__).resolve().parents[1]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from gaia_vetting_studio import (
    ALL_STUDIO_TRAPS,
    compare_naive_vs_vetted,
    get_preset,
    list_presets,
    simulate_glare_scenario,
    simulate_light_curve,
)
from gaia_vetting_studio.cli import main as cli_main

INDEX_HTML = STUDIO_ROOT / "index.html"


# --- Trap Registry & Presets ---
def test_all_25_traps_registered() -> None:
    presets = list_presets()
    assert len(presets) == 25
    assert [p.trap_number for p in presets] == list(range(1, 26))
    assert len(ALL_STUDIO_TRAPS) == 25


def test_get_preset_valid_and_invalid() -> None:
    p14 = get_preset(14)
    assert "lunar" in p14.title.lower() or "1.0726" in p14.title
    p23 = get_preset(23)
    assert "ORBITAL_M1" in p23.title
    p25 = get_preset(25)
    assert "tidal" in p25.title.lower() or "clrcoeff" in p25.title.lower()
    with pytest.raises(KeyError):
        get_preset(99)


# --- Deterministic Light Curve Simulator ---
@pytest.mark.parametrize(
    "scenario",
    [
        "clean_eb",
        "faint_limit_bias",
        "single_frame_glint",
        "oid_offset",
        "lunar_beat",
        "dither_dropout",
        "sparse_chance_dip",
    ],
)
def test_simulate_light_curve_deterministic_and_schema(scenario: str) -> None:
    df1, m1 = simulate_light_curve(scenario, n_epochs=90, seed=123)
    df2, m2 = simulate_light_curve(scenario, n_epochs=90, seed=123)
    assert list(df1.columns) == ["mjd", "mag", "magerr", "catflags", "filtercode", "oid"]
    assert len(df1) == 90
    assert df1.equals(df2)
    assert m1 == m2


def test_naive_vs_vetted_oid_offset_trap03() -> None:
    res = compare_naive_vs_vetted("oid_offset", seed=42)
    assert res.naive_verdict == "FALSE_POSITIVE_RISK"
    assert res.vetted_verdict == "CLEANLY_REJECTED_ARTIFACT"
    assert any("TRAP03_OID_OFFSET_REMOVED" in f for f in res.vetted_flags)
    assert res.metrics["max_oid_offset_mag"] >= 0.35


def test_naive_vs_vetted_single_frame_glint_trap02() -> None:
    res = compare_naive_vs_vetted("single_frame_glint", seed=42)
    assert res.naive_verdict == "FALSE_POSITIVE_RISK"
    assert res.vetted_verdict == "CLEANLY_REJECTED_ARTIFACT"
    assert res.metrics["raw_chi2_red"] > res.metrics["trimmed_chi2_red"]


def test_naive_vs_vetted_faint_limit_bias_trap01() -> None:
    res = compare_naive_vs_vetted("faint_limit_bias", seed=42)
    assert res.metrics["raw_chi2_red"] > res.metrics["trimmed_chi2_red"]
    assert res.vetted_verdict == "CLEANLY_REJECTED_ARTIFACT"


def test_naive_vs_vetted_lunar_beat_trap14_15() -> None:
    res = compare_naive_vs_vetted("lunar_beat", seed=42)
    assert res.metrics["is_lunar_diurnal_alias"] is True
    assert res.vetted_verdict == "CLEANLY_REJECTED_ALIAS"
    assert any("LUNAR_DIURNAL_BEAT_MASKED" in f for f in res.vetted_flags)


def test_naive_vs_vetted_dither_dropout_trap17() -> None:
    res = compare_naive_vs_vetted("dither_dropout", seed=42)
    assert res.vetted_verdict == "CLEANLY_REJECTED_FALSE_DIP"


def test_naive_vs_vetted_sparse_chance_dip_trap18() -> None:
    res = compare_naive_vs_vetted("sparse_chance_dip", seed=42)
    assert res.vetted_verdict == "CLEANLY_REJECTED_FALSE_DIP"
    assert any("TRAP18_PERM_P=" in f for f in res.vetted_flags)


def test_naive_vs_vetted_clean_eb_survives() -> None:
    res = compare_naive_vs_vetted("clean_eb", seed=42, period_d=0.6137, depth_mag=0.55)
    assert res.naive_verdict == "TRUE_POSITIVE"
    assert res.metrics["is_lunar_diurnal_alias"] is False
    assert res.metrics["bls_valid"] is True
    assert res.vetted_verdict == "INJECTED_CANDIDATE_PASSES_BLS_CHECKS"


def test_simulation_result_json_strict() -> None:
    res = compare_naive_vs_vetted("oid_offset", seed=7)
    raw = json.dumps(res.to_dict(), allow_nan=False)
    assert "oid_offset" in raw


# --- Dual-band Glare Simulator ---
def test_glare_scenario_hot_ob_vs_cool_giant() -> None:
    hot = simulate_glare_scenario(abs_g_mag_dered=-1.5, bp_rp_dered=-0.25, m1_msun=6.0, m2_lower_msun=3.0, solution_type="SB1")
    cool = simulate_glare_scenario(abs_g_mag_dered=4.8, bp_rp_dered=0.85, m1_msun=1.0, m2_lower_msun=4.0, solution_type="SB1")
    assert hot["f_ratio_single_ms_860nm"] < cool["f_ratio_single_ms_860nm"]
    assert math.isfinite(hot["bolometric_l2_over_l1"])
    assert math.isfinite(cool["f_ratio_single_ms_585nm"])


# --- CLI ---
def test_cli_list_traps(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["list-traps"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Trap #01:" in out and "Trap #25:" in out


def test_cli_simulate_json(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["simulate", "--scenario", "lunar_beat", "--json"])
    assert rc == 0
    obj = json.loads(capsys.readouterr().out)
    assert obj["vetted_verdict"] == "CLEANLY_REJECTED_ALIAS"


def test_cli_glare(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli_main(["glare", "--mg0", "4.5", "--bprp0", "0.8", "--m1", "1.0", "--m2", "3.0"])
    assert rc == 0
    obj = json.loads(capsys.readouterr().out)
    assert obj["f_ratio_single_ms_860nm"] > 1.0


# --- Offline HTML5 Studio Static Hygiene Audits ---
def test_index_html_exists_and_zero_external_cdns() -> None:
    txt = INDEX_HTML.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in txt
    assert not re.search(r"<script[^>]+src=", txt, re.IGNORECASE)
    assert not re.search(r"<link[^>]+href=[\"']https?://", txt, re.IGNORECASE)
    assert "fonts.googleapis.com" not in txt
    assert "cdn.jsdelivr.net" not in txt
    assert "unpkg.com" not in txt


def test_index_html_zero_fetch_and_safe_localstorage() -> None:
    txt = INDEX_HTML.read_text(encoding="utf-8")
    assert "fetch(" not in txt
    assert "XMLHttpRequest" not in txt
    assert "try { localStorage.setItem" in txt or "try {\n  const saved = localStorage" in txt


def test_index_html_has_rfc4180_parser_mulberry32_and_pagination() -> None:
    txt = INDEX_HTML.read_text(encoding="utf-8")
    assert "function parseCSV(" in txt
    assert "function mulberry32(" in txt
    assert "pageSize: 50" in txt
    assert "Trap #23" in txt or "[23," in txt
    assert 'v === "NA"' in txt
    assert '!/^\\d{1,19}$/.test(s)' in txt


def test_index_html_all_25_traps_embedded() -> None:
    txt = INDEX_HTML.read_text(encoding="utf-8")
    for n in range(1, 26):
        assert f"[{n}," in txt, f"Trap #{n} missing from index.html"
    assert "badSecId" in txt
