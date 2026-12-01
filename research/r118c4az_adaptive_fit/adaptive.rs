use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_RESULT.csv",a[4]))).unwrap());let mut tr=BufWriter::new(fs::File::create(o.join(format!("{}_TRIALS.csv",a[4]))).unwrap());let mut fail=BufWriter::new(fs::File::create(o.join(format!("{}_REFUSALS.csv",a[4]))).unwrap());
 writeln!(out,"case,lane,mode,policy,tol,split,accepted,reject,refused,trial_starts,rhs,packets,max_packets,a_end,xHII,xHeII,xHeIII,w,T,N,U,Gamma_HI,Gamma_HeI,Gamma_HeII,source_N,source_U,boundary_N,boundary_U,photo_HI,photo_HeI,photo_HeII,heat,N_defect,U_defect,photon_N_defect,photon_U_defect,event_defect,stage_event_defect,max_tau,survival_rel,compress_N_rel,compress_U_rel,compress_feature_rel,max_local,max_stock_local,wall_s").unwrap();
 writeln!(tr,"case,lane,start_tick,step_ticks,status,indicator,stock_indicator,rhs_delta,rhs_total").unwrap();
 writeln!(fail,"case,mode,policy,tol,split,error").unwrap();
 fs::write(o.join(format!("{}_SELFTEST.json",a[4])),d.c4at_selftest().unwrap()).unwrap();
 let mut lanes=vec![(0,0,0.,256),(0,0,0.,1024),(0,0,0.,4096),(3,0,0.,256),(3,0,0.,1024),(3,0,0.,4096),(3,0,0.,16384)];
 for mode in [0,3]{for (policy,tol) in [(1,1e-5),(1,1e-6),(2,1e-4),(2,1e-5),(2,1e-6)] {lanes.push((mode,policy,tol,0));}}
 for (mode,policy,tol,split) in lanes{
  match d.az_run(&s,&a[4],mode,policy,tol,split,&mut out,&mut tr){
   Ok(())=>eprintln!("{} mode {} policy {} tol {} split {} complete",a[4],mode,policy,tol,split),
   Err(e)=>{writeln!(fail,"{},{},{},{},{},{:?}",a[4],mode,policy,tol,split,e).unwrap();eprintln!("{} mode {} policy {} tol {} split {} refused {:?}",a[4],mode,policy,tol,split,e);}
  }
  out.flush().unwrap();tr.flush().unwrap();fail.flush().unwrap();
 }
}
