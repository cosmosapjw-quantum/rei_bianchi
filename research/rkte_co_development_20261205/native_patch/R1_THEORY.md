# REI.R1 numerical and receiver analysis

## R1 · Original AX and REI.R1 scope

Read the Dec 5 coordinated native PLAN-NEXT, dossier XV and node REI.R1 at 970342f24e806ceb277f1ef358af041519f350f8. The publication tree is 0fbf72b0accc513b4863496e03662475c4302678 and its native solver is 50fa4aeeb506692ce072573abf54fd3b28141fc1. Their native crate sources equal the planning branch. Git hashes bind source, not numerical success. Target native threshold and Compton integration; AX remains at 10 of 17 accepted. Additional independent question: what receiver errors can remain when a positive spectral remap conserves number and energy?

## R2 · Map the donor terms to native energy per H

The native unknowns are three species fractions and gas energy in eV per H. The provider's Compton exchange is erg cm^-3 s^-1. Divide by proper H density for the AB history, multiply by dt/ev_erg for an energy increment. Geometry enters through the native directional optical slabs and proper interval. The VigilODE 27840896398b03efe64ba6f3da196741b3421047 contribution is pivoted LU and normalized residual in rei_vigilode.patch. The newer VigilODE frontend Auto methodology motivates an optional defect-based split/full policy. SymBoltz (arXiv:2509.24740, §2.2) motivates keeping the supplied equations; its FLRW optical history is a separate model.

## R3 · Define the bandwise receiver problem

Fix one ray and its old-time energy map E=d0 q, d0>0. Positive photon counting measures μ,ν on a finite cell are partitioned into the native threshold intervals. Require equal mass N_I and first energy moment U_I in every occupied band. Endpoint ownership follows the code's left-closed right-open bands; diagnose the uppermost endpoint separately. R(E) is the per-photon receiver kernel on each closed one-sided piece, C² there, with K_I=sup|R''|. ΔΓ=∫R d(μ−ν). Keep the physical normalization outside R consistent on both sides. The theorem also applies to one-sided limits at jumps with the chosen assignment.

## R4 · Compare representations at an ionization edge

Across a jump, pooled number and energy give no bound tending quadratically to zero with cell width. Put μ=(δ_{b−ε}+δ_{b+ε})/2 and ν=δ_b, set R=1[E≥b]. Then (N,U)=(1,b) for both; receiver difference is −1/2 for every ε>0. A separate affine approximation within each edge-resolved interval restores first-order cancellation locally. This distinguishes spectral remap choice from temporal method switching.

## R5 · Derive the conditional receiver bound

For each nonempty band let m=U/N and V_μ=∫(E−m)²dμ, V_ν defined likewise. Taylor's integral remainder yields |R(E)−R(m)−R'(m)(E−m)|≤K(E−m)²/2. The constant and linear integrals cancel exactly for μ−ν. Hence |ΔΓ|≤Σ_I K_I(V_μ,I+V_ν,I)/2. If the common support lies in [l,h], integrating (E−l)(h−E)≥0 gives V≤N(h−m)(m−l). This gives the computable upper bound Σ_I K_I N_I(h_I−m_I)(m_I−l_I). In q coordinates the curvature gains d0², exactly matching the energy variance scaling.

## R6 · Check the inequality independently and sharply

Take μ=(δ₁+δ₃)/2, ν=δ₂, R=E². Rational arithmetic gives N=1,m=2,V_μ=1,V_ν=0. Receiver difference 1 equals K(V_μ+V_ν)/2. For affine R the difference vanishes exactly. Scaling E↦sE and R↦R(E/s) yields inverse-square curvature and square variance, leaving the receiver bound invariant. Bernstein-type moment inequality here follows directly from a nonnegative polynomial; no smoothness across thresholds is assumed.

## R7 · Derive the temporal discrimination test

The linear extrapolant through previous accepted start rates c_{n-1},c_n evaluated at midpoint gives c*=c_n+h_n(c_n−c_{n-1})/(2h_{n-1}). For smooth c the extrapolation error is bounded by (h_n/2)(h_n/2+h_{n-1}) sup|c''|/2. A restart with no valid history uses the archive's one-sample starter. To test an IMEX candidate x*, substitute native Compton evaluated at its actual midpoint. The thermal full-midpoint defect in eV/H is h(c*−c_mid)/ev_erg. Other residual entries use identical physics. A small normalized residual certifies this discrete equation defect only, with no inferred global state/observable bound absent stability. Reject a bad trial from immutable old state and solve the full native midpoint equations.

## R8 · Set the uptake and science decision

Adopt threshold mode 8 and original fixed IMEX as explicit numerical options subject to exact smoke and native regressions. Default receiver mode 1 remains its previous operator. The optional adaptive split/implicit path uses only local defect/solver failure for the decision and never selects spectral physics by epoch. The thermal output hook is deferred as a separate diagnostic, and H II Gaunt replacement stays a distinct opt-in research closure, since it changes the physical RHS. The receiver bound is a derived conditional estimate; the project has supplied neither a certified supremum for every Verner band/angle nor a coupled evolution stability constant.

## R9 · Bind AX signed clocks and implementation checks

Compute D_hi(a,t)=y_PLUS−y_ZERO on original monotone PCHIP clocks using the pinned 611 target samples separately on each clock. Compute mask |D_hi|≥floor(field,clock); equality at relative error 0.1 fails. Use seven native coordinates, native positivity, strictly increasing clocks, photon/thermal ledger checks and maxRoot. Audit the archived full grid against raw histories if available. Fresh matched cases use the same native driver and finer reference; single isotropic smoke is only replay. Compare mode-1 output before/after, mode-8 endpoint/fallback behavior, gated IMEX/midpoint on unchanged radiation model. Store raw inputs, environment, hashes, actual exits, tolerances and tests.

## R10 · Freeze the theory and coding boundary

R1–R10 establish an independent edgewise rate-error theorem, the native numerical contract and an actual local decision observable for Compton splitting. Original AX admission, independent geometry coverage and a coupled stiff-error certificate remain owner obligations. Next execute the pinned publication smoke in a fresh directory, separately land the threshold patch and the licensed IMEX patch, optionally integrate guarded implicit retry, then measure componentwise signed responses from matched trajectories with source-specific floors. Use bounded run receipts; preserve cold-start and archive identities.
