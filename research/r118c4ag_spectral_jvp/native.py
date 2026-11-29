"""Isolated same-source native build, hybrid Jacobian used inside actual Newton loop."""
from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;E=D.parent/'r118c4n_dg_jvp';F=E.parent/'r118c4f_external_stress';Y=D.parent/'r118c4af_adaptive_tilt';H=Path.home()/'r118c4ag_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 bid=json.loads((E/'BUILD_ID.json').read_text());arc=F/'NATIVE_SHADOW_SOURCE.tar.gz';assert sha(arc)==bid['prior_archive'];assert not H.exists();H.mkdir()
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
   p=H/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 for f,v in bid['changes'].items():
  src=E/v['file'];assert sha(src)==v['sha'];dst=H/f;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
 b=json.loads((Y/'BUILD.json').read_text())
 for f in b['sources']:assert sha(Y/f)==b['sources'][f]
 for f,dest in [('instrumented.rs','bridge/src/main.rs'),('instrumented_dg.rs','bridge/src/dg.rs'),('directed.rs','bridge/src/directed.rs')]:
  shutil.copy2(Y/f,D/f);shutil.copy2(D/f,H/dest)
 for f,dest in [('instrumented_driver.rs','rust/rei_microphysics/src/axbi_covariant_driver.rs'),('instrumented_transport.rs','rust/rei_microphysics/src/axbi_covariant_transport.rs')]:
  shutil.copy2(D/f,H/dest)
 shutil.copy2(Y/'VIGILODE_LICENSE.txt',D/'VIGILODE_LICENSE.txt')
 ff=H/'rust/rei_microphysics/src/spectral_ff.rs';(D/'spectral_ff_original.rs').write_bytes(ff.read_bytes());ff.write_text(ff.read_text()+(D/'spectral_capture.inc').read_text());(D/'spectral_ff_instrumented.rs').write_bytes(ff.read_bytes())
 env=os.environ.copy();env.update(CARGO_BUILD_JOBS='3',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4N_CAPTURE='1',R118C4M_TRACE='1',C4Z_STABLE_WORK='1')
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge']
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=420).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=E.parent/'r118c4m_coupled_stage/base.cfg';rows=[]
 for case in ['capture']:
  out=H/case;cmd2=[str(exe),str(cfg),str(out),'1024','129','4','4','19.99995','on','fine','mean','0','0'];st=time.monotonic();e=env.copy()
  e['C4AC_HYBRID']='1'
  e.update(C4AD_FACTORED='1',C4AE_FUSED='1')
  if case=='capture':e.update(C4AF_EVENT_ONLY='1',R118C4K_MOVING='1',C4AD_CUT='1',C4AE_COMMON='1',C4AF_ADAPTIVE='1',C4AG_SPEC='1',C4AG_TILT='1')
  with (D/(case+'_NATIVE.log')).open('w') as f:rc=sp.run(cmd2,env=e,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
  files={}
  for f in sorted(out.glob('*')):
   if f.is_file():shutil.copy2(f,D/(case+'_'+f.name));files[f.name]=sha(f)
  r=dict(case=case,exit=rc,seconds=time.monotonic()-st,files=files,cmd=cmd2);rows.append(r);print(r,flush=True)
  assert rc==0 and len(files)==6,r
 (D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 data=dict(archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),sources={f:sha(D/f) for f in [*b['sources'],'instrumented_transport.rs']},binary_sha=sha(exe),rows=rows,build=cmd,stable_work=True,cfg_sha=sha(cfg),spectral_sha=sha(D/'spectral_ff_instrumented.rs'),spectral_original_sha=sha(D/'spectral_ff_original.rs'))
 (D/'BUILD.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
