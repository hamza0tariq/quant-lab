"""F-10: single correct DSR (Bailey-Lopez de Prado) + Holm/BH."""
import os
import sys

import numpy as np
import pytest
import scipy.stats as stats

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.validation.dsr import (
    benjamini_hochberg_adjust,
    cross_trial_sharpe_variance,
    deflated_sharpe_ratio,
    expected_max_sharpe,
    holm_adjust,
    sharpe_moments,
)
from quant_core.validation.robustness_engine import RobustnessEngine


def reference_dsr(sr, k, var_sr, skew, kurt, t):
    """Independent recomputation of Bailey & Lopez de Prado (2014) DSR."""
    gamma = 0.5772156649015329
    if k == 1:
        sr0 = 0.0
    else:
        z_k = (1 - gamma) * stats.norm.ppf(1 - 1 / k) + gamma * stats.norm.ppf(1 - 1 / (k * np.e))
        sr0 = np.sqrt(var_sr) * z_k
    se = np.sqrt((1 - skew * sr + ((kurt - 1) / 4) * sr**2) / (t - 1))
    return float(stats.norm.cdf((sr - sr0) / se))


@pytest.mark.parametrize(
    "sr,k,var_sr,skew,kurt,t",
    [
        (0.5, 1, 0.04, 0.0, 3.0, 101),
        (0.3, 10, 0.02, -0.5, 4.0, 200),
        (0.8, 100, 0.05, 0.2, 3.5, 150),
        (0.15, 314, 0.01, -1.0, 6.0, 500),
        (1.2, 50, 0.09, 0.0, 3.0, 80),
    ],
)
def test_dsr_matches_reference(sr, k, var_sr, skew, kurt, t):
    got = deflated_sharpe_ratio(sr, k, var_sr, skew, kurt, t)
    exp = reference_dsr(sr, k, var_sr, skew, kurt, t)
    assert got == pytest.approx(exp, abs=1e-10)


def test_dsr_k1_reduces_to_psr():
    # K=1 -> SR0 = 0; SR=0.5, normal moments, T=101
    got = deflated_sharpe_ratio(0.5, 1, 0.04, 0.0, 3.0, 101)
    se = np.sqrt((1 + 0.5 * 0.25) / 100)
    assert got == pytest.approx(float(stats.norm.cdf(0.5 / se)), abs=1e-10)
    assert got > 0.9999


def test_dsr_decreases_with_k():
    vals = [deflated_sharpe_ratio(0.4, k, 0.03, 0.0, 3.0, 200) for k in (1, 10, 100, 1000)]
    assert vals == sorted(vals, reverse=True)


def test_expected_max_sharpe_uses_cross_trial_variance():
    # SR0 scales with sqrt(Var[SR across trials]), not winner return std.
    a = expected_max_sharpe(100, 0.01)
    b = expected_max_sharpe(100, 0.04)
    assert b == pytest.approx(2 * a, rel=1e-9)


def test_dsr_missing_inputs_raise():
    with pytest.raises(ValueError):
        deflated_sharpe_ratio(0.5, 10, None, 0.0, 3.0, 100)
    with pytest.raises(ValueError):
        deflated_sharpe_ratio(0.5, 10, 0.02, None, 3.0, 100)
    with pytest.raises(ValueError):
        RobustnessEngine.calculate_dsr(0.5, 10)  # no measured inputs -> UNKNOWN
    with pytest.raises(ValueError):
        cross_trial_sharpe_variance([0.3])  # <2 trials -> UNKNOWN


def test_sharpe_moments_measured():
    rng = np.random.default_rng(20261027)
    rets = rng.normal(0.1, 1.0, 500)
    m = sharpe_moments(rets)
    assert m["n_obs"] == 500
    assert m["sharpe_per_trade"] == pytest.approx(np.mean(rets) / np.std(rets, ddof=1), rel=1e-9)
    assert m["kurtosis"] == pytest.approx(float(stats.kurtosis(rets, fisher=False)), rel=1e-9)


def test_holm_known_values():
    assert holm_adjust([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm_adjust([0.5]) == [0.5]
    assert holm_adjust([]) == []


def test_bh_known_values():
    assert benjamini_hochberg_adjust([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.04, 0.04])
    assert benjamini_hochberg_adjust([]) == []
