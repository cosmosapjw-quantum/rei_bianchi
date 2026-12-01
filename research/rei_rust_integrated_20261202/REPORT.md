# REI independent Rust research cycle, 2026-12-02

Baseline b404983c964fcb4bd3c90c93f12c3b209f80c01c; separate sparse worktree
and branch research/rei-rust-integrated-20261202. Original AX11 immutable
source, original worktree, production acceptance and other project repos
not modified. Native subagents not exposed; directly executed five bounded
theory/coding routes, not five complete ten-stage loops. See THEORY.md.

## Results
* 41 complete full histories (18 fixed q, 23 emission cohort including three
  geometry controls), 278528 accepted steps, and one 512-step pilot refusal
  at a=.16483043907907852 (443 accepted, Newton iteration cap).
* All successful histories start at the same source-bound approximate
  conditional IC. No parameter fit or source rate rescaling between cases.
* Worst absolute cumulative photon-number residual 1.155e-14/H, photon
  energy residual 3.553e-13 eV/H, total energy residual 4.922e-11 eV/H.
  Root residual <=1e-13. All original cumulative source-scaled ledger
  bounds passed; this is not a signed-response convergence claim.
* Fixed q refinement 1024->2048 (8192 time steps, taper P2) leaves
  239/191 fixed-a/fixed-t misses. At lower resolution 256->512 P1:
  637/429. No promotion of fixed-grid source quadratures.
* Cohort B128, GL8, S32, 8192 gas steps with two emission-age slabs
  and local receiver tolerance 1e-8: ZERO z50=6.846613030487967,
  interval tau=.0321807996594568, T_end=7657.440433862 K;
  PLUS z50=6.846605062919691, tau=.03218053944530261,
  T_end=7657.445448333 K. Max packet counts 1472/1454.
  Fine step 16384 ZERO/PLUS T_end=7657.180054/7657.474503 K.
  B256, 1e-9 ZERO/PLUS T_end=7657.483021/7657.314205 K.
  S64 source change yields different endpoints; no high-precision parity.
* Original 611 common coordinates, 7 observables, original strict
  above-floor relative difference <0.1, PCHIP:
  cohort time 4096->8192 (E5) 155/163 misses; high time 8192->16384
  (E8, A2) 198/215; joint bin/tolerance refinement B128 E8->B256 E9
  173/200; age refinement 251/245; source S32->64 229/236; GL8->16
  190/181. Prior packet8192 vs cohort A2 287/271. The prior packet
  time 4096->8192 comparator was better (16/103 misses).
  New method is a constructive alternative but NOT a replacement or
  successful signed convergence fix. Interpolation procedure is a common
  diagnostic, not a guarantee of exact native query evaluation.
* Transition (0.01<=x_HII<=.95) plus-minus baseline contrast:
  max 2.4743657437431565e-6. SAMEH-ZERO <=8.88e-16, odd component
  <=2.78e-16, HALF vs quarter response mismatch <=5.87e-12.
  Physical plus proper-time difference -2.49032580248e11 s.
  This reproduces the previous conditional clock-dominant transition,
  not a general Bianchi statement. GL16 transition max 2.4743657440762235e-6.
  Later phase is sensitive to radiation/threshold representation.
* Atomic on sampled ZERO cohort B128 A2 trajectory, stride 8 with
  endpoint: native charge relative defect <=7.40e-17 and thermal +
  binding + escape ledger <=1.22e-16. Posthoc trapezoid FF gross
  0.1298482618 eV/H, inverse absorption 2.2423937e-6 eV/H.
  Ratio may exceed 1 while gas colder than Planck bath. RCT common
  supported duration 61.35%, nominal KF96/GM25 integrated counts per H
  1.58108e-7/2.68784e-6, binding release 6.45387e-6/1.09716e-4 eV/H.
  No extrapolation or claim of total RCT history, heat deposition, or
  feedback; both channels remain diagnostic. Baseline CR/HH/RCT OFF.
* RKTE-inspired two positive P4 preparations at actual a=.1:
  same initial monopole/quadrupole to roundoff, HeI receiver moment
  4.405681311388223e-18 vs 4.177972736217949e-18 cm^2 per unit
  initial photon count. Relative contrast ~5.45% (relative to minus).
  GL32/64/128 agree; tuned monoenergetic threshold probe, not actual
  broadband REI ionization history. Finite-tilt event Lorentz residual
  <=5.78e-16. No physical coupled tilted evolution.
* Memory composition on actual accepted transport nodes: max stock
  defect 3.47e-18 photons/H. Separate manufactured 256-step probe using
  actual source/opacity coefficients: affine replay error 1.39e-17,
  initial-state derivative FD 2.039791946e-7 vs 2.039793410e-7 exact.
  This is not a full coupled adjoint or fixed-ray physical trajectory.

## Decision and failures
Original AX11 remains PARTIAL_ADVANCE_NOT_ADMITTED. Retain prior best
packet implementation and new independent path. Main remaining blocker
is future threshold-crossing representation / paired signed error;
a local receiver moment test cannot bound all subsequent evolution.
Not resolved: original T2 full native continuation, original signed
gate, exact continuum source/transport convergence, full atomic spectra,
nonlinear coupled adjoint, general Bianchi and dynamical Einstein feedback.
First sparse-tree full original test lacked three tracked binding
templates; after materializing original fixtures, full suite passed
358 tests. New crate six tests passed. Initial V2 build typo and first
verification parser error (test exit file mistaken as trajectory)
preserved; these are not physics failures. Original source still has
one deprecation warning. All data retained, no existing backup deletion.

Raw cargo logs preserve trailing blank lines; scoped git diff --check excludes only the three raw test transcripts.
