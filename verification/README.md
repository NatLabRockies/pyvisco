# Verification

Cross-checks of pyvisco's Prony-series fits against [ANSYS APDL 2021 R1].
Each notebook loads measurement data, runs the full pyvisco pipeline, then
compares the resulting Generalized Maxwell parameters with the reference
`prony_terms.MPL` produced by APDL on the same input.

| Notebook | Input | Reference |
|---|---|---|
| [`verify_freq_raw.ipynb`](verify_freq_raw.ipynb) | Eplexor raw frequency-domain measurement | [`freq_raw/prony_terms.MPL`](freq_raw/prony_terms.MPL) |
| [`verify_freq_master.ipynb`](verify_freq_master.ipynb) | User-provided frequency-domain master curve + shift factors | [`freq_master/prony_terms.MPL`](freq_master/prony_terms.MPL) |
| [`verify_time_master.ipynb`](verify_time_master.ipynb) | User-provided time-domain master curve | [`time_master/prony_terms.MPL`](time_master/prony_terms.MPL) |

The accompanying `job_prony_fit.mac` files in each subfolder are the APDL
macros used to generate the reference fits.

## CI

These notebooks are executed end-to-end on every push by
[`.github/workflows/notebooks.yml`](../.github/workflows/notebooks.yml)
via `pytest --nbval-lax`. Output comparison is intentionally disabled:
the notebooks use `%matplotlib ipympl`, whose Canvas widget HTML repr is
not stable across platforms. Instead, each notebook calls
`visco.verify.check_fit_ANSYS`, which evaluates both Prony series at the
master curve points and raises an `AssertionError` (failing the CI run) if

- any comparison metric is not finite (e.g. a `NaN` fit),
- the storage modulus (frequency domain) or relaxation modulus (time
  domain) of the pyvisco fit deviates by more than 5 % from the APDL fit
  at more than 5 % of the points,
- the root-mean-square deviation of any compared quantity, including the
  loss modulus, exceeds 0.2 decades, or
- the median deviation of the pyvisco storage or relaxation modulus from the
  measured master curve exceeds 5 %. The APDL material cards store only
  normalized Prony terms, so the APDL reference is scaled with an
  instantaneous modulus that, in the frequency-domain cases, comes from the
  pyvisco fit itself; this last criterion catches errors in the modulus
  scale that would otherwise shift both fits together.

The same checks run in the unit test suite
(`tests/test_verify.py::test_check_fit_ANSYS_verification_cases`).
Individual points at the outermost edge of the fit window can deviate more
strongly because both fits are only loosely constrained there; the
per-quantity median, quantile, and maximum deviations are reported by
`visco.verify.compare_fit_ANSYS`.

## Running locally

```bash
pip install -e ".[test]"
pytest --nbval-lax verification/
```

[ANSYS APDL 2021 R1]: https://www.ansys.com/products/ansys-workbench
