use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_COUPLED.csv",a[4]))).unwrap());let mut st=BufWriter::new(fs::File::create(o.join(format!("{}_STAGES.csv",a[4]))).unwrap());
 writeln!(out,"case,split,lane,source_subdivisions,compression_bins,packets,max_packets,rhs,a_end,N0,U0,N,U,source_N,source_U,boundary_N,boundary_U,photon_work,photo_HI,photo_HeI,photo_HeII,absorbed_U,heat,absorbed_N,gas_thermal_delta,binding_delta,escaped_U,thermal_work,cmb_input,N_defect,U_defect,photon_N_defect,photon_U_defect,event_defect,stage_event_defect,stock_parity_error,compression_N_relative,compression_U_relative,compression_feature_relative,max_Newton,xHII,xHeII,xHeIII,T,Gamma_HI,Gamma_HeI,Gamma_HeII,wall_s,forecast_feature_relative,forecast_splits,rounded_refusals,initial_splits,initial_survival_abs,initial_survival_rel,max_survival_abs,max_survival_rel,initial_packets").unwrap();
 writeln!(st,"case,split,lane,step,a,dt,xHII,xHeII,xHeIII,T,N,U,packets,rhs").unwrap();
 fs::write(o.join(format!("{}_SELFTEST.json",a[4])),d.c4at_selftest().unwrap()).unwrap();
 for split in [128,256,512,1024]{
  let mut lanes=vec![(10008,30006,false),(10016,30006,false)];
  if split==128{lanes.extend([(10008,0,false),(10016,0,false)]);}
  if split==256{lanes.push((16,30006,false));}
  for (sub,bins,native) in lanes{
   d.c4at_run(&s,&a[4],split,sub,bins,native,&mut out,&mut st).unwrap();out.flush().unwrap();st.flush().unwrap();eprintln!("{} split {} sub {} bins {} native {}",a[4],split,sub,bins,native);
  }
 }
}
