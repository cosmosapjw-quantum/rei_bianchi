"""C4AI exact native reconstruction, branch-specific JVP and symmetric benchmark."""
from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ai_native_newton';A=D.parent/'r118c4ag_spectral_jvp';E=D.parent/'r118c4n_dg_jvp';H=Path.home()/'r118c4aj_rei_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def edit(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def prepare():
 arc=D.parent/'r118c4f_external_stress/NATIVE_SHADOW_SOURCE.tar.gz';bid=json.loads((E/'BUILD_ID.json').read_text());assert sha(arc)==bid['prior_archive'];assert not H.exists();H.mkdir()
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
   p=H/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 for f,v in bid['changes'].items():
  src=E/v['file'];assert sha(src)==v['sha'];dst=H/f;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
 ag=json.loads((A/'BUILD.json').read_text());ai=json.loads((Y/'BUILD.json').read_text())
 mapping={'instrumented.rs':'bridge/src/main.rs','instrumented_dg.rs':'bridge/src/dg.rs','directed.rs':'bridge/src/directed.rs','instrumented_transport.rs':'rust/rei_microphysics/src/axbi_covariant_transport.rs'}
 for f,dst in mapping.items():
  assert sha(A/f)==ag['sources'][f];shutil.copy2(A/f,H/dst)
 for f,dst in [('instrumented_driver.rs','rust/rei_microphysics/src/axbi_covariant_driver.rs'),('instrumented_spectral.rs','rust/rei_microphysics/src/spectral_ff.rs')]:
  assert sha(Y/f)==ai['sources'][f];shutil.copy2(Y/f,H/dst)
 dual=(Y/'dual.inc').read_text();assert sha(Y/'dual.inc')==ai['sources']['dual.inc'];s=dual
 def repl(a,b):
  nonlocal s
  s=edit(s,a,b)
 repl('fn c4ai_bad()->ForwardError{ForwardError::InvalidInput("C4AI_JVP_DOMAIN")}','fn c4ai_bad()->ForwardError{ForwardError::InvalidInput("C4AJ_JVP_DOMAIN")}\nfn c4aj_bad(t:&\'static str)->ForwardError{ForwardError::InvalidInput(t)}')
 repl('if !(1.<t.v && t.v<1e6) || c4ai_near(t.v,5500.) || c4ai_near(t.v,9284.) {return Err(c4ai_bad())}','if !(1.<t.v && t.v<1e6){return Err(c4aj_bad("C4AJ_RATE_DOMAIN"))} if c4ai_near(t.v,5500.) || c4ai_near(t.v,9284.) {return Err(c4aj_bad("C4AJ_RATE_KNOT"))}')
 repl('if c4ai_near(a/t.v,69.07755278982137){return Err(c4ai_bad())}','if c4ai_near(a/t.v,69.07755278982137){return Err(c4aj_bad("C4AJ_RATE_CAP"))}')
 repl('if low && (k1.v/1e-20-1.).abs()<1e-10{return Err(c4ai_bad())}','if low && (k1.v/1e-20-1.).abs()<1e-10{return Err(c4aj_bad("C4AJ_CI_FLOOR"))}')
 repl('if !(0. ..=80.).contains(&x.v)||!(0. ..=145.).contains(&y.v){return Err(c4ai_bad())}','if !(0. ..=80.).contains(&x.v)||!(0. ..=145.).contains(&y.v){return Err(c4aj_bad("C4AJ_GAUNT_DOMAIN"))}')
 repl('if *margin<1e-10{return Err(c4ai_bad())}','if *margin<1e-10{return Err(c4aj_bad("C4AJ_GAUNT_KNOT"))}')
 repl('if den.v<=0.||!den.finite(){return Err(c4ai_bad())}','if den.v<=0.||!den.finite(){return Err(c4aj_bad("C4AJ_PAIR_DENOM"))}')
 repl('if !tr.finite()||tr.v<=lo.v||tr.v>=hi.v{return Err(c4ai_bad())}','if !tr.finite()||tr.v<=lo.v||tr.v>=hi.v{return Err(c4aj_bad("C4AJ_PAIR_CLIP_OR_TIE"))}')
 repl('let mut net=J4::new(0.);','let mut net=J4::new(0.);let mut thick=0usize;')
 repl('if !tau.finite()||tau.v<0.||c4ai_near(tau.v,36.){return Err(c4ai_bad())}','if !tau.finite()||tau.v<0.{return Err(c4aj_bad("C4AJ_FF_TAU_DOMAIN"))} if c4ai_near(tau.v,36.){return Err(c4aj_bad("C4AJ_FF_TAU_SWITCH"))}')
 repl('let new=if tau.v>36.{return Err(c4ai_bad())}else{old+inc};if new.v+fp<0.||!new.finite(){return Err(c4ai_bad())}','let new=if tau.v>36.{thick+=1;fe-fp+(old-(fe-fp))*(-tau).exp()}else{old+inc};if new.v+fp<0.||!new.finite(){return Err(c4aj_bad("C4AJ_FF_STOCK"))}')
 repl('  }Ok(net)','  }if std::env::var_os("C4AJ_HOT_PROBE").is_some() && t.v>100.{eprintln!("C4AJ_FF_THICK,{:.17e},{thick}",t.v);}Ok(net)')
 (D/'dual.inc').write_text(s)
 f=H/'rust/rei_microphysics/src/spectral_ff.rs';f.write_text(edit(f.read_text(),dual,s));shutil.copy2(f,D/'instrumented_spectral.rs')
 f=H/'rust/rei_microphysics/src/axbi_covariant_driver.rs';s=f.read_text()
 s=edit(s,'if k<16 {let (_,_,r)=cc.evaluate(unknown,dt)?;','if k<16 && std::env::var_os("C4AJ_BENCH").is_none() {let (_,_,r)=cc.evaluate(unknown,dt)?;')
 s=edit(s,'if id==0 && std::env::var_os("C4AI_COMPARE").is_some(){','if id==0 && std::env::var_os("C4AJ_HOT_PROBE").is_some(){')
 s=edit(s,'  emit("C4AH_BASE",0,0.,self.c4ah_parts(u,dt)?);','  if std::env::var_os("C4AJ_HOT_PROBE").is_none(){emit("C4AH_BASE",0,0.,self.c4ah_parts(u,dt)?);}')
 a=s.index('   for t in [3000.,5499.',s.index('fn c4ah_capture_chain'))
 b=s.index('  self.ff_spectrum.as_ref().ok_or',a)
 s=s[:a]+'''   for t in [100.,1000.,3000.,5499.,5500.,5501.,9283.,9284.,9285.,20000.,80000.]{
    let mut z=[0.2,0.25,0.15,0.];let ne=nh*z[0]+nhe*(z[1]+2.*z[2]);
    z[3]=1.5*1.380649e-16*(nh+nhe+ne)*t/(nh*1.602176634e-12);
    let sp=self.ff_spectrum.as_ref().unwrap();
    match sp.c4ai_nonphoto_jac(z,nh,nhe,dt,2.7255/self.a){
     Ok((g,j,margin))=>{
       match self.c4ah_parts(z,dt){
        Ok(base)=>{
         for ep in [1e-4,1e-6,1e-8]{
          let mut zp=z;let mut zm=z;zp[3]*=1.+ep;zm[3]*=1.-ep;
          match (self.c4ah_parts(zp,dt),self.c4ah_parts(zm,dt)){
           (Ok(pp),Ok(mm))=>{
            let mut line=format!("C4AJ_HOT,{t:.17e},{ep:.17e},{margin:.17e}");
            for v in z.into_iter().chain(g).chain(base[13..17].iter().copied()).chain((0..4).map(|i|((if i==3{1.}else{0.})-j[i][3])*z[3])).chain((0..4).map(|i|(pp[13+i]-mm[13+i])/(2.*ep))){line.push_str(&format!(",{v:.17e}"));}
            eprintln!("{line}");
           },_=>eprintln!("C4AJ_HOT_FD_REFUSED,{t:.17e},{ep:.17e}")
          }
         }
        },Err(e)=>eprintln!("C4AJ_HOT_NATIVE_REFUSED,{t:.17e},{e:?}")
       }
     },Err(e)=>eprintln!("C4AJ_HOT_REFUSED,{t:.17e},{e:?}")
    }
   }
  }
  if std::env::var_os("C4AJ_HOT_PROBE").is_some(){return Ok(())}
'''+s[b:]
 # Tag actual guard refusal; no effect to selected fallback logic.
 s=edit(s,'if let Ok((g,j,margin))=sp.c4ai_nonphoto_jac(x,nh,nhe,dt,2.7255/context.a) {','match sp.c4ai_nonphoto_jac(x,nh,nhe,dt,2.7255/context.a) { Ok((g,j,margin))=>{')
 s=edit(s,'if err0<5e-12{aj=Some(j);}\n                        }','if err0<5e-12{aj=Some(j);}else{eprintln!("C4AJ_VALUE_GUARD,{err0:.17e}");}\n                        },Err(e)=>eprintln!("C4AJ_FALLBACK_REASON,{e:?}") }')
 f.write_text(s);shutil.copy2(f,D/'instrumented_driver.rs')
 # The earlier bridge has hard-coded post-run probe midpoint for a specific 4-step run.
 f=H/'bridge/src/main.rs';s=f.read_text();s=edit(s,' probe_emit(&mut cp,&s,&g.geometry,"base",0.)?;',' if std::env::var_os("C4AJ_BENCH").is_some(){println!("C4AJ_ACCEPTED_COMPLETE");return Ok(())}\n probe_emit(&mut cp,&s,&g.geometry,"base",0.)?;');f.write_text(s);shutil.copy2(f,D/'instrumented.rs')
 shutil.copy2(A/'VIGILODE_LICENSE.txt',D/'VIGILODE_LICENSE.txt')
 env=os.environ|dict(CARGO_BUILD_JOBS='2',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4Z_STABLE_WORK='1',C4AC_HYBRID='1',C4AD_FACTORED='1',C4AE_FUSED='1',C4AF_EVENT_ONLY='1',R118C4K_MOVING='1',C4AD_CUT='1',C4AE_COMMON='1',C4AF_ADAPTIVE='1',C4AJ_BENCH='1')
 for k in ['C4N_CAPTURE','R118C4M_TRACE','C4AI_COMPARE','C4AI_ANALYTIC','C4AH_CHAIN','C4AJ_HOT_PROBE']:env.pop(k,None)
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge'];st=time.monotonic()
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=D.parent/'r118c4m_coupled_stage/base.cfg';(D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 j=dict(build=cmd,build_seconds=time.monotonic()-st,archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),sources={f:sha(D/f) for f in ['dual.inc','instrumented_driver.rs','instrumented_spectral.rs','instrumented.rs']},binary_sha=sha(exe),cfg_sha=sha(cfg),env={k:v for k,v in env.items() if k.startswith(('C4','R118','OMP','OPENBLAS','CARGO_BUILD_JOBS'))})
 put(D/'BUILD.json',j)
 return exe,cfg,env
def main():
 exe,cfg,env=prepare();rows=[]
 cases=[('probe',1,'19.9999875',dict(C4AJ_HOT_PROBE='1',C4AH_CHAIN='1')),('control4',4,'19.99995',{}),('analytic4',4,'19.99995',dict(C4AI_ANALYTIC='1')),('analytic8',8,'19.99990',dict(C4AI_ANALYTIC='1')),('control8',8,'19.99990',{})]
 for case,n,zend,more in cases:
  cmd=[str(exe),str(cfg),str(H/case),'1024','129','4',str(n),zend,'on','fine','mean','0','0'];t=time.monotonic();tim=D/(case+'_time.txt')
  with (D/(case+'_NATIVE.log')).open('w') as f:rc=sp.run(['/usr/bin/time','-v','-o',str(tim),*cmd],env=env|more,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
  files={}
  for f in sorted((H/case).glob('*')):
   if f.is_file():shutil.copy2(f,D/(case+'_'+f.name));files[f.name]=sha(f)
  rows.append(dict(case=case,command=cmd,exit=rc,seconds=time.monotonic()-t,files=files,extra_env=more,time_sha=sha(tim)))
  put(D/'BENCH.json',dict(rows=rows,build_sha=sha(D/'BUILD.json'),scope='same flags except analytic switch; probe excluded from timing; C4AJ skips hard-coded post-trajectory geometry probe and asymmetric numerical-column debug evaluations'))
  print(rows[-1],flush=True)
if __name__=='__main__':main()
