"""Tests for the ANSYS verification helpers (``pyvisco.verify``)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.figure import Figure

from pyvisco import load, master, prony, verify

# ---------------------------------------------------------------------------
# load_prony_ANSYS
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("filename", "expected_nterms"),
    [("E1_WLF.USER_MPL", 30), ("E1_Poly.USER_MPL", 30)],
)
def test_load_prony_ANSYS_parses_attached_cards(tests_data_dir, filename, expected_nterms):
    """Both attached ANSYS .MPL cards must parse into the documented schema."""
    df = verify.load_prony_ANSYS(str(tests_data_dir / filename))
    assert list(df.columns) == ["tau_i", "alpha_i"]
    assert len(df) == expected_nterms
    assert df.index[0] == 1  # 1-indexed
    assert (df["tau_i"] > 0).all()
    assert (df["alpha_i"] > 0).all()
    # Header row in the attached cards:
    #   TBDATA,1,4.117658e-02,1.000000e-10,1.553623e-02
    # -> alpha_1 = 4.117658e-02, tau_1 = 1e-10
    assert df["alpha_i"].iloc[0] == pytest.approx(4.117658e-02)
    assert df["tau_i"].iloc[0] == pytest.approx(1.000000e-10)


def test_load_prony_ANSYS_bundled_verification_files():
    """The verification/ subdirectory ships .MPL files; ensure they still parse."""
    root = Path(__file__).resolve().parent.parent / "verification"
    for sub in ("freq_master", "freq_raw", "time_master"):
        df = verify.load_prony_ANSYS(str(root / sub / "prony_terms.MPL"))
        assert (df["tau_i"] > 0).all()
        assert (df["alpha_i"] > 0).all()
        assert df["alpha_i"].sum() <= 1.0 + 1e-9


def test_load_prony_ANSYS_raises_on_nterms_mismatch(tmp_path):
    """If TBDATA payload contains fewer pairs than declared, raise ValueError."""
    path = tmp_path / "bad_nterms.MPL"
    path.write_text(
        "TB,PRONY,_MAT,1,4,SHEAR\n"
        "TBDATA,1,0.1,1.0,0.2\n"  # 1 pair only (alpha, tau, alpha)
        "TBDATA,4,2.0\n"  # tau for second pair
    )
    with pytest.raises(ValueError, match="declared 4 Prony pairs"):
        verify.load_prony_ANSYS(str(path))


def test_load_prony_ANSYS_raises_on_alpha_tau_mismatch(tmp_path):
    """If parsing produces unequal alpha_i / tau_i counts, raise ValueError."""
    path = tmp_path / "bad_pairs.MPL"
    # 3-value payload yields 2 alpha but only 1 tau -> mismatch.
    path.write_text("TB,PRONY,_MAT,1,2,SHEAR\nTBDATA,1,0.1,1.0,0.2\n")
    with pytest.raises(ValueError, match="alpha_i values but"):
        verify.load_prony_ANSYS(str(path))


# ---------------------------------------------------------------------------
# prep_prony_ANSYS  (uses the ``master_with_prony`` fixture from conftest.py;
# only the frequency-domain instance is needed here -- the ANSYS schema is
# domain-agnostic.)
# ---------------------------------------------------------------------------


@pytest.fixture
def freq_prony_fit(freq_master):
    df_master, units = freq_master
    df_dis = prony.discretize(df_master, window="round")
    prony_fit, df_gmaxw = prony.fit(df_dis)
    return df_master, units, prony_fit, df_gmaxw


def test_prep_prony_ANSYS_defaults_to_python_E0(freq_prony_fit, tests_data_dir):
    _df_master, _units, prony_fit, _df_gmaxw = freq_prony_fit
    df_ansys = verify.load_prony_ANSYS(str(tests_data_dir / "E1_WLF.USER_MPL"))

    prony_ansys = verify.prep_prony_ANSYS(df_ansys, prony_fit)

    assert prony_ansys["E_0"] == prony_fit["E_0"]
    assert prony_ansys["f_min"] == prony_fit["f_min"]
    assert prony_ansys["f_max"] == prony_fit["f_max"]
    assert prony_ansys["modul"] == prony_fit["modul"]
    assert prony_ansys["label"] == "ANSYS"
    assert prony_ansys["df_terms"] is df_ansys


def test_prep_prony_ANSYS_respects_explicit_E0(freq_prony_fit, tests_data_dir):
    _df_master, _units, prony_fit, _df_gmaxw = freq_prony_fit
    df_ansys = verify.load_prony_ANSYS(str(tests_data_dir / "E1_WLF.USER_MPL"))

    override = 9.1158e9  # the EX from the attached card
    prony_ansys = verify.prep_prony_ANSYS(df_ansys, prony_fit, E_0=override)

    assert prony_ansys["E_0"] == override
    # f_min / f_max still come from the Python fit
    assert prony_ansys["f_min"] == prony_fit["f_min"]
    assert prony_ansys["f_max"] == prony_fit["f_max"]


# ---------------------------------------------------------------------------
# plot_fit_ANSYS (smoke test for both domains via ``master_with_prony``)
# ---------------------------------------------------------------------------


def test_plot_fit_ANSYS(master_with_prony, tests_data_dir):
    df_master, units, prony_fit, df_gmaxw = master_with_prony
    df_ansys = verify.load_prony_ANSYS(str(tests_data_dir / "E1_WLF.USER_MPL"))
    prony_ansys = verify.prep_prony_ANSYS(df_ansys, prony_fit)
    # calc_GMaxw needs ``decades`` separately (matches usage in the
    # verification notebooks: ``calc_GMaxw(**prony_ANSYS, decades=nprony)``).
    df_gmaxw_ansys = prony.calc_GMaxw(**prony_ansys, decades=prony_fit["decades"])
    df_gmaxw_ansys.domain = df_master.domain

    fig = verify.plot_fit_ANSYS(df_master, df_gmaxw, df_gmaxw_ansys, units)
    assert isinstance(fig, Figure)
    plt.close(fig)


# ---------------------------------------------------------------------------
# check_fit_ANSYS  (reproduces the bundled verification notebooks)
# ---------------------------------------------------------------------------

VERIFICATION_DIR = Path(__file__).resolve().parent.parent / "verification"


def _verification_case(case):
    """Run the Python fit for a bundled verification case.

    Mirrors the steps in ``verification/verify_<case>.ipynb`` and returns
    ``(df_master, prony_python, prony_ansys)``.
    """
    root = VERIFICATION_DIR / case
    E_0 = None
    if case == "freq_master":
        data = load.file(str(root / "freq_user_master.csv"))
        df_master, _ = load.user_master(data, "freq", -5, "E")
        df_master = master.smooth(df_master, 5)
    elif case == "freq_raw":
        df_raw, _, _ = load.Eplexor_raw(load.file(str(root / "freq_Eplexor_raw.xls")), "E")
        df_aT = load.user_shift(load.file(str(root / "freq_Eplexor_raw__shift_factors.csv")))
        df_master = master.get_curve(df_raw, df_aT, -5)
        df_master = master.smooth(df_master, 5)
    else:
        data = load.file(str(root / "time_user_master.csv"))
        df_master, _ = load.user_master(data, "time", -5, "E")
        df_master = master.smooth(df_master, 1)
        E_0 = 1739.03
    df_dis = prony.discretize(df_master)
    if df_master.domain == "freq":
        prony_py, _ = prony.fit(df_dis)
    else:
        prony_py, _ = prony.fit(df_dis, df_master)
    df_ansys = verify.load_prony_ANSYS(str(root / "prony_terms.MPL"))
    prony_ansys = verify.prep_prony_ANSYS(df_ansys, prony_py, E_0=E_0)
    return df_master, prony_py, prony_ansys


@pytest.mark.parametrize("case", ["freq_master", "freq_raw", "time_master"])
def test_check_fit_ANSYS_verification_cases(case):
    """The Python fit must agree with the bundled ANSYS APDL reference fits."""
    df_master, prony_py, prony_ansys = _verification_case(case)
    df_cmp = verify.check_fit_ANSYS(df_master, prony_py, prony_ansys)
    expected = {"E_stor", "E_loss"} if df_master.domain == "freq" else {"E_relax"}
    assert set(df_cmp.index) == expected


def test_compare_fit_ANSYS_identical_series_is_zero():
    df_master, prony_py, _ = _verification_case("freq_master")
    df_cmp = verify.compare_fit_ANSYS(df_master, prony_py, prony_py)
    assert (df_cmp.drop(columns="rel_median_master") == 0).all().all()


@pytest.mark.parametrize("case", ["freq_master", "time_master"])
def test_check_fit_ANSYS_detects_divergence(case):
    """A 20 % offset of the Python modulus must fail the check."""
    df_master, prony_py, prony_ansys = _verification_case(case)
    prony_bad = {**prony_py, "E_0": 1.2 * prony_py["E_0"]}
    with pytest.raises(AssertionError, match="exceeds rtol"):
        verify.check_fit_ANSYS(df_master, prony_bad, prony_ansys)


@pytest.mark.parametrize("case", ["freq_master", "freq_raw"])
def test_check_fit_ANSYS_detects_scale_error_shared_with_reference(case):
    """A wrong E_0 must fail even when the ANSYS reference inherits it.

    The ANSYS cards store only normalized Prony terms, so in the frequency
    cases the reference is scaled with the Python fit's E_0. A regression in
    E_0 therefore moves both curves together and only the comparison with the
    measured master curve can detect it.
    """
    df_master, prony_py, _ = _verification_case(case)
    prony_bad = {**prony_py, "E_0": 1.2 * prony_py["E_0"]}
    df_ansys = verify.load_prony_ANSYS(str(VERIFICATION_DIR / case / "prony_terms.MPL"))
    prony_ansys = verify.prep_prony_ANSYS(df_ansys, prony_bad)
    with pytest.raises(AssertionError, match="deviation from master curve"):
        verify.check_fit_ANSYS(df_master, prony_bad, prony_ansys)


@pytest.mark.parametrize("bad_E_0", [np.nan, np.inf])
def test_check_fit_ANSYS_rejects_non_finite_fit(bad_E_0):
    df_master, prony_py, prony_ansys = _verification_case("freq_master")
    prony_bad = {**prony_py, "E_0": bad_E_0}
    with pytest.raises(AssertionError, match="Non-finite"):
        verify.check_fit_ANSYS(df_master, prony_bad, prony_ansys)
