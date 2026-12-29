"""Regressions for the optional Studio review build."""
from unittest.mock import patch

import pytest

from gaia_vetting_studio import cli, simulator as sim


@pytest.mark.parametrize("browser_ok", [True, False])
def test_browser_status(browser_ok):
    assert cli.INDEX_HTML.is_file()
    with patch.object(cli.webbrowser, "open", return_value=browser_ok) as launch:
        assert cli.main(["open"]) == int(not browser_ok)
        launch.assert_called_once_with(cli.INDEX_HTML.as_uri())


def test_no_document(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "INDEX_HTML", tmp_path / "absent.html")
    with patch.object(cli.webbrowser, "open") as launch:
        assert cli.main(["open"]) == 1
        launch.assert_not_called()


@pytest.mark.parametrize("options", [dict(scenario="typo"), dict(period_d=0),
                                     dict(n_epochs=4), dict(period_d=float("nan"))])
def test_bad_input(options):
    with pytest.raises(ValueError):
        sim.compare_naive_vs_vetted(**options)


def test_period_and_normalization():
    assert sim.simulate_light_curve("clean_eb", period_d=1.0726)[1]["period_d"] == 1.0726
    assert sim.compare_naive_vs_vetted(" CLEAN_EB ") == sim.compare_naive_vs_vetted("clean_eb")


def test_same_injected_candidate():
    data = sim.simulate_light_curve("clean_eb", seed=42)
    with patch.object(sim, "simulate_light_curve", return_value=data):
        cases = [sim.compare_naive_vs_vetted(k) for k in ("clean_eb", "dither_dropout", "sparse_chance_dip")]
    assert all(c.metrics["bls_valid"] for c in cases)
    assert len({c.vetted_verdict for c in cases}) == 1
    assert cases[-1].metrics["permutation"]["n_trials"] == 60


@pytest.mark.parametrize(
    ("delay_s", "expect_valid"),
    [(85.0, False), (240.0, False), (245.0, True), (600.0, True)],
)
def test_trap17_cadence_isolation(delay_s: float, expect_valid: bool) -> None:
    import numpy as np
    from gaia_vetting import vet_bls_candidate

    p_d = 10.0
    dur_d = 0.08
    # 30 flat out-of-transit nights + 3 in-transit dip nights with 2 return points offset by delay_s.
    t_out = np.array([58500.0 + 3.0 + i * 10.0 for i in range(30)], dtype=np.float64)
    y_out = np.zeros_like(t_out)
    t_dip = np.array([58500.0, 58510.0, 58520.0], dtype=np.float64)
    dt_d = delay_s / 86400.0
    t_ret = np.array([58500.0 + dt_d, 58510.0 + dt_d], dtype=np.float64)
    t_all = np.concatenate([t_out, t_dip, t_ret])
    y_all = np.concatenate([y_out, np.full(3, 0.45), np.zeros(2)])
    e_all = np.full_like(t_all, 0.02)
    res = vet_bls_candidate(
        t_all, y_all, e_all,
        period_d=p_d, t0_d=58500.0, dur_d=dur_d, depth_mag=0.45, snr=15.0,
    )
    if expect_valid:
        assert res["veto_reason"] != "TRAP17_85S_DITHER_DROPOUT"
    else:
        assert bool(res["valid"]) is False
        assert res["veto_reason"] == "TRAP17_85S_DITHER_DROPOUT"
