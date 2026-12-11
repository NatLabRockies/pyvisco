---
title: 'pyvisco: A Python library for identifying Prony series parameters of linear viscoelastic materials'
tags:
  - Python
  - viscoelasticity
  - material modeling
  - Prony series
  - Generalized Maxwell model
  - curve fitting
  - dynamic mechanical analysis
  - time-temperature superposition
  - finite element analysis
authors:
  - name: Martin Springer
    orcid: 0000-0001-6803-108X
    corresponding: true
    affiliation: 1
affiliations:
  - name: National Laboratory of the Rockies, United States
    index: 1
    ror: "036266993"
date: 4 June 2026
bibliography: paper.bib
---

# Summary

Polymeric materials commonly used in engineering applications, such as the
encapsulants and backsheets in photovoltaic modules, adhesives in structural
joints, and rubbers in seals and dampers, exhibit time- and
temperature-dependent mechanical behavior. The theory of linear viscoelasticity
provides a framework to describe this behavior, and the Generalized Maxwell
model represented through a Prony series is widely adopted in commercial
finite element analysis (FEA) software to simulate viscoelastic response of
thermorheologically simple materials under
mechanical and thermal loads. Identifying the Prony series parameters from
experimental measurements is, however, a non-trivial multi-step process that
involves data conditioning, time–temperature superposition (TTSP), shift
function fitting, and constrained non-linear least-squares optimization.

`pyvisco` is an open-source Python library that automates this workflow.
Given either raw isothermal measurements at multiple temperatures (from
dynamic mechanical thermal analysis (DMTA) or relaxation experiments) or a
pre-assembled master curve, the library constructs the master curve via TTSP,
fits Williams–Landel–Ferry (WLF) and polynomial shift functions, and
identifies the relaxation times $\tau_i$ and moduli $E_i$ (or shear moduli
$G_i$) of a Prony series compatible with the Generalized Maxwell model. An
optional minimization routine produces a reduced-term Prony series suitable
for computationally efficient FEA simulations. The library is accessible through
a programmatic application programming interface (API) and through a
Jupyter-based graphical user interface (`LinViscoFit.ipynb`) that runs without
local installation as a Voila application on Hugging Face Spaces. Library outputs
are verified against the curve-fitting routine of ANSYS APDL
2021 R1 (ANSYS Inc., Canonsburg, Pennsylvania) using bundled reference cases.

# Statement of need

Viscoelastic analyses of polymers draw on Boltzmann superposition, the
Generalized Maxwell model, time--frequency interconversion, and
TTSP [@brinson2015polymer; @ferry1980viscoelastic;
@park1999methods; @roylance2001engineering; @williams1955temperature].
The characterization workflow of @springer2020fracture illustrates the steps
needed to translate measurements into a Prony series for FEA:

- shifting isothermal measurement sets in the frequency or time domain to
  form a master curve at a reference temperature;
- fitting a shift function (e.g., WLF [@williams1955temperature],
  Arrhenius, or low-degree polynomial) to parameterize the temperature
  dependence;
- selecting an appropriate number and distribution of Prony terms;
- solving a bound-constrained least-squares problem to identify $\tau_i$
  and $E_i$ while enforcing $E_\infty \geq 0$ and $\sum \alpha_i \leq 1$;
- optionally reducing the number of Prony terms to keep FEA simulations
  tractable.

Researchers often assemble these steps in spreadsheets or scripts when
their instrument software supports only part of the workflow. `pyvisco`:

1. accepts both raw and pre-shifted master-curve inputs in CSV or Eplexor
   Excel format;
2. exports tabulated Prony parameters for preparing finite element material
   input and, when fitted, WLF and polynomial shift-function coefficients;
3. is accessible to non-programmers through a browser-based notebook
   interface (powered by `ipywidgets`) without local installation; and
4. is verified against ANSYS APDL on a reference benchmark set kept in the
   repository.

The library targets researchers characterizing polymeric materials (e.g., photovoltaic (PV)
encapsulants, adhesives, elastomers, hydrogels) and engineers preparing
material cards for viscoelastic FEA simulations.

# State of the field

Several tools support viscoelastic characterization:

- **Commercial DMTA software** (Netzsch GABO Eplexor, TA Instruments TRIOS,
  Anton Paar RheoCompass) can construct master curves and fit shift
  functions, but Prony series export and reduced-term optimization for FEA
  are limited or absent, and licensing restricts reproducibility.
- **`pyRheo`** [@miranda2024pyrheo] fits fractional and integer-order
  constitutive models rather than targeting a DMTA-to-Prony workflow.
- **`RepTate`** [@boudara2020reptate] is an open-source desktop rheology
  suite with a graphical interface and precompiled binaries. Both packages
  support TTSP and discrete Maxwell-mode fitting; `pyvisco` focuses on
  preparing material parameters from laboratory measurements in a browser.
- **MATLAB and Python scripts** implement study-specific fitting procedures
  [@barrientos2019optimal; @park1999methods].

Several approaches to spectrum identification are well established.
@baumgaertel1989determination vary mode strengths and relaxation times,
merging or eliminating modes to obtain a parsimonious discrete spectrum.
@likhtman2005single fits equidistant Maxwell modes to the relaxation
modulus to calculate the complex modulus. @takeh2013computer derive a
discrete spectrum from a regularized continuous spectrum.

`pyvisco` has a narrower objective: reproduce the measured response over
the experimental window with a practical number of Maxwell terms. By
default it fits mode strengths on a logarithmic grid of relaxation times.
The user can also refit with fewer terms and adjustable relaxation times.
The contribution is the workflow from an instrument export or master curve
to parameter tables, available through the Python API or in a browser
without local installation.

# Scope and limitations

The fit describes linear viscoelastic response over the measurement window.
Modes near its edges are less constrained, and the fitted spectrum need not
be unique. Horizontal shifting assumes thermorheological simplicity.
Converting tensile to shear relaxation for FEA requires an assumption or
independent measurement of volumetric response. Finite-strain or damage
behavior requires separate identification and validation. The APDL benchmarks
compare fitted material responses, not FE simulation results.

# Software design

`pyvisco` is organized as a small set of single-purpose modules
(`load`, `master`, `shift`, `prony`, `opt`, `out`, `verify`, `styles`,
`inter`) that each expose pure functions operating on `pandas.DataFrame`
inputs. This functional, dataframe-centric design was chosen so that:

- each step (loading, master-curve assembly, shift-function fitting,
  Prony fitting, optimization, output) can be invoked, inspected, and unit
  tested in isolation;
- intermediate states are first-class data artifacts that can be cached,
  exported, or visualized without re-running upstream computations; and
- the user interface layer (`inter.py`, an `ipywidgets`-based controller)
  is a thin orchestration layer with no domain logic of its own.

The Prony fit is formulated as a bound-constrained non-linear least-squares
problem solved with SciPy's L-BFGS-B implementation [@virtanen2020scipy],
following the formulation of @barrientos2019optimal and the
interconversion methodology of @park1999methods. Time-domain to
frequency-domain conversion of relaxation data uses the Fourier
transformation summarized in @springer2020fracture. Master curves are
optionally smoothed using a Savitzky--Golay filter [@savitzky1964smoothing]
before Prony-series fitting to suppress measurement noise without
broadening the relaxation spectrum. The reduced-term optimization routine
progressively removes Prony terms and refits, using the ratio of residuals
($R^2_{\mathrm{opt}} \approx 1.5\,R^2_0$) as a default stopping heuristic
that the user can override. Numerical routines build on `numpy`
[@harris2020array], `scipy` [@virtanen2020scipy], `pandas`
[@mckinney2010data], and `matplotlib` [@hunter2007matplotlib]; the graphical
user interface (GUI) is served by Voila as a Docker-based Hugging Face Space.

Outputs include the fitted Prony parameters as CSV, plots in PNG, and a
single ZIP archive bundling all results for downstream FEA use. The
`verification/` directory contains end-to-end notebooks comparing `pyvisco`
fits against ANSYS APDL 2021 R1 reference cases; these notebooks are
executed on every push via GitHub Actions to guard against regressions.

# Research impact statement

`pyvisco` originated to support viscoelastic characterization of PV
module encapsulants and interconnect adhesives, as part of the
reliability and durability research described by @springer2020fracture.
That study used the fitted adhesive properties in a finite element
submodel of a shingled-cell PV module before the package was released.
Since its initial public release in 2022 the package has been published on
PyPI, archived on Zenodo with a DOI per release [@springer2022pyvisco],
indexed by Read the Docs,
and developed openly on GitHub with continuous integration, an issue
tracker, a tagged release history, and a public changelog spanning the v1.x
and v2.x series.

The v2.0 release re-organized the codebase into the modular layout described
above, added a verified test suite, modernized the packaging (PEP 621
`pyproject.toml`, Python ≥ 3.11), and introduced standalone tutorial scripts
in addition to the interactive notebook so the library can be used in
headless and continuous-integration contexts.

Eight publications and reports document applications ranging from food
science and pavement engineering to microelectronics and biomechanics.
Most use the software for material characterization.
@mirandavaldez2024methylcellulose used `pyvisco` to fit the generalized
Maxwell baseline for comparison with fractional models of aqueous
methylcellulose. Other groups fitted spectra for solid propellants
[@gouhier2024solid] and cork agglomerates [@lebarbenchon2025foam], or
reused fitting code for epoxy coatings [@tiefenthaler2025steel].
@lin2024nidmta used the package to construct master curves, fit a WLF
shift function, and identify five Prony terms for a packaging adhesive.

The role of the software in subsequent simulations varies.
@johansson2024handball used `pyvisco` to construct master curves before a
separate fit and conversion for LS-DYNA. @shine2023bitumen reported FE
simulations to determine specimen-geometry corrections for bitumen fatigue tests.
@lin2025polymerfilms documented direct use of the fitted parameters:
when WLF did not describe the measured shifts, they customized `pyvisco`
to construct master curves at 17 reference temperatures. They imported the
resulting Prony parameter sets into ANSYS Workbench and compared predicted
film-on-wafer curvature with measurements.

# AI usage disclosure

Generative AI tools were used during the preparation of the v2.x release and
of this manuscript:

- **Tools/models used:** GitHub Copilot in Visual Studio Code (Claude Opus
  4.7 and GPT-class models accessed through Copilot Chat), used during
  development between 2024 and 2026.
- **Where used:** (a) refactoring of the v1.x codebase into the modular
  layout, including renaming and reorganization of functions; (b) drafting
  and updating user-facing documentation (`README.md`, the changelog under
  `docs/changelog/`, docstrings, tutorial scripts); (c) drafting unit-test
  scaffolding under `tests/`; (d) initial drafting of this `paper.md`.
- **Where not used:** the core numerical formulation of the Prony fit,
  shift-function fits, and time-temperature superposition algorithms
  predate the use of AI assistance and were authored by the human author;
  the verification notebooks against ANSYS APDL and their reference data
  were authored manually.
- **Verification:** All AI-assisted code was reviewed by the author before
  commit, executed locally, and validated by the existing test suite and the
  end-to-end verification notebooks comparing `pyvisco` outputs against
  ANSYS APDL. AI-assisted prose was reviewed and edited by the author for
  accuracy. The author takes full responsibility for the correctness,
  originality, and licensing of all materials in this submission.

# Acknowledgements

The author thanks colleagues for early feedback on the workflow, and the
maintainers of `numpy`, `scipy`, `pandas`, `matplotlib`, and `ipywidgets`
on which `pyvisco` builds.

This work was authored by the National Laboratory of the Rockies for the
U.S. Department of Energy (DOE), operated under Contract
No. DE-AC36-08GO28308. Funding was provided as part of the Durable Module
Materials Consortium 2 (DuraMAT 2), funded by the U.S. Department of
Energy Office of Critical Minerals and Energy Innovation Integrated
Energy Systems Office, agreement number 38259. The views expressed in
the article do not necessarily represent the views of the DOE or the
U.S. Government. The U.S. Government retains and the publisher, by
accepting the article for publication, acknowledges that the
U.S. Government retains a nonexclusive, paid-up, irrevocable, worldwide
license to publish or reproduce the published form of this work, or
allow others to do so, for U.S. Government purposes.

# References
