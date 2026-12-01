from pathlib import Path
import shutil,hashlib,json,subprocess as sp,os
Q=Path(__file__).resolve().parent; SRC=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1')
D=Path.home()/'rei_independent_20261201_packet_tight'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
b=json.loads((SRC/'SOURCE_BINDING.json').read_text());assert len(b['files'])==126
D.mkdir(exist_ok=True)
for p,r in b['files'].items():
 f=SRC/'source'/p;assert sha(f)==r['sha256'],p
 t=D/'source'/p;t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,t)
s=D/'source/rust/rei_microphysics/src/axbi_driver.rs';original=s.read_bytes();(s.parent/'axbi_driver_original.txt').write_bytes(original)
parent=Q.parent/'r118c4ba_mixed_controller'/'mixed.inc';v=parent.read_text()
old='source:self.av_source(sub)?,packets'
assert v.count(old)==1;v=v.replace(old,'source:if sub==0{self.independent_projected_source()?}else{self.av_source(sub)?},packets')
old='let to=(initial.a*(initial.next_dln_a*65536.).exp()).min(1./(1.+self.config.end_zbar));'
assert v.count(old)==1;v=v.replace(old,'let to=0.1517_f64;assert!(initial.a==0.1506&&to>initial.a);')
assert v.count('if norm <= 1e-11 {')==1;v=v.replace('if norm <= 1e-11 {','if norm <= 1e-13 {')
extra=(Q/'packet_source.rs').read_text()
s.write_bytes(original.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+b'\n'+v.encode()+b'\n'+extra.encode())
crate=s.parent.parent;shutil.copy2(Q/'packet_probe.rs',crate/'examples/rei_independent_packet.rs')
with (Q/'PACKET_TIGHT_BUILD.log').open('w') as f:
 r=sp.run(['cargo','build','--release','--offline','--example','rei_independent_packet'],cwd=crate,env=os.environ|{'CARGO_TARGET_DIR':str(D/'target'),'CARGO_NET_OFFLINE':'true'},stdout=f,stderr=sp.STDOUT)
r.check_returncode()
exe=D/'target/release/examples/rei_independent_packet'
(Q/'PACKET_TIGHT_BUILD.json').write_text(json.dumps(dict(original_manifest_sha=sha(SRC/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(original).hexdigest(),parent_path=str(parent.relative_to(Q.parent)),parent_sha=sha(parent),extension_sha=sha(Q/'packet_source.rs'),probe_sha=sha(Q/'packet_probe.rs'),patched_sha=sha(s),exe_sha=sha(exe),command='cargo build --release --offline --example rei_independent_packet'),indent=2))
print('PACKET BUILD PASS',sha(exe))
