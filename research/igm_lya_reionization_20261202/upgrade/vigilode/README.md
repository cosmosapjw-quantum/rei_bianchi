# IMEX time-integration control

The opt-in Cargo feature `vig-imex` builds the reference H/He gas solve with a variable-step Adams–Bashforth evaluation of the Compton source. An initial forward Euler evaluation starts the two-step formula. Midpoint evaluation retains the remaining native thermal and chemical coupling. The explicit calculation uses the energy per H nucleus. The code reuses VigilODE pivoted LU and weighted residual routines from `27840896398b03efe64ba6f3da196741b3421047`. The patch includes their license and leaves the separately enabled spectral free–free path on the native split. REI is pinned to `50fa4aeeb506692ce072573abf54fd3b28141fc1`.

The receipt `full.json` contains results at fixed 16,384 steps as the energy grid is refined, fixed 512 energy cells as time steps are doubled, and for a change of integrator at each of three matched energy grids. The threshold-resolved spectral remap is present for each of these comparisons. The original spectral transport is in `../solver/baseline_ladder.json`. Each file lists the original field floors, active counts and the worst relative change, or the repository coordinates needed to reconstruct them. `ax12_full.json` records 18 matched runs spanning two geometries, three source/initial-condition scenarios and three joint numerical resolutions. Interactions below every floor have no measurable relative convergence rate.

The driver below reconstructs both patches in a new working directory, keeping the input Git checkout untouched. The smoke run reproduces the 256-cell, 4096-step, high-escape-fraction isotropic history and compares its exact SHA256 with the archived native CSV. The all run generates the full spectral, time and alternate-source comparisons along with raw CSVs and JSON accuracy reports. The full replay requires disk space for the raw histories and Rust builds. Use Python 3.12+, Cargo with a compatible Rust toolchain and NumPy/SciPy installed for scoring.

```sh
python reproduce.py /path/to/rei_bianchi /path/to/new-smoke --suite smoke
python reproduce.py /path/to/rei_bianchi /path/to/new-campaign --suite all --workers 2
```

`build_imex.py` additionally records the original pinned VigilODE source extraction and the mechanical changes used to produce the adapter. The two supplied patches can be applied directly to a clean tree at the REI source pin and compiled independent of the replay driver.
