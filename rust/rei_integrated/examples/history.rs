use rei_integrated::transport::{Case,Model};
fn main()->Result<(),String>{
 let a:Vec<_>=std::env::args().collect();if a.len()!=7{return Err("usage history CASE NQ NMU NS STEPS NSLAB".into())}
 let case=match a[1].as_str(){"ZERO"=>Case{shear:0.,same_h:false},"PLUS"=>Case{shear:0.01,same_h:false},"MINUS"=>Case{shear:-0.01,same_h:false},"HALF"=>Case{shear:0.005,same_h:false},"SAMEH"=>Case{shear:0.01,same_h:true},_=>return Err("case".into())};
 let n:Vec<usize>=a[2..].iter().map(|x|x.parse().unwrap()).collect();
 let m=Model::new(case,n[0],n[1],n[2])?;
 eprintln!("case={} q={} angular={} source_cells={} nh0={:.17e} class_mom={:?}",a[1],n[0],n[1],n[2],m.nh0,m.source_mom);
 m.run(n[3],n[4],&mut std::io::BufWriter::new(std::io::stdout()))
}
