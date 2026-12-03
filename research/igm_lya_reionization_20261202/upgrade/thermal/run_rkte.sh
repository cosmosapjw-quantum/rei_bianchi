#!/usr/bin/env bash
# Conditional H-only bolometric free-free replacement. He retains native coefficients.
set -euo pipefail
native=$(realpath "${1:?completed run_native.sh output}")
run=$(realpath -m "${2:?new directory for RKTE runs}")
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$run"
(cd "$native" && tar --exclude=target -cf - configs docs research rust) | tar -C "$run" -xf -
cd "$run"
cp "$here/rkte_gaunt_table.rs.inc" rust/rei_microphysics/src/
python3 - <<'PY'
from pathlib import Path
p=Path('rust/rei_microphysics/src/igm_thermal.rs')
s=p.read_text()
a=s.index('    out.freefree_thermal_sink_erg_cm3_s = mul(&[')
b=s.index('    let forward:',a)
rep="""    // H II uses the RKTE/van Hoof bolometric Z=1 Gaunt integral.
    // The temperature-domain test is part of the native rates above.
    const G_H: [f64;1025] = include!("rkte_gaunt_table.rs.inc");
    let log_index = 1024.0 * t.log10() / 6.0;
    let i = (log_index.floor() as usize).min(G_H.len()-2);
    let g_h = G_H[i] + (log_index-i as f64)*(G_H[i+1]-G_H[i]);
    let h_ff = mul(&[ne, ions[0], 1.43e-27, t.sqrt(), g_h])?;
    let he_ff = mul(&[ne, ions[1]+4.0*ions[2], rates.freefree_erg_cm3_s])?;
    out.freefree_thermal_sink_erg_cm3_s = h_ff + he_ff;
"""
p.write_text(s[:a]+rep+s[b:])
PY
cargo build --release --offline --locked --manifest-path rust/rei_integrated/Cargo.toml --example ax12
pids=()
for n in 256 512; do
 for v in BASE FESC_025; do
  rust/rei_integrated/target/release/examples/ax12 ZERO "$n" "$((16*n))" 1 3 8 1 "$v" > "$v-$n.csv" 2> "$v-$n.log" &
  pids+=($!)
 done
done
for p in "${pids[@]}"; do wait "$p"; done
