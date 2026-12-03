# Lyman-alpha during reionization

The eight-page manuscript and the one-page contact sample are in `paper/`. Both use REVTeX 4.2. The red damping wing is evaluated along geodesics through prescribed, homogeneous gas histories. The particle–mesh sightline experiment uses a separate single-epoch matter realization; the photon scattering experiment uses a separate locally uniform, cold gas state.

## Reproduce the paper

These commands start in the enclosing data directory containing `receiver.py`, `inputs/` and `upgrade/`. They use Python 3 with NumPy, SciPy, pandas, Matplotlib and PyMuPDF, together with pdfLaTeX, PGF and REVTeX 4.2. The figure PDFs already present are sufficient for a manuscript-only build.

```bash
python upgrade/paper/make_figures.py --data .
python upgrade/thermal/plot.py
python upgrade/solver/plot_convergence.py
python upgrade/line_transfer/profiles.py --data . --plot
PYTHONPATH=. python upgrade/line_transfer/voigt_tangent.py
python upgrade/solver/ray_check.py --data .
cd upgrade/paper
pdflatex -halt-on-error manuscript.tex
pdflatex -halt-on-error manuscript.tex
pdflatex -halt-on-error contact_sample.tex
pdflatex -halt-on-error contact_sample.tex
```

The primary spectrum displays the archived reference trajectories. The numerical section re-evaluates the same physical beam on the threshold-resolved, implicit–explicit trajectories. The included compact ray segments reproduce all three updated transmission curves. The warm-initial-state and stronger-source gas histories share the prescribed star-formation and spectral shape. Neither the initial shear amplitude nor the intrinsic line is inferred from data.

## Numerical and physics controls

- `line_transfer/` computes the photon-weighted transmission, swaps the neutral and temperature histories separately, and tests a first-order shear derivative against an analytic Voigt derivative.
- `thermal/` instruments 17 signed native temperature contributions, provides ten reference and plasma-variant run results, and derives the hydrogen bolometric Gaunt factor. See its README for native replay and the temperature range.
- `solver/` contains the conservative threshold-band reconstruction, full response comparisons, and reduced, independently traceable ray data. Its README specifies ray and spectrum regeneration.
- `vigilode/` contains the native implicit–explicit modification and the path to rebuild and repeat the two-clock calculations, with the donor revision and license. Its README identifies the actual reused modules.
- `review/` records print checks and the finite spatial-path sensitivity. `RESEARCH_STATUS.md` gives the scope of the evidence against the upstream project nodes.
