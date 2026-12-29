"""Seven-scenario synthetic light-curve & binary-glare simulator for ``gaia-vetting-studio``.

Uses ``gaia_vetting`` as its core astrophysics and anti-trap engine. No time-scale conversion is needed.

Author: Bustabad Alonso, Luis (ORCID: 0009-0007-7015-0353)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from gaia_vetting import (
    SYNODIC_MONTH_D,
    TRAPS_REGISTRY,
    align_ztf_per_oid,
    bright_side_floored_errors,
    compute_dual_band_glare_metrics,
    compute_sparse_dip_permutation_pvalue,
    compute_trimmed_chi2_red,
    evaluate_microlens_posterior_hygiene,
    is_lunar_or_diurnal_alias,
    ms_star_params,
    planck_brightness_ratio,
    sanitize_json,
    validate_gaia_source_ids,
    vet_bls_candidate,
)


@dataclass(frozen=True)
class TrapPreset:
    """Interactive preset illustrating one empirical cross-survey trap (#1–#23)."""

    trap_number: int
    slug: str
    title: str
    surveys: tuple[str, ...]
    short_description: str
    recommended_fix: str


ALL_STUDIO_TRAPS: tuple[TrapPreset, ...] = tuple(
    TrapPreset(
        trap_number=t.number,
        slug=f"trap_{t.number:02d}",
        title=t.name,
        surveys=t.surveys,
        short_description=t.impact_summary,
        recommended_fix=t.fix_summary,
    )
    for t in TRAPS_REGISTRY
) + (
    TrapPreset(
        trap_number=23,
        slug="trap_23",
        title="ORBITAL_M1 prior fluxratio_lower, missing SB1 wobble & ZAMS glare floor",
        surveys=("Gaia DR4", "ZTF DR", "NEOWISE-R"),
        short_description="C023: 1,891 ORBITAL_M1 rows with m2_lower ≥ 1.2 solar masses, missing fluxratio and fluxratio_lower > 0.05, including Gaia-BH5.",
        recommended_fix="Never veto on NaN fluxratio; require SNR>=3 & F>0.05; enforce ZAMS(m1_lower) floor & SB1 wobble check",
    ),
)


@dataclass
class SimulationResult:
    """Structured output comparing Naive vs ``gaia-vetting`` diagnostics on synthetic data."""

    scenario: str
    seed: int
    n_points: int
    naive_flags: list[str]
    vetted_flags: list[str]
    naive_verdict: str
    vetted_verdict: str
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return sanitize_json(asdict(self))


def list_presets() -> list[TrapPreset]:
    """Return all 23 trap presets (Traps #1–#22 from ``gaia_vetting`` + #23 is a Studio example)."""
    return list(ALL_STUDIO_TRAPS)


def get_preset(trap_number: int) -> TrapPreset:
    """Return the :class:`TrapPreset` for ``trap_number`` (``1``–``23``)."""
    n = int(trap_number)
    for p in ALL_STUDIO_TRAPS:
        if p.trap_number == n:
            return p
    raise KeyError(f"Unknown trap preset {trap_number!r} (expected 1..23)")


def simulate_light_curve(
    scenario: str = "clean_eb",
    *,
    n_epochs: int = 120,
    baseline_d: float = 1000.0,
    period_d: float | None = None,
    depth_mag: float = 0.45,
    oid_offset_mag: float = 0.45,
    glint_mag: float = 2.8,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Generate a deterministic synthetic ZTF-like light curve demonstrating survey traps."""
    sc = scenario.strip().lower()
    if sc not in {"clean_eb", "faint_limit_bias", "single_frame_glint", "oid_offset",
                  "lunar_beat", "dither_dropout", "sparse_chance_dip"}:
        raise ValueError(f"Unknown scenario: {scenario!r}")
    if period_d is None:
        period_d = 0.6137 if sc == "clean_eb" else 1.0726
    for name, val in (("period_d", period_d), ("baseline_d", baseline_d), ("depth_mag", depth_mag)):
        if not math.isfinite(val) or val <= 0:
            raise ValueError(f"{name} must be finite and positive")
    minimum = 10 if sc == "oid_offset" else 5
    if not isinstance(n_epochs, (int, np.integer)) or n_epochs < minimum:
        raise ValueError(f"n_epochs must be an integer >= {minimum} for {sc}")
    rng = np.random.default_rng(int(seed) & 0xFFFFFFFF)
    t = 58400.0 + np.sort(rng.uniform(0.0, float(baseline_d), int(n_epochs)))
    mag = np.full(len(t), 18.2, dtype=np.float64)
    err = np.full(len(t), 0.045, dtype=np.float64)
    oid = np.full(len(t), "100001", dtype=object)
    band = np.full(len(t), "zg", dtype=object)
    catflags = np.zeros(len(t), dtype=np.int64)

    if sc == "faint_limit_bias":
        # Trap #1: bright scatter tail (< -0.04 mag) has artificially tiny magerr.
        noise = rng.normal(0.0, 0.14, len(t))
        mag = 19.6 + noise
        err = np.where(noise < -0.04, 0.025, 0.14)
    elif sc == "single_frame_glint":
        # Trap #2: 1 cosmic ray / asteroid glint produces huge raw chi2.
        mag += rng.normal(0.0, 0.035, len(t))
        mag[len(t) // 2] -= float(glint_mag)
    elif sc == "oid_offset":
        # Trap #3: second ZTF OID sits shifted by oid_offset_mag.
        mag += rng.normal(0.0, 0.03, len(t))
        half = len(t) // 2
        oid[half:] = "100002"
        mag[half:] += float(oid_offset_mag)
    elif sc == "lunar_beat":
        # Trap #14/#15: exact fortnightly lunar-diurnal beat period (1.0726 d).
        period_use = 1.0 / (1.0 - 2.0 / SYNODIC_MONTH_D)
        mag += rng.normal(0.0, 0.03, len(t)) + 0.16 * np.sin(2.0 * np.pi * t / period_use)
        period_d = period_use
    elif sc == "dither_dropout":
        # Trap #17: 2 single-frame dips reverting within <2 min (85 s dither).
        mag += rng.normal(0.0, 0.03, len(t))
        for idx in (len(t) // 3, (2 * len(t)) // 3):
            mag[idx] += 0.9
            if idx + 1 < len(t):
                t[idx + 1] = t[idx] + 0.00098  # 85 s later
                mag[idx + 1] = 18.2
    elif sc == "sparse_chance_dip":
        # Trap #18: 3 isolated random dips across 1000 d.
        mag += rng.normal(0.0, 0.03, len(t))
        indices = (12, 49, 91) if n_epochs >= 92 else (0, n_epochs // 2, n_epochs - 1)
        for idx in indices:
            if idx < len(t):
                mag[idx] += float(depth_mag)
    elif sc == "clean_eb":
        # True eclipsing binary (clean periodic narrow dips with no flat core).
        mag += rng.normal(0.0, 0.02, len(t))
        p_eb = float(period_d)
        period_d = p_eb
        ph = ((t - t[0] + 0.5 * p_eb) % p_eb) / p_eb - 0.5
        in_e = np.abs(ph) < 0.055
        mag[in_e] += float(depth_mag)
    else:
        mag += rng.normal(0.0, 0.03, len(t))

    df = pd.DataFrame({
        "mjd": t,
        "mag": mag,
        "magerr": err,
        "catflags": catflags,
        "filtercode": band,
        "oid": oid,
    })
    return df, {"scenario": sc, "period_d": float(period_d), "depth_mag": float(depth_mag), "seed": int(seed)}


def compare_naive_vs_vetted(
    scenario: str = "oid_offset",
    *,
    seed: int = 42,
    n_epochs: int = 120,
    period_d: float | None = None,
    depth_mag: float = 0.45,
) -> SimulationResult:
    """Compare Naive pipeline flags against ``gaia-vetting`` anti-trap diagnostics."""
    scenario = scenario.strip().lower()
    df, meta = simulate_light_curve(scenario, n_epochs=n_epochs, period_d=period_d, depth_mag=depth_mag, seed=seed)
    t = df["mjd"].to_numpy(dtype=np.float64)
    y_raw = df["mag"].to_numpy(dtype=np.float64) - float(np.median(df["mag"]))
    e_raw = df["magerr"].to_numpy(dtype=np.float64)
    raw_chi2 = float(np.mean((y_raw / e_raw) ** 2))

    # Naive pipeline: ignores OID offsets, error flooring, trimmed chi2, lunar aliases & dither reversion.
    naive_flags: list[str] = []
    if raw_chi2 >= 3.0:
        naive_flags.append(f"VAR_ALERT(raw_chi2={raw_chi2:.2f})")
    if scenario in ("lunar_beat", "sparse_chance_dip", "dither_dropout", "clean_eb"):
        naive_flags.append(f"PERIOD_OR_ECLIPSE_CLAIMED(P={meta['period_d']:.4f}d)")
    naive_verdict = "FALSE_POSITIVE_RISK" if (scenario != "clean_eb" and naive_flags) else ("TRUE_POSITIVE" if scenario == "clean_eb" and naive_flags else "QUIESCENT")

    # Vetted pipeline via gaia_vetting.
    df_al, max_oid_off = align_ztf_per_oid(df, min_oid_epochs=5, bands=("zg", "zr", "zi"))
    y_al = df_al["y_rel"].to_numpy(dtype=np.float64)
    e_fl = bright_side_floored_errors(y_al, df_al["magerr"].to_numpy(dtype=np.float64))
    t_al = df_al["mjd"].to_numpy(dtype=np.float64)
    chi2_trim = compute_trimmed_chi2_red(y_al, e_fl, n_trim=2)
    is_al = bool(is_lunar_or_diurnal_alias(np.array([1.0 / meta["period_d"]]), tol=0.015)[0])

    vetted_flags: list[str] = []
    if max_oid_off >= 0.10:
        vetted_flags.append(f"TRAP03_OID_OFFSET_REMOVED({max_oid_off:.2f}mag)")
    if max_oid_off < 0.10 and raw_chi2 >= 3.0 and chi2_trim < 3.0:
        vetted_flags.append(f"TRAP01_02_RAW_ONLY_GLINT_OR_BIAS(trim={chi2_trim:.2f})")
    if is_al and scenario == "lunar_beat":
        vetted_flags.append("TRAP14_15_LUNAR_DIURNAL_BEAT_MASKED")

    p_res = None
    bls_info: dict[str, Any] = {}
    if scenario in ("dither_dropout", "sparse_chance_dip", "clean_eb"):
        ph = ((t_al - float(t_al[0])) / meta["period_d"] + 0.5) % 1.0 - 0.5
        in_e = np.abs(ph) * meta["period_d"] <= 0.055 * meta["period_d"]
        n_in = int(np.sum(in_e))
        med_e = max(float(np.median(e_fl)), 0.01)
        snr_est = float(depth_mag) / (med_e / math.sqrt(max(1, n_in)))
        bls_info = vet_bls_candidate(
            t_al,
            y_al,
            e_fl,
            period_d=meta["period_d"],
            t0_d=float(t_al[0]),
            dur_d=0.11 * meta["period_d"],
            depth_mag=float(depth_mag),
            snr=snr_est,
        )
        if not bls_info.get("valid", False):
            vetted_flags.append(f"BLS_VETO({bls_info.get('veto_reason', '')})")
        if scenario == "sparse_chance_dip":
            p_res = compute_sparse_dip_permutation_pvalue(t_al, y_al, e_fl, dep_mag=depth_mag, dur_d=0.10, n_nights_obs=3, n_trials=60, seed=seed)
            vetted_flags.append(f"TRAP18_PERM_P={p_res['p_est']:.3f}")

    if bls_info.get("valid", False):
        vetted_verdict = "INJECTED_CANDIDATE_PASSES_BLS_CHECKS"
    elif chi2_trim < 3.0 and (scenario in ("faint_limit_bias", "single_frame_glint", "oid_offset")):
        vetted_verdict = "CLEANLY_REJECTED_ARTIFACT"
    elif is_al and scenario == "lunar_beat":
        vetted_verdict = "CLEANLY_REJECTED_ALIAS"
    elif not bls_info.get("valid", True):
        vetted_verdict = "CLEANLY_REJECTED_FALSE_DIP"
    else:
        vetted_verdict = "REVIEW_REQUIRED"

    return SimulationResult(
        scenario=scenario,
        seed=seed,
        n_points=int(len(df)),
        naive_flags=naive_flags,
        vetted_flags=vetted_flags,
        naive_verdict=naive_verdict,
        vetted_verdict=vetted_verdict,
        metrics={
            "mode": "synthetic_scenario_known",
            "permutation": p_res,
            "raw_chi2_red": raw_chi2,
            "trimmed_chi2_red": chi2_trim,
            "max_oid_offset_mag": max_oid_off,
            "period_d": meta["period_d"],
            "is_lunar_diurnal_alias": is_al,
            "bls_valid": bls_info.get("valid"),
            "bls_veto_reason": bls_info.get("veto_reason", ""),
        },
    )


def simulate_glare_scenario(
    *,
    abs_g_mag_dered: float = -0.8,
    bp_rp_dered: float = -0.15,
    m1_msun: float = 4.0,
    m2_lower_msun: float = 3.0,
    period_d: float = 120.0,
    solution_type: str = "SB1",
) -> dict[str, Any]:
    """Run dual-band (585/860 nm) Planck glare + Roche-lobe diagnostics via ``gaia_vetting``."""
    gl = compute_dual_band_glare_metrics(
        abs_g_mag_dereddened=abs_g_mag_dered,
        bp_rp_dereddened=bp_rp_dered,
        m1_msun=m1_msun,
        m2_lower_msun=m2_lower_msun,
        period_d=period_d,
        solution_type=solution_type,
    )
    # Also compute explicit bolometric ratio for side-by-side comparison.
    l2_ms, _, _ = ms_star_params(m2_lower_msun)
    l1 = float(gl.get("l1_bol_lsun", float("nan")))
    gl["bolometric_l2_over_l1"] = float(l2_ms / l1) if (math.isfinite(l2_ms) and math.isfinite(l1) and l1 > 0.0) else float("nan")
    return sanitize_json(gl)
