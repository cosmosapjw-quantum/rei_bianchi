"""Rebuild exact C4AH native overlay; isolated nonphoto dual opt-in, no production mutation."""
from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;R=D.parents[1];Y=D.parent/'r118c4ah_provider_chain';A=D.parent/'r118c4ag_spectral_jvp';E=D.parent/'r118c4n_dg_jvp';H=Path.home()/'r118c4ai_rei_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def main():
 arc=D.parent/'r118c4f_external_stress/NATIVE_SHADOW_SOURCE.tar.gz';bid=json.loads((E/'BUILD_ID.json').read_text());assert sha(arc)==bid['prior_archive'];assert not H.exists();H.mkdir()
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
   p=H/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 for f,v in bid['changes'].items():
  src=E/v['file'];assert sha(src)==v['sha'];dst=H/f;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
 ag=json.loads((A/'BUILD.json').read_text());ah=json.loads((Y/'BUILD.json').read_text())
 for f,dst in {'instrumented.rs':'bridge/src/main.rs','instrumented_dg.rs':'bridge/src/dg.rs','directed.rs':'bridge/src/directed.rs','instrumented_transport.rs':'rust/rei_microphysics/src/axbi_covariant_transport.rs'}.items():
  assert sha(A/f)==ag['sources'][f];shutil.copy2(A/f,H/dst)
 for f,dst in [('instrumented_driver.rs','rust/rei_microphysics/src/axbi_covariant_driver.rs'),('instrumented_spectral.rs','rust/rei_microphysics/src/spectral_ff.rs')]:
  assert sha(Y/f)==ah['sources'][f];shutil.copy2(Y/f,H/dst)
 driver=H/'rust/rei_microphysics/src/axbi_covariant_driver.rs';s=driver.read_text()
 # Hook only the existing hybrid Jacobian. Its accepted primal and photon Jacobian are untouched.
 a=s.index('                let cc=context.clone();\n                let nj=jacobian_columns',s.index('let jac = if std::env::var_os("C4AC_HYBRID")'))
 b=s.index('                let j=std::array::from_fn',a)
 old=s[a:b].replace('let nj=jacobian_columns','let fdj=jacobian_columns')
 new='''                let try_analytic=std::env::var_os("C4AI_ANALYTIC").is_some() || std::env::var_os("C4AI_COMPARE").is_some();
                let mut aj=None;
                if try_analytic && context.ff_balance_mode==3 {
                    let nh=context.n_h0_cm3/context.a.powi(3);let nhe=context.n_he0_cm3/context.a.powi(3);
                    if let Some(sp)=context.ff_spectrum.as_ref(){
                        if let Ok((g,j,margin))=sp.c4ai_nonphoto_jac(x,nh,nhe,dt,2.7255/context.a) {
                            let err0=(0..4).map(|k|(g[k]-ng[k]).abs()/(g[k].abs()+ng[k].abs()).max(1e-40)).fold(0.,f64::max);
                            eprintln!("C4AI_VALUE,{err0:.17e},{margin:.17e}");
                            if err0<5e-12{aj=Some(j);}
                        }
                    }
                    if aj.is_none(){eprintln!("C4AI_FALLBACK");}
                }
                let nj=if aj.is_some() && std::env::var_os("C4AI_ANALYTIC").is_some() && std::env::var_os("C4AI_COMPARE").is_none(){
                    eprintln!("C4AI_USED");aj.unwrap()
                }else{
'''+old+'''
                    if let Some(j)=aj{
                        let ja=std::array::from_fn(|i|std::array::from_fn(|k|j[i][k]-pj[i][k]));
                        let jf=std::array::from_fn(|i|std::array::from_fn(|k|fdj[i][k]-pj[i][k]));
                        let da=solve4(ja,residual.map(|r|-r))?;let df=solve4(jf,residual.map(|r|-r))?;
                        let mut line=format!("C4AI_COMPARE,{:.17e},{:.17e}",context.a,dt);
                        for v in x.into_iter().chain(residual).chain(ng).chain(j.into_iter().flatten()).chain(fdj.into_iter().flatten()).chain(da).chain(df){line.push_str(&format!(",{v:.17e}"));}
                        eprintln!("{line}");
                    }
                    fdj
                };
'''
 s=s[:a]+new+s[b:]
 # high-T controls at one actual captured state, actual source function and native dual
 key='  emit("C4AH_BASE",0,0.,self.c4ah_parts(u,dt)?);'
 assert s.count(key)==1
 insert='''
  if id==0 && std::env::var_os("C4AI_COMPARE").is_some(){
   for t in [3000.,5499.,5500.,5501.,9283.,9284.,9285.,20000.,80000.]{
    let mut z=[0.2,0.25,0.15,0.];let ne=nh*z[0]+nhe*(z[1]+2.*z[2]);
    z[3]=1.5*1.380649e-16*(nh+nhe+ne)*t/(nh*1.602176634e-12);
    let sp=self.ff_spectrum.as_ref().unwrap();
    match sp.c4ai_nonphoto_jac(z,nh,nhe,dt,2.7255/self.a){
     Ok((g,j,margin))=>{
       let base=self.c4ah_parts(z,dt)?;let mut zp=z;let mut zm=z;let ep=1e-6;zp[3]*=1.+ep;zm[3]*=1.-ep;
       let pp=self.c4ah_parts(zp,dt)?;let mm=self.c4ah_parts(zm,dt)?;
       let mut line=format!("C4AI_HOT,{t:.17e},{margin:.17e}");
       for v in z.into_iter().chain(g).chain(base[13..17].iter().copied()).chain((0..4).map(|i|((if i==3{1.}else{0.})-j[i][3])*z[3])).chain((0..4).map(|i|(pp[13+i]-mm[13+i])/(2.*ep))){line.push_str(&format!(",{v:.17e}"));}
       eprintln!("{line}");
     },Err(_)=>eprintln!("C4AI_HOT_REFUSED,{t:.17e}")
    }
   }
  }
'''
 s=s.replace(key,key+insert);driver.write_text(s);shutil.copy2(driver,D/'instrumented_driver.rs')
 ff=H/'rust/rei_microphysics/src/spectral_ff.rs';ff.write_text(ff.read_text()+(D/'dual.inc').read_text());shutil.copy2(ff,D/'instrumented_spectral.rs')
 shutil.copy2(A/'VIGILODE_LICENSE.txt',D/'VIGILODE_LICENSE.txt')
 env=os.environ|dict(CARGO_BUILD_JOBS='2',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4N_CAPTURE='1',R118C4M_TRACE='1',C4Z_STABLE_WORK='1',C4AC_HYBRID='1',C4AD_FACTORED='1',C4AE_FUSED='1',C4AF_EVENT_ONLY='1',R118C4K_MOVING='1',C4AD_CUT='1',C4AE_COMMON='1',C4AF_ADAPTIVE='1')
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge'];st=time.monotonic()
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=420).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=D.parent/'r118c4m_coupled_stage/base.cfg'
 rows=[]
 for case,more in [('control',dict(C4AI_COMPARE='1',C4AH_CHAIN='1')),('analytic',dict(C4AI_ANALYTIC='1'))]:
  cmd2=[str(exe),str(cfg),str(H/case),'1024','129','4','4','19.99995','on','fine','mean','0','0'];t=time.monotonic()
  with (D/(case+'_NATIVE.log')).open('w') as f:rc=sp.run(cmd2,env=env|more,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
  files={}
  for f in sorted((H/case).glob('*')):
   if f.is_file():shutil.copy2(f,D/(case+'_'+f.name));files[f.name]=sha(f)
  rows.append(dict(case=case,command=cmd2,exit=rc,seconds=time.monotonic()-t,files=files,baseline_parity={f:sha(D/(case+'_'+f))==sha(Y/('capture_'+f)) for f in files if f!='source.txt'}))
  print(rows[-1],flush=True)
 (D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 put(D/'BUILD.json',dict(build=cmd,seconds=time.monotonic()-st,archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),sources={f:sha(D/f) for f in ['dual.inc','instrumented_driver.rs','instrumented_spectral.rs']},binary_sha=sha(exe),cfg_sha=sha(cfg),rows=rows))
if __name__=='__main__':main()
