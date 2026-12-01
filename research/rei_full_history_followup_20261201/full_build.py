from pathlib import Path
import hashlib,json,shutil,os,subprocess
Q=Path(__file__).resolve().parent;SRC=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');D=Path.home()/'rei_full_history_20261201_build'
old=Q.parent/'rei_independent_20261201';mix=Q.parent/'r118c4ba_mixed_controller'/'mixed.inc'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not D.exists();D.mkdir()
b=json.loads((SRC/'SOURCE_BINDING.json').read_text());assert len(b['files'])==126
for p,r in b['files'].items():
 f=SRC/'source'/p;assert sha(f)==r['sha256'],p
 t=D/'source'/p;t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,t)
s=D/'source/rust/rei_microphysics/src/axbi_driver.rs';original=s.read_bytes()
(s.parent/'axbi_driver_original.txt').write_bytes(original)
v=mix.read_text()
for a,b in [
 ('source:self.av_source(sub)?,packets','source:if sub==0{self.independent_projected_source()?}else{self.av_source(sub)?},packets'),
 ('if norm <= 1e-11 {','if norm <= 1e-13 {')]:
 assert v.count(a)==1;(v:=v.replace(a,b))
# no change to existing az_step, compression, or fitted chemical solve beyond prior tightened norm.
s.write_bytes(original.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+b'\n'+v.encode()+b'\n'+(old/'packet_source.rs').read_bytes()+b'\n'+(old/'native_extension.rs').read_bytes()+b'\n'+(Q/'full_extension.rs').read_bytes())
crate=s.parent.parent;shutil.copy2(Q/'full_probe.rs',crate/'examples/rei_full_history.rs')
cmd=['cargo','build','--release','--offline','--example','rei_full_history']
with (Q/'BUILD.log').open('w') as f:r=subprocess.run(cmd,cwd=crate,env=os.environ|{'CARGO_TARGET_DIR':str(D/'target'),'CARGO_NET_OFFLINE':'true'},stdout=f,stderr=subprocess.STDOUT)
exe=D/'target/release/examples/rei_full_history'
j=dict(exit=r.returncode,command=cmd,manifest_sha=sha(SRC/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(original).hexdigest(),mixed_sha=sha(mix),extension_sha=sha(Q/'full_extension.rs'),probe_sha=sha(Q/'full_probe.rs'),patched_sha=sha(s),native_extension_sha=sha(old/'native_extension.rs'),packet_source_sha=sha(old/'packet_source.rs'),exe_sha=sha(exe) if r.returncode==0 else None,rustc=subprocess.check_output(['rustc','--version'],text=True).strip())
(Q/'BUILD.json').write_text(json.dumps(j,indent=2)+'\n');print(j,flush=True);r.check_returncode()
