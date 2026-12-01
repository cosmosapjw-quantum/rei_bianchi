# Standalone Rust use
From repository/archive root (Rust/Cargo installed):
  cargo test --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml
  cargo test --offline --locked --release --no-fail-fast --manifest-path rust/rei_microphysics/Cargo.toml
  cargo run --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --example history -- ZERO 2048 8 32 8192 1 2
  cargo run --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --example cohort -- ZERO 128 8 32 8192 2 1e-8
  cargo run --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --example cohort -- PLUS 128 8 32 8192 2 1e-8
  cargo run --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --example audit -- research/rei_rust_integrated_20261202/ZERO_COHORT_B128_M8_S32_T8192_A2_E8.csv

stdout CSV, stderr progress. Case ZERO/PLUS/MINUS/HALF/SAMEH. Fixed
q modes P0 point, P1 source hats, P2 tapered hats. Cohort args
BINS NMU NS STEPS NSLAB TOL. Old initial fixed-q CSVs without P suffix
were P0. Source V2 changed fresh-stock accounting (no clamp) but not
physical equations; first checkpoint preserves exact earlier source.
Raw receipts and RESULT.json carry hashes. Optional Python 3 +
NumPy/SciPy postprocessing: python3 research/rei_rust_integrated_20261202/verify.py.
Python not needed for simulation or Rust tests. Local rei_microphysics
path dependency and original include fixtures are bundled; no donor
repository, registry download, Python runtime, or C++ tool needed.
The archive is a scoped source/evidence bundle, not whole REI history.
