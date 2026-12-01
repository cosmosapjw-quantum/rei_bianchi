# Independent REI research routes, 2026-12-02

Scope: existing AXBI conditional scenario, a=1/21..0.2, identical approximate
initial H/He fractions and temperature, MD14 Z002 fesc=.2 BB50K source
13.6..100 eV, primary-only Case-A, clumping 1. Physical densities and source
normalization unchanged. cgs proper density, seconds, eV/H and erg explicitly
converted at the existing provider. Metric (-,+,+,+). Not a primordial
recombination initial condition and not total CMB optical depth.

## T1/C1: invariant-coordinate characteristic transport
Metric ds²=-c²dt²+a²exp(-2b)(dx²+dy²)+a²exp(4b)dz².
Conserved covariant spatial momentum gives
D(a,mu)=a_ref/a sqrt(exp(2b)(1-mu²)+exp(-4b)mu²),
E=qD. Local mu_phys²=exp(-4b)mu²/r². Hence dE/dt =
-E[H+s(3mu_phys²-1)], s=db/dt; angular map Jacobian r^-3.
Positive half-range quadrature for reflection-even radiation. The density-fixed
background uses H=hypot(H_FLRW,s), s=s_ref(a_ref/a)^3. SAMEH is a counterfactual,
not a physical Einstein solution. For each small subinterval interpolate D
with endpoint derivatives by cubic Hermite; locate threshold events by
bisection. Use linear segment energy and midpoint opacity. This avoids repeated
frequency remaps but is not exact continuum radiative transfer.
For frozen opacity and continuous source, solve N'=J-kN analytically.
N_end=N0 exp(-tau)+S p1, <N>=N0 p1+S p2, <sN>=N0 m1+S m2,
p1=(1-exp(-tau))/tau, p2=(1-p1)/tau, m1=(p1-exp(-tau))/tau,
m2=(1/2-m1)/tau. Small tau series and tau=0 limits used.
For absorber k, tau_k=c*n_k*sigma_k*dt; events=tau_k <N>,
heat=tau_k[(E0-chi_k)<N>+(E1-E0)<sN>].
Redshift work=(E0-E1)<N>. Use the physical binding chi distinct from
the fit thresholds 13.6,24.59,54.42. Different threshold classes are not
blended in an active segment. In exact arithmetic the photon ledger closes
including the threshold outflow E=13.6, and the gas receives the same events.
Wolfram symbolic integrals verified the expressions above. Independent
midpoint quadrature check and limits in physical.rs.

## T2/C2: positive emission projection
Fixed q midpoint nodes are an independent approximation. Three candidate
source quadratures: point weights; positive piecewise-linear source hats
integrated by GL3 within threshold class; same with edge taper.
Exponential tilt w_i exp(lambda(E_i/mean-1)) enforces total N and U per
class and ray. Feasible mean strictly inside positive support; reject otherwise.
The moment constraint does not imply receiver equality. Actual high-resolution
comparisons show nonconverged signed response. Taper changes shape, not physical
source normalization, and is not admitted as a solution.

## T3/C3: cohort and QF-QK-inspired positive reduced memory
Read NP5 run_rom.py (held-out fixed Galerkin isometry and receiver enrichment)
and run_source_memory.py (same-action stress, projected-vs-full receiver defect,
unequal-time memory); verified exact archive and entry hashes. Their quantum
operators are not appropriate REI collision operators. Re-derived classical
positive receiver and memory rather than importing a quantum Hamiltonian.
Each new cohort has q=E_cell/mean(D0,D1), continuous injection over its
emission subinterval; preserves actual cell mean and count. Require source
segment lies entirely in one threshold class. Retained cohorts propagate at
fixed q until positive compression. Split groups by ray, log-q bin, current
and next two threshold classes. Two-node Gaussian measure: normalized q in
[0,1], mean m, variance v, central third moment c3; diagonal entries m,
m+c3/v and off-diagonal sqrt(v) give Jacobi matrix; positive eigenweights
chosen from m. Verify m0..m3, support and actual cross-section/heat moments
at three receiver times. Recursive splitting otherwise. This is local,
not an all-future error bound; independently compressed +/- trajectories
can differ in threshold phase. Exact frozen scalar affine composition
keeps initial stock: N_final=A N_initial+B. Distinguish inherited and fresh
absorption without subtracting nearly equal large numbers. No full nonlinear
adjoint claim. Manufactured optical probe uses real source/opacities,
selects one dominant segment per step and is not a fixed physical ray history.
The actual full-history memory defect is tracked independently on each node.

## T4/C4: atomic source ownership and thermal integration
Call unchanged AxbiProvider/AtomicProvider, Grackle3.4.1 H/He literal rate
selection and native IgmGasState EOS. Implicit midpoint fractions and W
(eV/H), adiabatic split W~a^-2, root tolerance 1e-13. Every accepted step
checks N, photon energy, events and gas energy; cumulative original
source-scaled tolerances preserved. No claims of exact global integration.
Actual BASS_HE PR155 and WU088_HH PR199 handoff pins checked via REI
records; do not mix F05 OTS or F08 constant-H into AXBI Case-A.
Use pinned in-repo he_rct count provider and FF absorption on actual
history samples. Kf96 vs Gm25 RCT rates conflict by factor 17; energy
release is not thermal deposition without emitted spectrum. RCT, HH, CR
and secondary remain OFF in integrated history. CR donor handoff PR167
explicitly lacks named source spectrum; no fictitious injection.
FF diagnostic uses native van Hoof Gaunt table / Grackle normalization,
Planck bath, no photon feedback. Charge and thermal/binding/escape ledger
checked from actual native point RHS with photo forcing disabled, independent
of transport ledger. No new source-rate validity claim.

## T5/C5: RKTE angular nonidentifiability and geometry controls
Read RKTE bianchi_witness.cpp and moving_thomson.cpp and REC Rust donor
records. Port positive angular moment witness with actual REI metric and
native HeI cross section; initial f±=1±0.5 P4(mu). Integrals of P4, mu²P4
on [-1,1] vanish, mu^4 P4 integral=16/315. With chosen initial monoenergetic
q such that isotropic E(a=.1)=HeI threshold, finite b changes angular
membership. Split GL integral at exact angular threshold. Compare current
number-weighted absorption moment per normalized initial stock (not
absolute Gamma), and energy/stress moment contrasts. Dimensionless
absorption optical probe at beta=.05, material D=gamma(1-beta mu);
tau uses D, rest energy D*E. Lorentz inverse event four-momentum and
heat/binding partition verified. Not a coupled tilted Bianchi system.
Five physical/counterfactual geometry cases q=0,+.01,-.01,+.005,SAMEH.
No dynamical Einstein feedback, general Bianchi or physical tilt evolution.

Literature background only: Verner et al. 1996 astro-ph/9601009 (atomic fits);
Mellema et al. C2-Ray astro-ph/0508416 (photon-conserving time averaged transfer);
Abel, Norman & Madau astro-ph/9812151 (photon conserving transport);
Pawlik & Schaye 2011 multifrequency thermally coupled TRAPHIC. Grackle
provider source exact pin in igm_rates.rs. These papers do not establish
AXBI closure/accuracy. SciSpace/Exa/Parallel literature lookups and Wolfram
symbolic check used; no native independent subagent tools exposed.
