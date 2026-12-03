#!/usr/bin/env bash
set -euo pipefail
repo=$(realpath "${1:?rei_bianchi checkout}")
run=$(realpath -m "${2:?new output path}")
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$run"
recipe=${3:-"$here/../../ax12/reproduce.sh"}
sed '/^cargo build/,$d' "$recipe" > "$run/setup.sh"
bash "$run/setup.sh" "$repo" "$run"
cd "$run"
python3 - "$here" <<'PY'
import sys
from pathlib import Path
p=Path("rust/rei_integrated/src/evolution.rs")
s=p.read_text()
needle="        let mut l = old.l;"
assert s.count(needle)==1
p.write_text(s.replace(needle, (Path(sys.argv[1])/"thermal_hook.rs.inc").read_text()+needle))
PY
cargo build --release --offline --locked --manifest-path rust/rei_integrated/Cargo.toml --example ax12
pids=()
for cells in 256 512;do
 for v in BASE FESC_025 TGAS20K;do
  rust/rei_integrated/target/release/examples/ax12 ZERO "$cells" "$((16*cells))" 1 3 8 1 "$v" > "$v-$cells.csv" 2> "$v-$cells.log" &
  pids+=($!)
 done
done
for p in "${pids[@]}";do wait "$p";done
