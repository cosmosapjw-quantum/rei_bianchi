use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),5);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();
 let (d,_)=Driver::new(cfg).unwrap();let mut s=d.read_checkpoint(Path::new(&a[2])).unwrap();
 assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 println!("case,accepted,half,dt,before,end,boundary_rate,interior_rate,boundary_photons,boundary_ledger_increment,first_node_photons,first_node_rate,reconstructed_end,first_node_energy");
 for _ in 0..32{
  let to=(s.a*s.next_dln_a.exp()).min(1.0/(1.0+d.config.end_zbar));let mid=(s.a*to).sqrt();
  let mut count=s.rhs_evaluations;
  let (f,x)=d.c4ao_boundary_probe(&s,mid,&mut count).unwrap();
  let (l,y)=d.c4ao_boundary_probe(&f,to,&mut count).unwrap();
  assert!(d.adaptive_step(&mut s).unwrap());assert_eq!(s.photons,l.photons);assert_eq!(s.gas.fractions,l.gas.fractions);assert_eq!(s.ledgers.photo_events,l.ledgers.photo_events);
  for (i,r) in [x,y].iter().enumerate(){print!("{},{},{}",a[4],s.accepted,i+1);for z in r{print!(",{:.17e}",z);}println!();}
 }
}
