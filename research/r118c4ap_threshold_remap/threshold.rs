use rei_microphysics::{Absorber,AtomicProvider};
use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();
 if a[1]=="sigma" {
  let input=fs::read_to_string(&a[2]).unwrap();let p=AtomicProvider::reference();
  for s in input.split_whitespace(){let e=s.parse::<f64>().unwrap();let q=p.cross_section(Absorber::HI,e).unwrap();println!("{:.17e},{:.17e}",e,q);}
  return;
 }
 assert_eq!(a.len(),6);let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();
 let(d,_)=Driver::new(cfg).unwrap();let s=d.read_checkpoint(Path::new(&a[2])).unwrap();
 assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let out=Path::new(&a[5]);let ne=d.energies.len();let nr=d.source.angular_cells.len();
 let mut f=BufWriter::new(fs::File::create(out.join(format!("{}_STOCK.csv",a[4]))).unwrap());
 writeln!(f,"ray,node,energy,sigma,stock").unwrap();
 for k in 0..nr{for i in 0..ne{writeln!(f,"{},{},{:.17e},{:.17e},{:.17e}",k,i,d.energies[i],d.c4ap_signature(i),s.photons[k*ne+i]).unwrap();}}
 let mut f=BufWriter::new(fs::File::create(out.join(format!("{}_RATIOS.csv",a[4]))).unwrap());
 let mut g=BufWriter::new(fs::File::create(out.join(format!("{}_NATIVE.csv",a[4]))).unwrap());
 let mut h=BufWriter::new(fs::File::create(out.join(format!("{}_NATIVE_STOCK.csv",a[4]))).unwrap());
 writeln!(f,"span,split,step,ray,from,to,ratio").unwrap();
 writeln!(g,"span,split,a_start,a_end,time_start,time_end,nH,xHII,boundary_number,boundary_energy,photon_work").unwrap();
 writeln!(h,"span,split,ray,node,stock").unwrap();
 for span in [1,64] {let to=(s.a*(s.next_dln_a*span as f64).exp()).min(1.0/(1.0+d.config.end_zbar));
  for split in [1,2,4,8] {let mut u=s.clone();let l=(to/s.a).ln();
   for j in 0..split{
    let end=if j+1==split{to}else{s.a*(l*(j+1) as f64/split as f64).exp()};
    for k in 0..nr{writeln!(f,"{},{},{},{},{:.17e},{:.17e},{:.17e}",span,split,j,k,u.a,end,d.c4ap_ratio(k,u.a,end).unwrap()).unwrap();}
    d.geometry_map(&mut u,end).unwrap();
   }
   writeln!(g,"{},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",span,split,s.a,u.a,d.background.point_at_scale(s.a).unwrap().time_s,d.background.point_at_scale(u.a).unwrap().time_s,d.n_h0_cm3/u.a.powi(3),u.gas.fractions[0],u.ledgers.boundary_n-s.ledgers.boundary_n,u.ledgers.boundary_u-s.ledgers.boundary_u,u.ledgers.photon_work-s.ledgers.photon_work).unwrap();
   for k in 0..nr{for i in 0..ne{writeln!(h,"{},{},{},{},{:.17e}",span,split,k,i,u.photons[k*ne+i]).unwrap();}}
  }
 }
}
