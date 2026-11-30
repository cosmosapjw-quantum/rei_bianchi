"""Source-bound isolated diagnostic build; never writes to production source or binary."""
from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,time
D=Path(__file__).resolve().parent;P=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');H=Path.home();TMP=H/'r118c4ao_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 assert not TMP.exists();TMP.mkdir();src=TMP/'source';shutil.copytree(P/'source',src)
 m=json.loads((P/'SOURCE_BINDING.json').read_text())['files'];checked={}
 for f,v in m.items():
  if (src/f).is_file():
   assert sha(src/f)==v['sha256'],f;checked[f]=v['sha256']
 assert len(checked)>25
 r=src/'rust/rei_microphysics';f=r/'src/axbi_driver.rs';orig=f.read_bytes();assert sha(f)==m['rust/rei_microphysics/src/axbi_driver.rs']['sha256']
 backup=r/'src/axbi_driver_original.txt';backup.write_bytes(orig);s=orig.decode();assert s.count('include_str!("axbi_driver.rs")')==1
 f.write_text(s.replace('include_str!("axbi_driver.rs")','include_str!("axbi_driver_original.txt")')+(D/'stage_probe.inc').read_text())
 example=r/'examples/c4ao_stage_probe.rs';shutil.copy2(D/'stage_probe.rs',example);env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','AX11_CACHE':'1','AX11_LAZY':'1'}
 cmd=['cargo','build','--release','--offline','--example','c4ao_stage_probe']
 with (D/'BUILD.log').open('w') as log:rc=sp.run(cmd,cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
 if rc:raise RuntimeError(('diagnostic build',rc))
 binary=TMP/'target/release/examples/c4ao_stage_probe';Y=D.parent/'r118c4an_native_event';rows=[]
 for case in ['ZERO','PLUS']:
  args=[str(binary),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case]
  dest=D/(case+'_STAGES.csv')
  with dest.open('w') as out,(D/(case+'_PROBE.log')).open('w') as log:rc=sp.run(args,env=env,stdout=out,stderr=log,timeout=60).returncode
  rows.append(dict(case=case,exit=rc,command=args,sha=sha(dest)));assert rc==0
 j=dict(scope='isolated copied exact native T2 source, extra diagnostic method and example; original source identity string preserved for checkpoint checks; original production untouched; 32 accepted macro steps per arm',source_files_checked=len(checked),source_binding_sha=sha(P/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(orig).hexdigest(),diagnostic_driver_sha=sha(f),example_sha=sha(example),binary_sha=sha(binary),build_log_sha=sha(D/'BUILD.log'),rust_version=sp.check_output(['rustc','--version'],text=True).strip(),rows=rows)
 (D/'DIAGNOSTIC.json').write_text(json.dumps(j,indent=2)+'\n');print(j,flush=True)
if __name__=='__main__':main()
