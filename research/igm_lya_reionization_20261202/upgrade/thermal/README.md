# Coupled H/He thermal rates and hydrogen free–free feedback

The native integrated solver evolves H/He chemistry, thermal energy and the ionizing photon grid on the same proper-time steps. The opt-in output hook in `thermal_hook.rs.inc` records 17 signed temperature increments at the accepted update, including the change in particle number, the prescribed expansion substeps, three photoheating rates, species-level collisional ionization and excitation, radiative and dielectronic recombination, bremsstrahlung and Compton exchange. These data refer to the original implicit-midpoint runs used for the published thermal histories.

`thermal_budget.npz` contains 256 redshift intervals for the 512-cell, 8192-step histories. Bin increments sum the accepted native increments; average rates divide by the elapsed proper time in each bin. `thermal_summary.json` also contains the independent 256-cell results. Each CSV hash matches the original uninstrumented gas history. The peak absolute cumulative first-law residual is below 1e-8 K in every run. Contributions to the thermal response compare perturbed and fiducial histories. An individual term includes composition and temperature changes elsewhere in the coupled system. A positive difference in a cooling term means reduced cooling.

`rkte_feedback.json` and `rkte_feedback.npz` come from replacing the H II bolometric free–free coefficient in the thermal integrator and repeating the radiation–chemistry evolution. The He II and He III free–free rates retain their native values. For Z=1, the mean Gaunt factor for this calculation is the integral of the van Hoof thermally averaged spectral factor against exp(−u) du with u=hν/(k_B T). The stellar source and finite Lyα propagation interval are held fixed. The C kernel and Z=1 table in `pm/plasma` retain their original license and attribution. The resulting change in direct transmission contains the chemistry and temperature response. Each continuum lookup acts only on the thermal cooling channel.

## Replay from the published project

Run these commands from the directory containing `receiver.py`, `ax12/` and `upgrade/`. Set `REI_REPO` to a git checkout that contains public commit 50fa4aeeb506692ce072573abf54fd3b28141fc1, and choose two new empty output locations. Rust/Cargo, a Linux C toolchain, Python with NumPy/SciPy/pandas/Matplotlib, and pdfLaTeX+PGF are required for the complete replay.

    bash upgrade/thermal/run_native.sh "$REI_REPO" "$NATIVE_OUT"
    python upgrade/thermal/reduce_budget.py "$NATIVE_OUT" ax12/summary.json "$RESULTS_OUT"
    python upgrade/thermal/rkte_gaunt.py --plasma pm/plasma --output "$RESULTS_OUT/rkte_gaunt.json"
    bash upgrade/thermal/run_rkte.sh "$NATIVE_OUT" "$FEEDBACK_OUT"
    python upgrade/thermal/reduce_rkte.py "$NATIVE_OUT" "$FEEDBACK_OUT" receiver.py "$RESULTS_OUT"
    python upgrade/thermal/plot.py

`rkte_gaunt.py` independently recomputes the 1025 coefficients embedded in the native run between 1 and 1,000,000 K. The frequency integral is split at the donor's interpolation knots. An 8-to-16-node comparison and a separate 64-temperature check quantify quadrature and temperature-interpolation accuracy. `plot.py` reads the included reduced data, so plotting alone requires no native integration.

A replay from all ten native trajectories matched every recorded temperature-budget value and every feedback state array. The feedback JSON also reproduced byte for byte under SciPy 1.11.4 and NumPy 1.26.4. The receiver imports physical constants through SciPy. A second runtime shifted the absolute direct transmission by at most 5.37e-10 and its paired free–free response by less than 7e-14 percentage points.
