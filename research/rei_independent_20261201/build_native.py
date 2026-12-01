from pathlib import Path
import shutil,hashlib,json,subprocess as sp,os
Q=Path(__file__).resolve().parent; SRC=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1')
D=Path.home()/'rei_independent_20261201_native'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
b=json.loads((SRC/'SOURCE_BINDING.json').read_text()); assert len(b['files'])==126
D.mkdir(exist_ok=True)
for p,r in b['files'].items():
 f=SRC/'source'/p;assert sha(f)==r['sha256'],p
 t=D/'source'/p;t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,t)
s=D/'source/rust/rei_microphysics/src/axbi_driver.rs'
original=s.read_bytes();(s.parent/'axbi_driver_original.txt').write_bytes(original)
assert original.count(b'include_str!("axbi_driver.rs")')==1
s.write_bytes(original.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+b'\n'+(Q/'native_extension.rs').read_bytes())
crate=s.parent.parent
shutil.copy2(Q/'native_probe.rs',crate/'examples/rei_independent.rs')
env=os.environ.copy();env.update(CARGO_TARGET_DIR=str(D/'target'),CARGO_NET_OFFLINE='true')
with (Q/'NATIVE_BUILD.log').open('w') as f:
 r=sp.run(['cargo','build','--release','--offline','--example','rei_independent'],cwd=crate,env=env,stdout=f,stderr=sp.STDOUT)
r.check_returncode()
exe=D/'target/release/examples/rei_independent'
(Q/'NATIVE_BUILD.json').write_text(json.dumps(dict(original_manifest_sha=sha(SRC/'SOURCE_BINDING.json'),original_file_count=len(b['files']),original_driver_sha=hashlib.sha256(original).hexdigest(),extension_sha=sha(Q/'native_extension.rs'),probe_sha=sha(Q/'native_probe.rs'),patched_sha=sha(s),exe_sha=sha(exe),command='cargo build --release --offline --example rei_independent',rustc=sp.check_output(['rustc','--version'],text=True).strip()),indent=2))
print('BUILD PASS',sha(exe),flush=True)
