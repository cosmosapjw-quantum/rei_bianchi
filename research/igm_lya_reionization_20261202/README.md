# Lyman-alpha transfer through a reionizing, anisotropically expanding intergalactic medium

The manuscript and one-page work sample are in `upgrade/paper/`. Figures and formulae are vector graphics typeset with LaTeX. The reference cosmology, gas histories and all plotted data are included. See [upgrade/README.md](upgrade/README.md) for figure, transport, thermochemistry and solver commands.

## Physics and numerical input

* `receiver.py` evaluates the finite direct-beam optical depth on native homogeneous H/He histories, including temperature-dependent Voigt broadening and the directional photon redshift in axisymmetric Bianchi I. Distances are proper. The reported comparison uses emission redshift 7, a red offset of 200 km/s and an absorbing path from 1 to 10 proper Mpc.
* `inputs/` supplies the original five-shear abundance histories, paired native ray histories and physical scenario lock. `ax12/fine_states.npz` contains six complete source and gas-temperature perturbation histories. The original simulation driver for these histories is `ax12/reproduce.sh`. Native producer commands use REI Git object `50fa4aeeb506692ce072573abf54fd3b28141fc1`.
* `donors/matched_receiver.py` reconstructs the direct-beam comparison at 512, 1024 and 2048 ionizing-energy cells from the accompanying arrays. The upgraded spectral and temporal comparisons are in `upgrade/solver/` and `upgrade/vigilode/`.
* `pm/z7_fields.npz` stores the simulated 64³ density and line-of-sight peculiar velocity, the proper/comoving conversion and the redshift. `pm/receipt.json` identifies the private upstream PM producer by source hashes. The public receiver replays the sightlines from these field arrays. `pm/spatial.json` supplies the matched 32³/64³/128³ comparison. The snapshot and the coherent scattering experiment in `scattering/` represent distinct physical setups.
* The two van Hoof continuum files retain their redistribution conditions in the original file headers under `pm/plasma/`. The transferred VigilODE kernels and their MIT license are in `upgrade/vigilode/`.

## Replay from the archived density and velocity

    python pm/check_sightlines.py
    python donors/matched_receiver.py --out /tmp/rei-matched.json
    python scattering/run.py

Python replay requires NumPy, SciPy and pandas. Plotting also uses Matplotlib. A publication snapshot can be verified with `sha256sum -c SHA256SUMS` in this directory.
