"""
Collection of functions to load measurement data and prepare pandas
dataframes for further processing.
"""

import io
import os

import numpy as np
import pandas as pd

# Reads both legacy .xls (Eplexor export) and .xlsx; replaces the deprecated
# xlrd engine.
EXCEL_ENGINE = "calamine"


def _sanitize_path(path):
    """Normalize a user-provided file path.

    Accepts ``str``, ``bytes``, or ``os.PathLike``. String paths are
    stripped of surrounding whitespace and matched surrounding quotes
    (single or double) -- both common artefacts when paths are pasted on
    Windows (e.g. Windows Explorer / PowerShell "Copy as path" wraps the
    result in double quotes, and copy-paste often introduces trailing
    newlines or leading spaces). These would otherwise surface as a
    confusing ``OSError: [Errno 22] Invalid argument`` because quotes and
    whitespace are not valid in Windows file names.

    Forward slashes, back slashes, and mixed slashes are all accepted as
    given -- ``open()`` already handles those correctly on Windows.
    """
    fspath = os.fspath(path)
    if isinstance(fspath, bytes):
        return fspath
    cleaned = fspath.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def conventions(modul):
    """
    Create dictionary with unit conventions for expected physical quantities.

    Parameters
    ----------
    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Returns
    -------
    conv : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    Notes
    -----
    Tensile moduli are denoted as ``E`` and shear moduli are denoted as ``G``.
    Only the tensile moduli are summarized in the table below. For shear modulus
    data, replace ``E`` with ``G``, e.g. ``E_relax`` -> ``G_relax``.

    ========================  ========  ===================
    Physical quantity         Variable  Unit
    ========================  ========  ===================
    Relaxation modulus:       E_relax   [Pa, kPa, MPa, GPa]
    Storage modulus:          E_stor    [Pa, kPa, MPa, GPa]
    Loss modulus:             E_loss    [Pa, kPa, MPa, GPa]
    Complex modulus:          E_comp    [Pa, kPa, MPa, GPa]
    Loss factor:              tan_del   ``-``
    Instantaneous modulus:    E_0       [Pa, kPa, MPa, GPa]
    Equilibrium modulus:      E_inf     [Pa, kPa, MPa, GPa]
    Angular frequency:        omega     rad/s
    Frequency:                f         Hz
    Time:                     t         s
    Temperature:              T         °C
    Relaxation times:         tau_i     s
    Relaxation moduli:        E_i       [Pa, kPa, MPa, GPa]
    Norm. relaxation moduli:  alpha_i   ``-``
    Shift factor:             log_aT    ``-``
    ========================  ========  ===================
    """
    m = modul
    conv = {
        "f": ["Hz"],
        "t": ["s"],
        "omega": ["rad/s"],
        "T": ["C", "°C"],
        "tau_i": ["s"],
        "alpha_i": ["-", ""],
        "tan_del": ["-", ""],
        "log_aT": ["-", ""],
        f"{m}_relax": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_stor": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_loss": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_comp": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_0": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_inf": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_i": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_relax_filt": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_stor_filt": ["Pa", "kPa", "MPa", "GPa"],
        f"{m}_loss_filt": ["Pa", "kPa", "MPa", "GPa"],
        "Set": ["-", ""],
        "RefT": ["C", "°C"],
        "C1": ["-"],
        "C2": ["C", "°C"],
    }
    return conv


def file(path):
    """
    Read data from file.

    Parameters
    ----------
    path : str or os.PathLike
        Filepath to the file that is being read. Forward, back, and mixed
        slashes are all accepted. Surrounding whitespace and a matched
        pair of surrounding quotes are stripped before opening so that
        paths copy-pasted from Windows Explorer / PowerShell
        ("Copy as path", which wraps the result in double quotes) work
        out of the box.

    Returns
    -------
    data : bytes
        File content.

    Raises
    ------
    FileNotFoundError
        If the (sanitized) path does not point to an existing file. The
        error message includes the path that was actually attempted to
        aid debugging when the input contained copy-paste artefacts.

    Notes
    -----
    This function is included to simplify the file upload within the interactive
    module where graphical dashboards are hosted on a webserver.
    """
    cleaned = _sanitize_path(path)
    try:
        with open(cleaned, "rb") as fh:
            return fh.read()
    except (FileNotFoundError, OSError) as exc:
        # Re-raise with the sanitized path surfaced so users can see what
        # was actually attempted (helpful when the input string contained
        # surrounding quotes, stray whitespace, embedded newlines, etc.).
        raise FileNotFoundError(
            f"Could not open file (resolved path: {cleaned!r}); original input: {path!r}"
        ) from exc


def prep_csv(data):
    """
    Load csv files into pandas dataframe and prepare data.

    The function removes NANs from the input data, and identifies the names of the
    pysical quantities and units from the file header. The file header must
    consit of two rows. The first row provides the name of the physical quantity
    and the second row provides the corresponding physical unit.

    Parameters
    ----------
    data : bytes
        CSV file content to be loaded into a pandas.DataFrame.

    Returns
    -------
    df : pandas.DataFrame
        Contains the csv file data.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    See also
    --------
    load.file : Returns bytes object to be used as input parameter `data`.
    """
    df = pd.read_csv(io.BytesIO(data), header=[0, 1])
    df = df.dropna()
    df = df.rename(columns=lambda s: s.strip())
    units = dict(
        zip(
            df.columns.get_level_values(0).values,
            df.columns.get_level_values(1).values,
            strict=False,
        )
    )
    df.columns = df.columns.droplevel(1)
    return df, units


def prep_excel(data):
    """
    Load Excel files into pandas dataframe and prepare data.

    The function removes NANs from the input data, and identifies the names of
    the pysical quantities and units from the file header. The file header must
    consit of two rows. The first row provides the name of the physical quantity
    and the second row provides the corresponding physical unit.

    Parameters
    ----------
    data : bytes
        Excel file content to be loaded into a pandas.DataFrame.

    Returns
    -------
    df : pandas.DataFrame
        Contains the Excel file data.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    See also
    --------
    load.file : Returns bytes object to be used as input parameter `data`.
    """
    df = pd.read_excel(
        io.BytesIO(data),
        "Exported Data",
        header=[0, 1],
        na_values="---",
        engine=EXCEL_ENGINE,
    )
    df = df.dropna()
    units = dict(
        zip(
            df.columns.get_level_values(0).values,
            df.columns.get_level_values(1).values,
            strict=False,
        )
    )
    df.columns = df.columns.droplevel(1)
    return df, units


def Eplexor_raw(data, modul):
    """
    Load raw measurement data from an EPLEXOR Excel file.

    This function loads raw Dynamic Mechanical Thermal Analysis (DMTA) measurement
    files created by a Netzsch Gabo DMA EPLEXOR. Use the `Excel Export!`
    feature of the Eplexor software with the default template to create the
    Excel file. The column headers are renamed to follow the conventions used in
    this modul. The names of the physical quantities and units are checked
    against the conventions used in this module. the individual measurements at
    different temperatures are grouped into data sets based on the frequency
    range of the individual measurement sets.

    Parameters
    ----------
    data : bytes
        Excel file content loaded into pandas.DataFrame.

    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Returns
    -------
    df_raw : pandas.DataFrame
        Contains the processed raw measurement data.
    arr_RefT : pandas.Series
        Contains the temperature levels of the measurement sets.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.

    See also
    --------
    load.conventions : Summarizes conventions for variable names and units.
    load.file : Returns bytes object to be used as parameter `data`.
    load.check_units : Raises KeyError if units don't comply with conventions.
    """
    df, units = prep_excel(data)

    df = df.rename(
        columns={
            "f": "f_set",
            f"{modul}'": f"{modul}_stor",
            f"{modul}''": f"{modul}_loss",
            f"|{modul}*|": f"{modul}_comp",
            "tan delta": "tan_del",
        },
        errors="raise",
    )
    df_raw = df[["f_set", f"{modul}_stor", f"{modul}_loss", f"{modul}_comp", "tan_del", "T"]].copy()
    # df_raw['omega'] = 2*np.pi*df_raw['f']
    # df_raw['t'] = 1/df_raw['omega']

    df_raw = get_sets(df_raw, num=0)
    arr_RefT = df_raw.groupby("Set")["T"].mean().round()
    df_raw = df_raw.join(arr_RefT.rename("T_round"), on="Set")
    df_raw.domain = "freq"
    df_raw.modul = modul

    check_units(units, modul)
    units = get_units(units, modul, df_raw.domain, True)
    return df_raw, arr_RefT, units


def user_raw(data, domain, modul):
    """
    Load raw measurement data from csv file.

    This function loads raw data of viscoelastic material characterizations
    conducted at one or more temperature levels. Either tensile or shear modulus
    data from characterizations performed in either the frequency or time domain
    are accepted. The file header must consit of two rows. The first row provides
    the name of the physical quantity and the second row provides the
    corresponding physical unit. The column headers are checked against the
    conventions used in this modul. Details on the variable names, units, and
    file header names are provided in the Notes section below.

    Parameters
    ----------
    data : bytes
        Excel file content.

    domain : {'freq', 'time'}
        Defines wether frequency domain (``freq``) or time domain (``time``) input
        data are provided.

    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Returns
    -------
    df_raw : pandas.DataFrame
        Contains the preprocessed raw measurement data.
    arr_RefT : pandas.Series
        Contains the temperature levels of the measurement sets.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.

    See also
    --------
    load.conventions : Summarizes conventions for variable names and units.
    load.file : Returns bytes object to be used as parameter `data`.
    load.check_units : Raises KeyError if units don't comply with conventions.

    Notes
    -----
    Dependent on the performed material characterization, either tensile or
    shear modulus values in either the time or frequency domain must be provided.

    Tensile moduli are denoted as ``E`` and shear moduli are denoted as ``G``.
    Frequency domain data are provided in Hertz: [f] = Hz
    Time domain data are provided in seconds: [t] = s
    Temperature levels are provided in Celsius: [T] = C
    Measurement set identifiers are provided by the column `Set`. In Set, all
    measurement points at the same temperature level are marked with the same
    number, e.g. 0, for the first measurement set. The first measurement Set (0)
    represents the coldest temperature followed by the second set (1) at the
    next higher temperature level and so forth.

    Example input files can be found here: (TBD)

    Various examples for file headers:

    ========= === ===========================  ===========================
    Domain    Row Tensile Modulus              Shear Modulus
    ========= === ===========================  ===========================
    Frequency 1   f, E_stor, E_loss, T, Set    f, G_stor, G_loss, T, Set
    Frequency 2   Hz, MPa, MPa, C, -           Hz, GPa, GPa, C, -
    Time      1   t, E_relax, T, Set           t, G_relax, T, Set
    Time      2   s, MPa, C, -                 s, GPa, C, -
    ========= === ===========================  ===========================
    """
    df_raw, units = prep_csv(data)

    if domain == "freq":
        df_raw = df_raw.rename(
            columns={
                "f": "f_set",
                f"{modul}_stor": f"{modul}_stor",
                f"{modul}_loss": f"{modul}_loss",
                "T": "T",
                "Set": "Set",
            },
            errors="raise",
        )
    elif domain == "time":
        df_raw = df_raw.rename(
            columns={"t": "t_set", f"{modul}_relax": f"{modul}_relax", "T": "T", "Set": "Set"},
            errors="raise",
        )
        df_raw["f_set"] = 1 / df_raw["t_set"]

    check_units(units, modul)
    units = get_units(units, modul, domain)

    arr_RefT = df_raw.groupby("Set")["T"].mean().round()
    df_raw = df_raw.join(arr_RefT.rename("T_round"), on="Set")
    df_raw.domain = domain
    df_raw.modul = modul
    return df_raw, arr_RefT, units


def Eplexor_master(data, modul):
    """
    Load master curve data from an EPLEXOR excel file.

    This function loads master curve data from an Excel file created with the
    EPLEXOR software. Use the `Excel Export!` feature of the Eplexor software
    with the default template to create the Excel file. The column headers are
    renamed to follow the conventions used in this modul. The names of the
    physical quantities and units are checked against the conventions used in
    this module.The modulus data, shift factors, and WLF shift function
    parameters are extracted from the Excel file.

    Parameters
    ----------
    data : bytes
        Excel file content.
    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.

    Returns
    -------
    df_master : pandas.DataFrame
        Contains the master curve data.
    df_aT : pandas.DataFrame
        Contains the shift factors.
    df_WLF : pandas.DataFrame
        Contains the WLF shift function parameters.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    See also
    --------
    load.conventions : Summarizes conventions for variable names and units.
    load.file : Returns bytes object to be used as parameter `data`.
    load.check_units : Raises KeyError if units don't comply with conventions
    """
    df = pd.read_excel(io.BytesIO(data), "Shiftlist", header=[0, 1, 2], engine=EXCEL_ENGINE)

    df_master_raw, units = prep_excel(data)

    # Prep Shift factors into df
    RefT = float(df.columns.values[1][0][:-3])
    C1 = float(df.columns.values[1][1][5:])
    C2 = float(df.columns.values[2][1][5:-2])
    WLF = [RefT, C1, C2]

    df.columns = ["T", "log_aT", "DEL"]
    df = df.drop(["DEL"], axis=1)
    df_aT = df.round({"T": 0})

    # Put fitted WLF shift function in df
    df_WLF = pd.DataFrame(data=WLF).T  #
    df_WLF.columns = ["RefT", "C1", "C2"]

    # Prep Master curve data into df
    df_master_raw = df_master_raw.rename(
        columns={
            f"{modul}'": f"{modul}_stor",
            f"{modul}''": f"{modul}_loss",
            f"|{modul}*|": f"{modul}_comp",
            "tan delta": "tan_del",
        },
        errors="raise",
    )

    df_master = df_master_raw[
        ["f", f"{modul}_stor", f"{modul}_loss", f"{modul}_comp", "tan_del"]
    ].copy()
    df_master["omega"] = 2 * np.pi * df_master["f"]
    df_master["t"] = 1 / df_master["f"]
    df_master.RefT = RefT
    df_master.domain = "freq"
    df_master.modul = modul

    check_units(units, modul)
    units = get_units(units, modul, df_master.domain, True)
    return df_master, df_aT, df_WLF, units


def user_master(data, domain, RefT, modul):
    """
    Load master curve data from csv file.

    Either tensile or shear modulus data from materials characterizations
    performed in either the frequency or time domain are accepted.
    The file header must consit of two rows. The first row provides
    the name of the physical quantity and the second row provides the
    corresponding physical unit. The column headers are checked against the
    conventions used in this modul. Details on the variable names, units, and
    file header names are provided in the Notes section below.

    Parameters
    ----------
    data : bytes
        Excel file content.
    domain : {'freq', 'time'}
        Defines wether frequency domain (``freq``) or time domain (``time``) input
        data are provided.
    RefT : int or float
        Reference tempeature of the master curve in Celsius.
    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Returns
    -------
    df_master : pandas.DataFrame
        Contains the master curve data.
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.

    See also
    --------
    load.conventions : Summarizes conventions for variable names and units.
    load.file : Returns bytes object to be used as parameter `data`.
    load.check_units : Raises KeyError if units don't comply with conventions.

    Notes
    -----
    Dependent on the performed materials characterization, either tensile or
    shear modulus values in either the time or frequency domain must be provided.

    Tensile moduli are denoted as ``E`` and shear moduli are denoted as ``G``.
    Frequency domain data are provided in Hertz: [f] = Hz
    Time domain data are provided in seconds: [t] = s

    Example input files can be found here: (TBD)

    Various examples for file headers:

    =========  ===  ===================  ===========================
    Domain     Row  Tensile Modulus      Shear Modulus
    =========  ===  ===================  ===========================
    Frequency  1    f, E_stor, E_loss    f, G_stor, G_loss
    Frequency  2    Hz, MPa, MPa         Hz, GPa, GPa
    Time       1    t, E_relax           t, G_relax
    Time       2    s, MPa               s, GPa
    =========  ===  ===================  ===========================
    """
    df_master, units = prep_csv(data)

    if domain == "freq":
        df_master = df_master.rename(
            columns={"f": "f", f"{modul}_stor": f"{modul}_stor", f"{modul}_loss": f"{modul}_loss"},
            errors="raise",
        )
        df_master["omega"] = 2 * np.pi * df_master["f"]
        df_master["t"] = 1 / df_master["f"]
    elif domain == "time":
        df_master = df_master.rename(
            columns={"t": "t", f"{modul}_relax": f"{modul}_relax"}, errors="raise"
        )
        df_master["f"] = 1 / df_master["t"]
        df_master["omega"] = 2 * np.pi * df_master["f"]

    check_units(units, modul)
    units = get_units(units, modul, domain)

    df_master.RefT = RefT
    df_master.domain = domain
    df_master.modul = modul
    return df_master, units


def user_shift(data_shift):
    """
    Load user provided shift factors from csv file.

    Two columns need to be provided in the input file. One for the shift
    factors `log_aT` and one for the corresponding temperatures `T`.
    The file header must consit of two rows. The first row provides
    the name of the physical quantity and the second row provides the
    corresponding physical unit. The column headers are checked against the
    conventions used in this modul. Details on the variable names, units, and
    file header names are provided in the Notes section below.

    Parameters
    ----------
    data_shift : bytes
        CSV file content.

    Returns
    -------
    df_aT : pandas.DataFrame
        Contains the shift factors and corresponding temperatures.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.

    See also
    --------
    load.conventions : Summarizes conventions for variable names and units.
    load.file : Returns bytes object to be used as parameter `data`.
    load.check_units : Raises KeyError if units don't comply with conventions.

    Notes
    -----
    Example file header:

        ===  =========
        Row  Header
        ===  =========
        1    T, log_aT
        2    C, -
        ===  =========

    Example input files can be found here: (TBD)
    """
    df_aT, units = prep_csv(data_shift)
    df_aT = df_aT.rename(columns={"T": "T", "log_aT": "log_aT"}, errors="raise")

    check_units(units)
    return df_aT


def get_sets(df_raw, num=0):
    """
    Group raw data into measurement sets conducted at the same temperature.

    Parameters
    ----------
    df_raw : pandas.DataFrame
        Raw measurement data.
    num : int, optional
        Number of measurement points per temperature level.
        Default is 0, which means that the number of measurement points
        within a set is evaluated based on the provided frequency range
        of the measurement points. The first occurance of the
        maximum frequency is used to identify the number of measurement points
        per temperature level.

    Returns
    -------
    df_raw : pandas.DataFrame
        Contains additional column `Set` compared to input data frame.

    Notes
    -----
    This function is intended to be used in combination with input files provided
    by the Eplexor software. Hence, it is limited to measurements in the
    frequency domain.
    """
    iset = -1
    lset = []
    if num == 0:  # Identify measurement sets based on frequency range
        num = df_raw["f_set"].idxmax() + 1
    for i in range(df_raw.shape[0]):
        if i % num == 0:
            iset += 1
        lset.append(iset)
    df_raw["Set"] = lset
    return df_raw


def get_units(units, modul, domain, Eplexor=False):
    """
    Get the physical units based on the measurement data loading condition
    (tensile or shear) and domain (time or frequency).

    Parameters
    ----------
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.
    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.
    domain : {'freq', 'time'}
        Defines wether frequency domain (``freq``) or time domain (``time``) input
        data are provided.
    Eplexor : bool, default = false
        If input file is Excel file from Eplexor software -> True
        If input file is CSV file from user instrument -> False

    Returns
    -------
    conv : dict of {str : str}
        Conventions for physical quantities as key and corresponding units as
        itmes for the provided measurement loading conditions and domain.
    """
    conv = conventions(modul)

    if domain == "freq":
        if Eplexor:
            pascal = units[f"{modul}'"]
        else:
            pascal = units[f"{modul}_stor"]
    elif domain == "time":
        pascal = units[f"{modul}_relax"]

    for key in conv.keys():
        if key[0] == modul:
            conv[key] = pascal
        else:
            conv[key] = conv[key][0]
    return conv


def check_units(units, modul="E"):
    """
    Check that the input file units conform with the conventions used in this
    modul.

    The input units are compared against the conventions used for the measurement
    loading conditions and domain. For frequency domain data, the storage and
    loss modulus values must have the same unit.

    Parameters
    ----------
    units : dict of {str : str}
        Contains the names of the physical quantities as key and
        the corresponding names of the units as item.
    modul : {'E', 'G'}
        Indicates wether tensile (``E``) or shear (``G``) modulus data are provided.

    Raises
    ------
    KeyError
        If the file header variable names or units do not follow the
        conventions used in this module.
    """
    m = modul
    conv = conventions(m)

    for key in units.keys():
        if key in conv.keys():
            if units[key] not in conv[key]:
                msg = "Wrong unit provided for {}! {} provided, which should be {}."
                raise KeyError(msg.format(key, units[key], conv[key]))
        if key == f"{m}_stor":
            if units[f"{m}_stor"] != units[f"{m}_loss"]:
                msg = (
                    "Storage modulus ('{0}_stor') and loss modulus('{0}_loss') must have same unit!"
                )
                raise KeyError(msg.format(m))
