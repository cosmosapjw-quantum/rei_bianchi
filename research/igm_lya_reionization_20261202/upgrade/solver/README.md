# Resolving transport across moving photoionization edges

The parent is REI `50fa4aeeb506692ce072573abf54fd3b28141fc1`. In the previous positive reconstruction, one pair of moment constraints applies to every node in a quadrature cell. When that cell straddles an atomic edge, a remap can shift photons across the edge while conserving both totals. The replacement applies the two constraints to each old-time physical photoionization band. A point carrier represents the old mean energy if the new quadrature cannot realize it with positive populations. The active 2048- and 4096-cell trajectories record zero such fallbacks. Use receiver mode 8 for the new rule. The original mode 1 remains available for comparison. `threshold.patch` includes a unit test that forces a point fallback while checking positivity and both bandwise moments. `stratify.py` preserves the earlier experimental insertion and is unnecessary for the guarded feature.

At fixed 16,384 proper evolution intervals (spaced uniformly in log mean scale factor), each run was evaluated on the original 611 common scale-factor and 611 common elapsed-time samples. For each quantity the signed response is the positive-shear history minus the isotropic history. At the high-resolution activity floor or above, a change of at least 10 percent is counted as a miss. `baseline_ladder` and `threshold_ladder` contain the full seven-component response arrays, field floors and summarized residuals for the 512, 1024, 2048, 4096 spectral grid sequence. The JSON headers identify raw histories, native controls, Newton residuals, tally fallbacks and conservation checks.

After installing NumPy, SciPy, pandas, Matplotlib and a PGF-capable pdfLaTeX, the following commands replay the downstream beam and plot. Set the working directory to this file's directory. The REI data argument is the analysis dataset containing `receiver.py` and `inputs/`.

```sh
python ray_check.py --data ../..
python plot_convergence.py
```

The numerical replay integrates the evolving Voigt cross section through proper path lengths 1 to 10 Mpc at mean emission redshift 7, for 91 emitted red offsets. `ray_segments.npz` stores the fixed-gas midpoint series and 2048-cell IMEX series. `variant_segments.npz` stores the matched 1024-cell IMEX source variants. Both contain the prior and next gas knots for the complete 0 to 20 proper Mpc range; the shear exponent was integrated on the full trajectory before cropping. Each ray uses the root dataset's hydrogen normalization. The observable is the surviving direct beam. `ray_recheck.json` summarizes the three geometries and the stronger-source case. `ray_recheck_spectra.npz` retains each velocity and observable.

After running the native solver with `../vigilode/reproduce.py`, the two ray projections can also be regenerated. With SYS set to the absolute dataset path and RUN to the replay output,

```sh
PYTHONPATH="$SYS" python export_ray.py --data "$RUN/threshold" --imex "$RUN/campaign" --out ray_segments.npz
PYTHONPATH="$SYS" python export_variant_ray.py --source "$RUN/ax12" --output variant_segments.npz
```
