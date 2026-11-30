use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_COMPRESS.csv",a[4]))).unwrap());let mut st=BufWriter::new(fs::File::create(o.join(format!("{}_COMPRESS_STAGES.csv",a[4]))).unwrap());
 writeln!(out,"case,split,lane,source_subdivisions,compression_bins,packets,max_packets,rhs,a_end,N0,U0,N,U,source_N,source_U,boundary_N,boundary_U,photon_work,photo_HI,photo_HeI,photo_HeII,absorbed_U,heat,absorbed_N,gas_thermal_delta,binding_delta,escaped_U,thermal_work,cmb_input,N_defect,U_defect,photon_N_defect,photon_U_defect,event_defect,stage_event_defect,stock_parity_error,compression_N_relative,compression_U_relative,compression_Gamma_relative,max_Newton,xHII,xHeII,xHeIII,T,Gamma_HI,Gamma_HeI,Gamma_HeII,wall_s").unwrap();
 writeln!(st,"case,split,lane,step,a,dt,xHII,xHeII,xHeIII,T,N,U,packets,rhs").unwrap();
 for bins in [4,8,16]{
  d.c4ar_run(&s,&a[4],128,16,bins,false,&mut out,&mut st).unwrap();out.flush().unwrap();st.flush().unwrap();eprintln!("{} split 128 compression {}",a[4],bins);
 }
}
