# Reproduce on the research branch

From the repository root using Rust and Python with numpy and scipy. The gas runs are single-threaded per case. The twelve trajectories used in the crossed comparison include six frozen source histories and six newly evolved histories. Raw new CSVs are supplied compressed. No donor repositories, credentials or network are needed after copying the source package and installing dependencies.

```sh
set -eu
D=research/rei_ax11_screen_20261202
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo build --offline --release --locked --manifest-path rust/rei_integrated/Cargo.toml --example receiver_cells --example receiver_clock --example optical_screen
cargo test --release --offline --locked --manifest-path rust/rei_integrated/Cargo.toml --lib --tests
B="$CARGO_TARGET_DIR/release/examples"
python3 "$D/clock.py"
for case in ZERO PLUS; do
  "$B/receiver_cells" "$case" 1024 16384 1 3 8 1 > "$CARGO_TARGET_DIR/hh_$case.csv"
  "$B/receiver_cells" "$case" 1024 12288 1 3 8 1 > "$CARGO_TARGET_DIR/uniform_$case.csv"
  "$B/receiver_clock" "$case" 1024 "$D/pilot_clock.txt" > "$CARGO_TARGET_DIR/pilot_$case.csv"
  for mode in hh uniform pilot; do
    gzip -cd "$D/histories/${mode}_$case.csv.gz" | cmp - "$CARGO_TARGET_DIR/${mode}_$case.csv"
  done
done
python3 "$D/crossed.py"
bash "$D/screen_runs.sh" "$B/optical_screen" "$D/screens"
python3 "$D/screen_audit.py"
"$B/optical_screen" PLUS paired "$CARGO_TARGET_DIR/hh_PLUS.csv" 64 256 1 2 1e-12 > "$D/fine_history_screen.csv"
python3 "$D/history_screen.py"
```

The byte comparisons are same-platform replay controls. On another platform compare the scientific tolerances, fine trajectory, all signed coordinates and the source/thermal ledgers. The PCHIP signed-field file is gzip-compressed with a fixed timestamp. Evolution employs the native Case-A H/He rate library and conserved-q channels, single model for all clock shapes. The screen is a homogeneous LRS intensity/polarization experiment on supplied gas history. It provides an exact numerical angular path for its discrete frozen generator and a distinct tangent hierarchy. Prior snapshots and the original AX11 physical family/thresholds retain their scope.
