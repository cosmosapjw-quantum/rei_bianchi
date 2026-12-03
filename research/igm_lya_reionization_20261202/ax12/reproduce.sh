#!/usr/bin/env bash
set -eu
TOOLS_DIR=$(cd "$(dirname "$0")" && pwd)
REPO=${1:?path to rei_bianchi checkout}
RUN=${2:?empty or new directory}
REPO=$(realpath "$REPO")
REF=50fa4aeeb506692ce072573abf54fd3b28141fc1
mkdir -p "$RUN"
cd "$RUN"
python3 - "$REPO" "$REF" <<'PY'
import pathlib, re, subprocess, sys
repo,ref=sys.argv[1:]; root=pathlib.Path.cwd()
ls=subprocess.check_output(['git','-C',repo,'ls-tree','-r','--name-only',ref],text=True).splitlines()
paths=[n for n in ls if n.startswith(('rust/rei_microphysics/','rust/rei_integrated/'))]
def grab(p):
 dest=root/p
 dest.parent.mkdir(parents=True,exist_ok=True)
 dest.write_bytes(subprocess.check_output(['git','-C',repo,'show',ref+':'+p]))
for p in paths: grab(p)
grab("research/rei_receiver_cells_20261202/queries.csv")
for f in (root/'rust').rglob('*.rs'):
 for m in re.finditer(r'include_(?:str|bytes)!\(\s*"([^"]+)"', f.read_text()):
  dest=(f.parent/m[1]).resolve()
  if not dest.exists(): grab(str(dest.relative_to(root)))
def change(p,old,new):
 f=root/p; s=f.read_text(); assert s.count(old)==1,(p,old); f.write_text(s.replace(old,new))
change('rust/rei_integrated/src/transport.rs','pub source: AxbiSource,','pub source: AxbiSource,\n    pub initial_temperature_k: f64,')
change('rust/rei_integrated/src/transport.rs','            source,\n','            source,\n            initial_temperature_k: T0,\n')
change('rust/rei_integrated/src/evolution.rs','            T0,\n','            self.initial_temperature_k,\n')
f=root/'rust/rei_integrated/examples/receiver_cells.rs'
s=f.read_text().replace('a.len() != 7 && a.len() != 8','a.len() != 9').replace('[MODE]','MODE VARIANT').replace('a[2..].iter()','a[2..8].iter()').replace('let m = Model::new','let mut m = Model::new').replace('    run_mode(','''    match a[8].as_str() {
        "BASE" => {},
        "TGAS20K" => m.initial_temperature_k = 20.0,
        "FESC_025" => m.source = rei_microphysics::axbi_sources::AxbiSource::new(m.nh0, 0.25, 32, n[4]).map_err(|e| format!("{e:?}"))?,
        _ => return Err("unknown scenario".into()),
    };
    run_mode(''')
(root/'rust/rei_integrated/examples/ax12.rs').write_text(s)
PY
cargo build --manifest-path rust/rei_integrated/Cargo.toml --locked --offline --release --example ax12 > build.log 2>&1
python3 - <<'PY'
import concurrent.futures,subprocess,os
from pathlib import Path
def model(job):
 nc,nt,v,q=job; stem=f'{v}_{q}_{nc}_{nt}'
 with open(stem+'.csv','w') as out,open(stem+'.log','w') as log:
  rc=subprocess.run(['rust/rei_integrated/target/release/examples/ax12',q,str(nc),str(nt),'1','3','8','1',v],stdout=out,stderr=log).returncode
 Path(stem+'.exit').write_text(str(rc))
 return stem,rc
jobs=[(nc,nt,v,q) for nc,nt in ((128,2048),(256,4096),(512,8192)) for v in ('BASE','FESC_025','TGAS20K') for q in ('ZERO','PLUS')]
with concurrent.futures.ThreadPoolExecutor(6) as pool:
 for key,rc in pool.map(model,jobs): print(key,rc,flush=True)
PY
python3 "$TOOLS_DIR/reduce.py" 128 256 512
python3 "$TOOLS_DIR/check_signed.py"
python3 - <<'PY_EXPORT'
from pathlib import Path
import numpy as np
states = {}
for path in sorted(Path(".").glob("*_512_8192.csv")):
    data = np.genfromtxt(path, names=True, delimiter=",")
    states[path.stem.removesuffix("_512_8192")] = np.stack(
        [data[key] for key in ["a", "time_s", "xHII", "xHeII", "xHeIII", "xe", "T"]],axis=1)
np.savez_compressed("fine_states.npz", **states)
PY_EXPORT
