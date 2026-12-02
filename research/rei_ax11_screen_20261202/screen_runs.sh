#!/usr/bin/env bash
set -euo pipefail
bin=$1
out=$2
source_dir=research/rei_receiver_cells_20261202
mkdir -p "$out"
for factor in 0 1 -1 0.5 -0.5 0.25 -0.25 0.125 -0.125; do
 "$bin" PLUS paired "$source_dir/PLUS_C1024_T8192_A1_G3_P1.csv" 32 128 "$factor" 1 1e-11 > "$out/f$factor.csv"
done
"$bin" PLUS paired "$source_dir/PLUS_C1024_T8192_A1_G3_P1.csv" 64 128 1 2 1e-12 > "$out/ref64.csv"
"$bin" PLUS paired "$source_dir/PLUS_C1024_T8192_A1_G3_P1.csv" 32 128 1 2 1e-12 > "$out/ref32.csv"
"$bin" ZERO paired "$source_dir/ZERO_C1024_T8192_A1_G3_P1.csv" 32 128 1 1 1e-11 > "$out/native_zero.csv"
