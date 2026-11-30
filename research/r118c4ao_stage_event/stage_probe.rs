use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path};
fn main(){
    let args:Vec<String>=env::args().collect();assert_eq!(args.len(),5);
    let cfg=DriverConfig::read(&fs::read_to_string(&args[1]).unwrap()).unwrap();
    let (d,_)=Driver::new(cfg).unwrap();
    let mut s=d.read_checkpoint(Path::new(&args[2])).unwrap();
    assert_eq!(compiled_identity().as_bytes(),fs::read(&args[3]).unwrap().as_slice());
    let case=&args[4];
    println!("case,accepted,half,a0,a_mid,a1,t0,t1,dt,start_rate,chem_rate,density_only_rate,end_rate,event_increment,x_chem,event_start,macro_a,macro_time,macro_x,macro_gamma,macro_photo,macro_ci,macro_rr,macro_T");
    for _ in 0..32 {
        let old=s.clone();
        let to=(s.a*s.next_dln_a.exp()).min(1.0/(1.0+d.config.end_zbar));
        let mid=(s.a*to).sqrt();
        let mut count=s.rhs_evaluations;
        let (first,f)=d.c4ao_stage_probe(&old,mid,&mut count).unwrap();
        let (last,l)=d.c4ao_stage_probe(&first,to,&mut count).unwrap();
        assert!(d.adaptive_step(&mut s).unwrap());
        assert_eq!(s.a.to_bits(),last.a.to_bits());
        assert_eq!(s.photons,last.photons);
        assert_eq!(s.gas.fractions,last.gas.fractions);
        assert_eq!(s.gas.w_erg_per_h.to_bits(),last.gas.w_erg_per_h.to_bits());
        assert_eq!(s.ledgers.photo_events,last.ledgers.photo_events);
        assert_eq!(s.ledgers.rr_events,last.ledgers.rr_events);
        assert_eq!(s.ledgers.ci_events,last.ledgers.ci_events);
        let t=d.background.point_at_scale(s.a).unwrap().time_s;
        let eos=s.gas.eos(d.n_h0_cm3/s.a.powi(3),d.n_he0_cm3/s.a.powi(3)).unwrap();
        for (half,r) in [f,l].iter().enumerate() {
            print!("{},{},{}",case,s.accepted,half+1);
            for z in r {print!(",{:.17e}",z);}
            println!(",{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",s.a,t,s.gas.fractions[0],d.c4ao_state_rate(&s),s.ledgers.photo_events[0],s.ledgers.ci_events[0],s.ledgers.rr_events[0],eos.temperature_k);
        }
    }
}
