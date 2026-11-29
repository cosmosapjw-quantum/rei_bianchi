"""Isolated same-source native build, hybrid Jacobian used inside actual Newton loop."""
from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;E=D.parent/'r118c4n_dg_jvp';F=E.parent/'r118c4f_external_stress';Y=Path.home()/'worktrees/bass-r109-native-20261124/research/r118c4z_rate_live_line';H=Path.home()/'r118c4ac_native_shadow'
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
 s=(Y/'instrumented.rs').read_text();drv=(Y/'instrumented_driver.rs').read_text()
 a='impl ResidualContext {\n';assert drv.count(a)==1;drv=drv.replace(a,a+(D/'hybrid.inc').read_text())
 a='            let columns_context = context.clone();\n            let jac = jacobian_columns(';i=drv.index(a);j=drv.index('            let direction = solve4(jac, residual.map(|r| -r))?;',i);drv=drv[:i]+(D/'newton.inc').read_text()+drv[j:]
 for f,dest,content in [('instrumented.rs','bridge/src/main.rs',s),('instrumented_driver.rs','rust/rei_microphysics/src/axbi_covariant_driver.rs',drv),('instrumented_dg.rs','bridge/src/dg.rs',(Y/'instrumented_dg.rs').read_text()),('directed.rs','bridge/src/directed.rs',(Y/'directed.rs').read_text())]:
  (D/f).write_text(content);(H/dest).write_text(content)
 shutil.copy2(Y/'VIGILODE_LICENSE.txt',D/'VIGILODE_LICENSE.txt')
 env=os.environ.copy();env.update(CARGO_BUILD_JOBS='3',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4N_CAPTURE='1',R118C4M_TRACE='1',C4Z_STABLE_WORK='1')
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge']
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=420).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=E.parent/'r118c4m_coupled_stage/base.cfg';rows=[]
 for case in ['baseline','hybrid']:
  out=H/case;cmd2=[str(exe),str(cfg),str(out),'1024','129','4','4','19.99995','on','fine','mean','0','0'];st=time.monotonic();e=env.copy()
  if case=='hybrid':e['C4AC_HYBRID']='1'
  else:e.pop('C4AC_HYBRID',None)
  with (D/(case+'_NATIVE.log')).open('w') as f:rc=sp.run(cmd2,env=e,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
  files={}
  for f in sorted(out.glob('*')):
   if f.is_file():shutil.copy2(f,D/(case+'_'+f.name));files[f.name]=sha(f)
  r=dict(case=case,exit=rc,seconds=time.monotonic()-st,files=files,cmd=cmd2);rows.append(r);print(r,flush=True)
  assert rc==0 and len(files)==6,r
 (D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 data=dict(archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),sources={f:sha(D/f) for f in b['sources']},binary_sha=sha(exe),rows=rows,build=cmd,stable_work=True,cfg_sha=sha(cfg))
 (D/'BUILD.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
