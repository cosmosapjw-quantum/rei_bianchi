# Signed mixed resolution and screen implementation

## C1

Exact original stock, provider and H/He gas in receiver_cells::run_mode CASE nc nt 1 3 8 1. Baseline file hashes for all six trajectories were recomputed from bytes and verified against CELL_RESULTS.json. Each has its initial knot plus nt frames. Fixed-a and fixed-t response floors read from THREE_LEVEL.json (fractions 1e-7, electron fraction 1.243904055128545e-7 and temperature 0.01 K at fixed a). Per coordinate and field use the *finer* reference and the original strict 10% criterion. Screen comparison shares proper time, opacity and physical-angle receiver. Absolute polarization versus sign-scaled tangent residuals and quadrature/time refinement have separate columns.

## C2

Each rho(a), T(a), gamma and gas state is evolved by rust/rei_integrated/src/receiver_cells.rs::CellState::advance_peer. run_mode builds its time grid, calls the native microphysics, and enforces cumulative N, gas-plus-radiation U and photon U ledgers on every transition. Mode 1 preserves unchanged quadrature labels. Coordinate samples, zero/plus gas abundances and temperature in kelvins live in those CSVs. Use HII=xHII, HI=1-HII, HeI=1-HeII-HeIII, xe=xe (electrons per hydrogen); the evaluation coordinates are loaded from THREE_LEVEL.npz. The screen starts from two unit screen eigenvalues, not the gas fractions; atomic_feedback::parse checks its input proper-time history against the model. optical_screen::gain uses physical solid-angle measure and conserved-ray coordinates. Eulerian tangent uses the physical I2 and spin-Q receiver without that discrete gain.

## C3

For each coordinate g, form each PLUS or ZERO value by independent shape-preserving PCHIP on native knots (coordinates must lie inside both domains). Form signed D after interpolation and save every per-coordinate signed error for independent masks. For cross effects estimate M=(D_hh-D_hl)-(D_lh-D_ll) in native receiver units. Report relative M on the fine active mask, and split temporal, spectral, diagonal failures on the same mask. Cancellation is possible and a diagonal pass cannot certify either component. Error budgets include finite cell/time and their interaction, interpolation and roundoff; source substeps, angular mesh and atomic model are fixed.

## C4

Two independent cases run in parallel on the 24-thread workstation; each is serial in proper time. One missing corner consists of 2 x 16384 native accepted transitions from a0 to a1. Preserve raw trajectories losslessly compressed, exit, elapsed wall, resource and ledger diagnostics. Screen paired angle and tangent evolutions consume a prescribed history only after a valid source file exists. Reuse original three corners by verified hash. The new full response must be tested before interpreting the mixed term. No global source/atomic or physical tilt campaign in this node.

## C5

Added receiver_cells::evolve_on_clock and receiver_clock without changing the native radiation/gas update. The offline pilot uses only the 512-cell fixed-a signed discrepancies between 8192 and 16384 steps. Divide by max(|pilot fine signed value|, original floor), choose the 4096 largest of the 8192 interval-midpoint scores, and bisect them. This fixed-budget shared schedule is a proposed numerical remedy; 1024-cell high-high reference and fixed-t results are held out. A uniform 12288-interval control uses equal step count. For the screen the Rust paired mode uses a two-by-two exponential of the actual discretized full gain and a separate two-mode hierarchy; adaptive step doubling controls coefficient variation while the full and tangent states remain distinct. Optical depth is dimensionless, geometry and opacity supplied at native proper times. Energy conservation remains bounded by the native strict 1e-12 criterion.

## C6

Built and tested the actual Rust crate offline, release, locked. cargo test --release --locked --offline --manifest-path rust/rei_integrated/Cargo.toml --lib --tests --no-fail-fast. New tests include vacuum, stiff optical depth 1000 with strict conservation, native full-gain Taylor comparison, sign/normalization and variable-coefficient time control. The invalid one-point clock CLI exited with its explicit domain error; changed Rust files passed rustfmt --check. The twelve complete screen runs exited zero before their receiver audit. Software: rustc 1.99.0 (b940084d7), Linux 7.0.0-43-generic, numpy 2.4.2/scipy 1.17.0. Prior microphysics deprecation warning remains visible in the build log.

## C7

Twelve screen runs completed, including the true ZERO background and a separate zero shear-factor control on the PLUS opacity. All screen eigencomponents stayed positive and every frozen collision energy check passed the original 1e-12 relative tolerance. Full/hierarchy I2 at the unscaled PLUS endpoint: -0.0457827294990/-0.0459752475161. Qspin2: 6.30900404946e-5/6.32672530491e-5. The centered derivative discrepancies with signed factors ±1, ±1/2, ±1/4, ±1/8 decrease by four each halving for both receivers; SCREEN.json contains the actual orders and the old native full-angle comparison. This compares matched prescribed histories at finite amplitude and recovers the linear response as the amplitude decreases. The ambient-frame metric specialization, homogeneous non-tilted LRS and prescribed opacity restrict this result.
