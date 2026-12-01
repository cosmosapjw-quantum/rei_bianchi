# REI receiver-cells reproducibility

All commands from repo root. Standalone Rust requires the two local crates and the tracked fixtures used by include_str. No network, Python or donor repo required for execution. Python final_audit.py and compare.py optionally use numpy/scipy for readback.

export CARGO_TARGET_DIR=/tmp/rei_receiver_target
cargo test --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --lib --tests --no-fail-fast
cargo test --offline --locked --release --manifest-path rust/rei_microphysics/Cargo.toml --lib --tests --no-fail-fast
cargo build --offline --locked --release --manifest-path rust/rei_integrated/Cargo.toml --examples
Q=research/rei_receiver_cells_20261202
B=$CARGO_TARGET_DIR/release/examples

Representative commands (ZERO or PLUS):
$B/receiver_cells ZERO 512 8192 1 3 8 1
$B/receiver_cells ZERO 512 8192 1 3 8 7
$B/future_window ZERO 64 2 0 1e-8
$B/future_window ZERO 64 2 1 1e-8
$B/future_window ZERO 64 2 2 1e-8
$B/future_window ZERO full 8192 1 0.008 1e-8 $Q/ZERO_C1024_T8192_A1_G3_P1.csv
$B/future_window ZERO adjoint
$B/atomic_feedback ZERO audit $Q/ZERO_C1024_T8192_A1_G3_P1.csv 8 64
$B/atomic_feedback ZERO tracer research/r118c4bd_two_lane_20261202/window_fine_ZERO/w128_s1_c0.csv 2 32
$B/atomic_feedback ZERO rct $Q/ZERO_C1024_T8192_A1_G3_P1.csv
$B/future_window ZERO ground 128 1 32
$B/future_window ZERO ff 64 1024 131072
$B/future_window ZERO combined 128 1 32 512 65536
$B/optical_screen PLUS visibility $Q/PLUS_C1024_T8192_A1_G3_P1.csv 64
$B/optical_screen PLUS polarized $Q/PLUS_C1024_T8192_A1_G3_P1.csv 64 1

Use filenames and parameter grids in REPORT.md and actual CSVs for all variants. Original ground-only CSV was generated before combined output schema added seven zero FF columns; first 23 numeric columns and solver semantics unchanged. Mode names: P1 persistent, F2 fixed, AL4 aligned persistent, J6 joint, J7 joint+aligned. Mode omitted / base files = 0. 4096/8192 here count base time steps; aligned clock adds actual evaluation points. Full source/atomic data and native old window inputs are included in source-full backup. Keep baseline original AX11 status.
