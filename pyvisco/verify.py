"""
Collection of function to compare and verify the Python implementation
within this module with the curve fitting routine of Ansys APDL 2021 R1.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import prony as _prony


def load_prony_ANSYS(filepath):
    """
    Load Prony series parameters from ANSYS material card file.

    Parameters
    ----------
    filepath : str
        Location and file name of ANSYS material card file (.MPL)

    Returns
    -------
    df_prony : pandas.DataFrame
        Contains the Prony series parameter.
    """
    alpha_i = []
    tau_i = []
    mod = True
    nterms = None
    in_prony = False
    with open(filepath) as f:
        for line in f:
            lsplit = line.rstrip("\n").split(",")
            if lsplit[0] == "TB":
                # APDL: TB,PRONY,matid,ntemp,nterms,...
                # Only the PRONY block's TBDATA records describe (alpha_i, tau_i);
                # subsequent TB,SHIFT / TB,... blocks must be skipped because
                # their TBDATA payloads contain coefficients with completely
                # different shapes (and possibly non-numeric tokens like
                # ``273-5``).
                tb_type = lsplit[1].strip().upper() if len(lsplit) > 1 else ""
                if tb_type.startswith("PRON"):
                    in_prony = True
                    try:
                        nterms = int(lsplit[4])
                    except (IndexError, ValueError):
                        nterms = None
                else:
                    in_prony = False
            if lsplit[0] == "TBDATA" and in_prony:
                if len(lsplit) == 5:
                    if mod:
                        alpha_i.append(lsplit[2])
                        mod = False
                    else:
                        tau_i.append(lsplit[2])
                        mod = True
                    if mod:
                        alpha_i.append(lsplit[3])
                        mod = False
                    else:
                        tau_i.append(lsplit[3])
                        mod = True
                    if mod:
                        alpha_i.append(lsplit[4])
                        mod = False
                    else:
                        tau_i.append(lsplit[4])
                        mod = True
                if len(lsplit) == 4:
                    if mod:
                        alpha_i.append(lsplit[2])
                        mod = False
                    else:
                        tau_i.append(lsplit[2])
                        mod = True
                    if mod:
                        alpha_i.append(lsplit[3])
                        mod = False
                    else:
                        tau_i.append(lsplit[3])
                        mod = True
                if len(lsplit) == 3:
                    if mod:
                        alpha_i.append(lsplit[2])
                        mod = False
                    else:
                        tau_i.append(lsplit[2])
                        mod = True
    # f.close()
    alpha_i = np.array(alpha_i, dtype=float)
    tau_i = np.array(tau_i, dtype=float)
    if alpha_i.size != tau_i.size:
        raise ValueError(
            f"Malformed ANSYS .MPL file '{filepath}': parsed "
            f"{alpha_i.size} alpha_i values but {tau_i.size} tau_i values."
        )
    if nterms is not None and alpha_i.size != nterms:
        raise ValueError(
            f"Malformed ANSYS .MPL file '{filepath}': TB record declared "
            f"{nterms} Prony pairs but parsed {alpha_i.size}."
        )
    df_prony = pd.DataFrame([tau_i, alpha_i]).T
    df_prony.columns = ["tau_i", "alpha_i"]
    df_prony.index += 1
    return df_prony


def prep_prony_ANSYS(df_prony, prony, E_0=None):
    """
    Prepare ANSYS Prony series parameters for further processing.

    The ANSYS curve fitting routine for viscoelastic materials only stores
    the Prony series parameters (``tau_i``, ``alpha_i``) in the material card file.
    To calculate the master curve from the Prony series parameters the
    instantenous modulus and frequency range are required and added to the
    dataframe of the ANSYS Prony series parameters.

    Parameters
    ----------
    df_prony : pandas.DataFrame
        Contains the ANSYS Prony series parameter.
    prony : dict
        Contains the Python Prony series parameter
    E_0 : float, default = None
        Instantaneous storage modulus; for either tensile (E_0) or shear (G_0)
        loading. If E_0 is not provided the instantaneous storage modulus
        identified during the Python curve fitting process will be used to
        create the master curve with the ANSYS Prony series parameters.

    Returns
    -------
    prony_ANSYS : dict
        Contains the ANSYS Prony series parameter in the same format as the
        Python implementation provides (see ``prony`` Parameter above).
    """
    m = prony["modul"]
    if E_0 is None:
        E_0 = prony["E_0"]  # use same estimate as Python curve fitting
    f_min = prony["f_min"]  # use same frequency range as Python curve fitting
    f_max = prony["f_max"]
    prony_ANSYS = {
        "E_0": E_0,
        "df_terms": df_prony,
        "f_min": f_min,
        "f_max": f_max,
        "label": "ANSYS",
        "modul": m,
    }
    return prony_ANSYS


def _eval_prony(prony_series, df_master):
    """Evaluate a Prony series at the abscissa points of the master curve."""
    modul = prony_series["modul"]
    E_0 = prony_series["E_0"]
    alpha_i = prony_series["df_terms"]["alpha_i"].values
    tau_i = prony_series["df_terms"]["tau_i"].values
    if df_master.domain == "freq":
        omega = 2 * np.pi * df_master["f"].values
        stor_loss = E_0 * _prony.E_freq_norm(omega, alpha_i, tau_i)
        n = omega.size
        return {f"{modul}_stor": stor_loss[:n], f"{modul}_loss": stor_loss[n:]}
    t = df_master["t"].values
    return {f"{modul}_relax": E_0 * _prony.E_relax_norm(t, alpha_i, tau_i)}


def compare_fit_ANSYS(df_master, prony, prony_ANSYS, quantile=0.95):
    """
    Quantify the agreement between the Python and ANSYS Prony series fits.

    Both Prony series are evaluated at the frequencies (or times) of the
    master curve and compared point by point, using the ANSYS fit as the
    reference. The Python fit is additionally compared with the measured
    master curve, which anchors the modulus scale independently of the
    instantaneous modulus used to construct the ANSYS reference.

    Parameters
    ----------
    df_master : pandas.DataFrame
        Contains the master curve data.
    prony : dict
        Contains the Python Prony series parameters.
    prony_ANSYS : dict
        Contains the ANSYS Prony series parameters, as returned by
        `prep_prony_ANSYS`.
    quantile : float, default = 0.95
        Quantile of the relative deviation reported in column ``rel_q``.

    Returns
    -------
    df_cmp : pandas.DataFrame
        One row per compared quantity (e.g. ``E_stor``, ``E_loss`` or
        ``E_relax``) with the median (``rel_median``), ``quantile``
        (``rel_q``), and maximum (``rel_max``) relative deviation from the
        ANSYS fit, the root-mean-square deviation from the ANSYS fit in
        decades (``rms_log10``), and the median relative deviation of the
        Python fit from the master curve data (``rel_median_master``).
    """
    y_py = _eval_prony(prony, df_master)
    y_ansys = _eval_prony(prony_ANSYS, df_master)
    rows = {}
    for key, ref in y_ansys.items():
        rel = np.abs(y_py[key] - ref) / np.abs(ref)
        meas = df_master[key].values
        rows[key] = {
            "rel_median": np.median(rel),
            "rel_q": np.quantile(rel, quantile),
            "rel_max": rel.max(),
            "rms_log10": np.sqrt(np.mean(np.log10(y_py[key] / ref) ** 2)),
            "rel_median_master": np.median(np.abs(y_py[key] - meas) / np.abs(meas)),
        }
    return pd.DataFrame.from_dict(rows, orient="index")


def check_fit_ANSYS(
    df_master,
    prony,
    prony_ANSYS,
    rtol=0.05,
    quantile=0.95,
    max_rms_log10=0.2,
    rtol_master=0.05,
):
    """
    Assert that the Python Prony series fit agrees with the ANSYS fit.

    Four criteria are checked (see `compare_fit_ANSYS`):

    1. All comparison metrics are finite (a ``NaN`` or infinite fit fails).
    2. The storage modulus (frequency domain) or relaxation modulus (time
       domain) deviates from the ANSYS fit by at most ``rtol`` at the
       ``quantile`` fraction of the master curve points. These are the
       quantities that define the material response in FEA.
    3. The root-mean-square deviation in decades (``rms_log10``) of every
       compared quantity, including the loss modulus, is at most
       ``max_rms_log10``.
    4. The median relative deviation of the Python storage or relaxation
       modulus from the measured master curve is at most ``rtol_master``.
       The ANSYS material card only stores normalized Prony terms, so the
       ANSYS reference is scaled with an instantaneous modulus that may come
       from the Python fit itself; this criterion detects errors in the
       modulus scale that criteria 2 and 3 cannot.

    A quantile rather than the maximum is used for criterion 2 because both
    fits are only loosely constrained at the outermost points of the fit
    window, where individual points can deviate substantially.

    Parameters
    ----------
    df_master : pandas.DataFrame
        Contains the master curve data.
    prony : dict
        Contains the Python Prony series parameters.
    prony_ANSYS : dict
        Contains the ANSYS Prony series parameters.
    rtol : float, default = 0.05
        Tolerated relative deviation of the storage or relaxation modulus
        from the ANSYS fit.
    quantile : float, default = 0.95
        Fraction of master curve points that must satisfy ``rtol``.
    max_rms_log10 : float, default = 0.2
        Tolerated root-mean-square deviation in decades for every quantity.
    rtol_master : float, default = 0.05
        Tolerated median relative deviation of the storage or relaxation
        modulus from the master curve data.

    Returns
    -------
    df_cmp : pandas.DataFrame
        Comparison metrics, see `compare_fit_ANSYS`.

    Raises
    ------
    AssertionError
        If any criterion is violated.
    """
    df_cmp = compare_fit_ANSYS(df_master, prony, prony_ANSYS, quantile)
    modul = df_master.modul
    primary = f"{modul}_stor" if df_master.domain == "freq" else f"{modul}_relax"

    nonfinite = [
        f"{key}: {col}={val}"
        for key, row in df_cmp.iterrows()
        for col, val in row.items()
        if not np.isfinite(val)
    ]
    if nonfinite:
        raise AssertionError(
            "Non-finite comparison metrics (invalid Prony series fit):\n  " + "\n  ".join(nonfinite)
        )

    failures = []
    if df_cmp.at[primary, "rel_q"] > rtol:
        failures.append(
            f"{primary}: {quantile:.0%} quantile of relative deviation "
            f"{df_cmp.at[primary, 'rel_q']:.2%} exceeds rtol={rtol:.2%}"
        )
    for key, val in df_cmp["rms_log10"].items():
        if val > max_rms_log10:
            failures.append(
                f"{key}: RMS log10 deviation {val:.3f} exceeds {max_rms_log10:.3f} decades"
            )
    if df_cmp.at[primary, "rel_median_master"] > rtol_master:
        failures.append(
            f"{primary}: median relative deviation from master curve "
            f"{df_cmp.at[primary, 'rel_median_master']:.2%} exceeds "
            f"rtol_master={rtol_master:.2%}"
        )
    if failures:
        raise AssertionError(
            "Python and ANSYS Prony series fits disagree:\n  " + "\n  ".join(failures)
        )
    return df_cmp


def plot_fit_ANSYS(df_master, df_GMaxw, df_GMaxw_ANSYS, units):
    """
    Plot master curve, Prony series fit of Python implementation, and Prony
    series fit of ANSYS curve fitting routine.

    Parameters
    ----------
    df_master : pandas.DataFrame
        Contains the master curve data.
    df_GMaxw : pandas.DataFrame
        Contains the calculated Generalized Maxwell model data for the Prony
        series obtained with the **Python** implementation.
    df_GMaxw_ANSYS : pandas.DataFrame
        Contains the calculated Generalized Maxwell model data for the Prony
        series obtained with the **ANSYS** implementation.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    Returns
    -------
    fig : matplotlib.pyplot.figure
        Plot of master curve and Prony fits.
    """
    modul = df_master.modul
    stor = f"{modul}_stor"
    loss = f"{modul}_loss"
    relax = f"{modul}_relax"

    if df_master.domain == "freq":
        fig, ax1 = plt.subplots()
        df_master.plot(
            x="f",
            y=[stor, loss],
            ax=ax1,
            logx=True,
            color=["C0", "C1"],
            ls="",
            marker="o",
            markersize=3,
            alpha=0.5,
            label=[f"{modul}'(Master curve)", f"{modul}''(Master curve)"],
        )
        df_GMaxw.plot(
            x="f",
            y=[stor, loss],
            ax=ax1,
            logx=True,
            color=["C0", "C1"],
            ls="-",
            lw=2,
            label=[f"{modul}'(Python)", f"{modul}''(Python)"],
        )
        df_GMaxw_ANSYS.plot(
            x="f",
            y=[stor, loss],
            ax=ax1,
            logx=True,
            color=["C2", "C3"],
            ls="-",
            lw=2,
            label=[f"{modul}'(ANSYS)", f"{modul}''(ANSYS)"],
        )
        ax1.set_xlabel("Frequency ({})".format(units["f"]))
        ax1.set_ylabel(f"Storage and loss modulus ({units[stor]})")
        ax1.legend()
        fig.show()
        return fig
    elif df_master.domain == "time":
        fig, ax1 = plt.subplots()
        df_master.plot(
            x="t",
            y=[relax],
            label=["Master curve"],
            ax=ax1,
            logx=True,
            color=["C0"],
            alpha=0.5,
            ls="",
            marker="o",
            markersize=3,
        )
        df_GMaxw.plot(
            x="t",
            y=[relax],
            label=["Prony fit (Python)"],
            ax=ax1,
            logx=True,
            ls="-",
            lw=2,
            color=["C0"],
        )
        df_GMaxw_ANSYS.plot(
            x="t",
            y=[relax],
            label=["Prony fit (ANSYS)"],
            ax=ax1,
            logx=True,
            ls="-",
            lw=2,
            color=["C2"],
        )
        ax1.set_xlabel("Time ({})".format(units["t"]))
        ax1.set_ylabel(f"Relaxation modulus ({units[relax]})")
        ax1.legend()
        fig.show()
        return fig
