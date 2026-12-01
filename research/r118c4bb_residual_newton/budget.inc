
#[derive(Clone,Default)]
struct C4aqLedger {
    source_n:f64,source_u:f64,boundary_n:f64,boundary_u:f64,work:f64,
    events:[f64;3],absorbed_u:f64,heat:f64,
}
#[derive(Clone)]
struct C4aqLane {
    name:String,sub:usize,exponential:bool,
    source:AxbiSource,packets:Vec<Vec<(f64,f64)>>,
    ledger:C4aqLedger,
}
impl C4aqLane {
    fn inventory(&self)->(f64,f64,usize){
        let(mut n,mut u,mut k)=(0.,0.,0);
        for ray in &self.packets {for &(e,z) in ray {n+=z;u+=z*e;k+=1;}}
        (n,u,k)
    }
    fn redshift(&mut self,ratios:&[f64]){
        for (ray,r) in self.packets.iter_mut().zip(ratios){
            for (e,n) in ray.iter_mut(){
                let en=*e*r;self.ledger.work+=*n*(*e-en);*e=en;
                if en<13.6 {self.ledger.boundary_n+=*n;self.ledger.boundary_u+=*n*en;*n=0.;}
            }
            ray.retain(|p|p.1>0.);
        }
    }
    fn inject(&mut self,rate:f64,dt:f64,weights:&[f64]){
        let sum=weights.iter().sum::<f64>();
        for(k,w) in weights.iter().enumerate(){
            for cell in &self.source.spectral_cells{
                let n=rate*dt*cell.photon_fraction*w/sum;
                if n==0.{continue;}
                self.packets[k].push((cell.energy_ev,n));
                self.ledger.source_n+=n;self.ledger.source_u+=n*cell.energy_ev;
            }
        }
    }
    fn absorb(&mut self,dt:f64,abs:[f64;3])->Result<(),ForwardError>{
        let p=AtomicProvider::reference();let c=HHeModel::controlled_fixture();
        for ray in &mut self.packets{
            for (e,n) in ray{
                let sigma=[p.cross_section(Absorber::HI,*e)?,p.cross_section(Absorber::HeI,*e)?,p.cross_section(Absorber::HeII,*e)?];
                let ka=std::array::from_fn::<f64,3,_>(|k|abs[k]*sigma[k]);
                let opacity=ka.iter().sum::<f64>();let tau=dt*c.c_cm_s*opacity;
                if opacity==0.{continue}
                let (new,removed)=if self.exponential{(*n*(-tau).exp(),*n*(-(-tau).exp_m1()))}else{let q=*n/(1.+tau);(q,tau*q)};
                for k in 0..3 {let v=removed*ka[k]/opacity;self.ledger.events[k]+=v;self.ledger.heat+=v*(*e-c.threshold_ev[k]);}
                self.ledger.absorbed_u+=removed* *e;*n=new;
            }
        }
        Ok(())
    }
    fn rate(&self,nh:f64)->Result<[f64;3],ForwardError>{
        let p=AtomicProvider::reference();let c=HHeModel::controlled_fixture();let mut g=[0.;3];
        for ray in &self.packets {for &(e,n) in ray{for (i,k) in [Absorber::HI,Absorber::HeI,Absorber::HeII].into_iter().enumerate(){g[i]+=c.c_cm_s*nh*p.cross_section(k,e)?*n;}}}
        Ok(g)
    }
}
impl Driver {
    fn c4aq_ratios(&self,from:f64,to:f64)->Result<Vec<f64>,ForwardError>{
        let g0=self.background.point_at_scale(from)?.geometry()?;let g1=self.background.point_at_scale(to)?.geometry()?;
        (0..self.source.angular_cells.len()).map(|k|{let l=self.ray(k,from)?;let q=l.pullback(&g0,&g1)?;Ok(q.energy_ev/l.energy_ev)}).collect()
    }
    fn c4aq_weights(&self,a:f64)->Result<Vec<f64>,ForwardError>{
        let gref=self.background.point_at_scale(1./21.)?.geometry()?;let current=self.background.point_at_scale(a)?.geometry()?;
        self.source.angular_cells.iter().map(|cell|{
            let ray=CharacteristicRay::new(1.,[(1.-cell.mu*cell.mu).sqrt(),0.,cell.mu],0.)?;
            Ok(cell.count_fraction*ray.solid_angle_jacobian(&gref,&current)?)
        }).collect()
    }
    fn c4ar_compress(&self,l:&mut C4aqLane,bins:usize,nh:f64)->Result<(f64,f64,f64),ForwardError>{
        if bins==0{return Ok((0.,0.,0.));}
        let (n0,u0,_)=l.inventory();let rate0=l.rate(nh)?;let cut=[13.6_f64,24.59,54.42,100.0];
        for ray in &mut l.packets{
            let mut tab=std::collections::BTreeMap::<(usize,usize),(f64,f64)>::new();
            for &(e,n) in ray.iter(){
                assert!(e>=cut[0]&&e<=cut[3]+1e-10&&n>=0.);
                let g=if e<cut[1]{0}else if e<cut[2]{1}else{2};
                let j=(((e/cut[g]).ln()/(cut[g+1]/cut[g]).ln()*bins as f64).floor().max(0.) as usize).min(bins-1);
                let a=tab.entry((g,j)).or_insert((0.,0.));a.0+=n;a.1+=e*n;
            }
            ray.clear();
            for ((g,_),(n,u)) in tab{
                if n>0.{let e=u/n;
                    assert!(e>=cut[g]-1e-12&&e<=cut[g+1]+1e-12);
                    // Positive mean remains in its original opacity class; reject any true crossing.
                    if (g>0&&e<cut[g])||(g<2&&e>=cut[g+1]){return Err(err("C4AR_COMPRESSION_THRESHOLD"))}
                    ray.push((e,n));
                }
            }
        }
        let(n,u,_)=l.inventory();let rate=l.rate(nh)?;
        let dn=(n-n0).abs()/n0.max(1e-300);let du=(u-u0).abs()/u0.max(1e-300);
        assert!(dn<1e-12&&du<1e-12);
        let dg=(0..3).map(|k|(rate[k]-rate0[k]).abs()/rate0[k].max(1e-300)).fold(0.,f64::max);
        Ok((dn,du,dg))
    }
    fn c4ar_gas_map(&self,s:&mut DriverState,to:f64)->Result<(),ForwardError>{
        let old_w=w_erg_per_h_to_ev(s.gas.w_erg_per_h)?;
        s.gas=s.gas.adiabatic_to(s.a,to)?;
        s.ledgers.thermal_work+=old_w-w_erg_per_h_to_ev(s.gas.w_erg_per_h)?;
        s.a=to;let eos=s.gas.eos(self.n_h0_cm3/to.powi(3),self.n_he0_cm3/to.powi(3))?;
        AxbiProvider.rates(eos.temperature_k)?;Ok(())
    }
    // Moment features at the exact native provider and binding energies.
    fn c4as_features(p:&AtomicProvider,e:f64)->Result<[f64;6],ForwardError>{
        let chi=HHeModel::controlled_fixture().threshold_ev;
        let s=[p.cross_section(Absorber::HI,e)?,p.cross_section(Absorber::HeI,e)?,p.cross_section(Absorber::HeII,e)?];
        Ok([s[0],s[1],s[2],s[0]*(e-chi[0]),s[1]*(e-chi[1]),s[2]*(e-chi[2])])
    }
    fn c4as_totals(l:&C4aqLane)->Result<[f64;6],ForwardError>{
        let p=AtomicProvider::reference();let mut m=[0.;6];
        for ray in &l.packets{for &(e,n) in ray{let a=Self::c4as_features(&p,e)?;for j in 0..6{m[j]+=n*a[j];}}}Ok(m)
    }
    fn c4as_merge_slice(p:&AtomicProvider,a:&[(f64,f64,[f64;6])],tol:f64,ret:&mut Vec<(f64,f64)>)->Result<(),ForwardError>{
        if a.is_empty(){return Ok(())}
        if a.len()==1{ret.push((a[0].0,a[0].1));return Ok(())}
        let(mut n,mut u)=(0.,0.);let mut m=[0.;6];for &(e,w,v) in a{n+=w;u+=w*e;for j in 0..6{m[j]+=w*v[j];}}
        if n==0.{return Ok(())}
        let e=u/n;let v=Self::c4as_features(p,e)?;
        let cut=[13.6,24.59,54.42,100.];
        let class=|e:f64| if e<cut[1]{0}else if e<cut[2]{1}else{2};
        let good=e>=cut[0]&&e<=cut[3]+1e-10&&class(e)==class(a[0].0)&&class(e)==class(a[a.len()-1].0)
           &&(0..6).all(|j|(n*v[j]-m[j]).abs()<=tol*m[j].abs().max(1e-300));
        if good{ret.push((e,n));return Ok(())}
        let k=a.len()/2;Self::c4as_merge_slice(p,&a[..k],tol,ret)?;Self::c4as_merge_slice(p,&a[k..],tol,ret)
    }
    fn c4as_compress(&self,l:&mut C4aqLane,bins:usize,nh:f64)->Result<(f64,f64,f64),ForwardError>{
        if bins==0{return Ok((0.,0.,0.))}
        let(n0,u0,_)=l.inventory();let v0=Self::c4as_totals(l)?;
        if bins<10000 {self.c4ar_compress(l,bins,nh)?;} else {
            let tol=10_f64.powi(-((bins-10000)as i32));let p=AtomicProvider::reference();
            for ray in &mut l.packets{
                ray.sort_by(|a,b|a.0.total_cmp(&b.0));
                let mut r=Vec::with_capacity(ray.len());let mut a=Vec::with_capacity(ray.len());
                for &(e,n) in ray.iter(){if n>0.{a.push((e,n,Self::c4as_features(&p,e)?));}}
                let j=a.partition_point(|q|q.0<24.59);let k=a.partition_point(|q|q.0<54.42);
                for part in [&a[..j],&a[j..k],&a[k..]]{Self::c4as_merge_slice(&p,part,tol,&mut r)?;}
                *ray=r;
            }
        }
        let(n,u,_)=l.inventory();let v=Self::c4as_totals(l)?;
        let dn=(n-n0).abs()/n0.max(1e-300);let du=(u-u0).abs()/u0.max(1e-300);
        let dg=(0..6).map(|j|(v[j]-v0[j]).abs()/v0[j].abs().max(1e-300)).fold(0.,f64::max);
        assert!(dn<1e-11&&du<1e-11);
        if bins>=10000{assert!(dg<=10_f64.powi(-((bins-10000)as i32))+2e-12);}
        Ok((dn,du,dg))
    }
    pub fn c4at_run(&self,initial:&DriverState,case:&str,split:usize,sub:usize,bins:usize,native:bool,mode:usize,nmu:usize,out:&mut impl Write,st:&mut impl Write)->Result<(),ForwardError>{
        let timer=Instant::now();let span=65536;let to=(initial.a*(initial.next_dln_a*span as f64).exp()).min(1./(1.+self.config.end_zbar));let ln=(to/initial.a).ln();
        let mut s=initial.clone();let ne=self.energies.len();let old_nr=self.source.angular_cells.len();let(n0,u0)=self.photon_inventory(initial);
        let mut counter=0;let source=self.av_source(sub)?;let mut ray_driver=self.clone();
        let mut packets:Vec<Vec<(f64,f64)>>=(0..old_nr).map(|k|self.energies.iter().enumerate().filter_map(|(i,e)|{let n=s.photons[k*ne+i];if n>0.{Some((*e,n))}else{None}}).collect()).collect();
        if nmu!=old_nr {
          let fine=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,16,nmu)?;
          for c in &mut ray_driver.source.angular_cells{c.count_fraction=0.;}
          ray_driver.source.angular_cells.extend(fine.angular_cells);packets.extend((0..nmu).map(|_|Vec::new()));
        }
        let nr=ray_driver.source.angular_cells.len();assert_eq!(nr,packets.len());
        let mut max_tau=0_f64;
        let name=if native{"native".to_string()}else if bins==0&&sub>=10000{format!("gauss2_{}",sub-10000)}else if bins==0{format!("packet_{sub}")}else if bins>=30000{format!("class_{sub}_{}",bins-30000)}else if bins>=20000{format!("future_{sub}_{}",bins-20000)}else if bins>=10000{format!("rate_{sub}_{}",bins-10000)}else{format!("compressed_{sub}_{bins}")};
        let name=format!("{}_mu{}_{}",match mode{0=>"be",1=>"be_sym",2=>"mid",3=>"exp_mid",_=>panic!("mode")},nmu,name);
        let mut l=C4aqLane{name:name.clone(),sub,exponential:false,source,packets,ledger:Default::default()};
        let c=HHeModel::controlled_fixture();let provider=AtomicProvider::reference();let mut chem=self.clone();let mut max_dn=0_f64;let mut max_du=0_f64;let mut max_dg=0_f64;let mut max_stock_err=0_f64;let mut max_count=0;let mut nr_res=0_f64;let mut forecast=C4atStats::default();
        // Native checkpoint max residual is inherited; measure the diagnostic segment separately.
        s.max_newton_residual=0.;
        if !native && bins>0 {
            let first=if split==1{to}else{initial.a*(ln/split as f64).exp()};
            let mid=(initial.a*first).sqrt();let r1=ray_driver.c4aq_ratios(initial.a,mid)?;let r2=ray_driver.c4aq_ratios(mid,first)?;
            let rs:Vec<[f64;3]>=(0..nr).map(|j|[1.,r1[j],r2[j]]).collect();
            let (dn,du,dg)=self.c4at_compress(&mut l,bins,self.n_h0_cm3/initial.a.powi(3),&rs,&mut forecast)?;
            max_dn=max_dn.max(dn);max_du=max_du.max(du);max_dg=max_dg.max(dg);
            forecast.initial_splits=forecast.forecast_splits;
            forecast.initial_survival_abs=forecast.survival_abs;
            forecast.initial_survival_rel=forecast.survival_rel;
            forecast.initial_packets=l.inventory().2;
        } else {forecast.initial_packets=l.inventory().2;}
        for step in 0..split{
            let end=if step+1==split{to}else{initial.a*(ln*(step+1) as f64/split as f64).exp()};
            let mid=(s.a*end).sqrt();let dt=self.background.point_at_scale(end)?.time_s-self.background.point_at_scale(s.a)?.time_s;
            if native {
                s=self.tentative(&s,end,&mut counter)?;
                let(n,u)=self.photon_inventory(&s);let eos=s.gas.eos(self.n_h0_cm3/s.a.powi(3),self.n_he0_cm3/s.a.powi(3))?;
                writeln!(st,"{case},{split},{name},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{},{}",step+1,s.a,dt,s.gas.fractions[0],s.gas.fractions[1],s.gas.fractions[2],eos.temperature_k,n,u,nr*ne,counter).map_err(ioerr)?;
                continue
            }
            let r1=ray_driver.c4aq_ratios(s.a,mid)?;let r2=ray_driver.c4aq_ratios(mid,end)?;let weights=ray_driver.c4aq_weights(mid)?;let rate=self.source.at_redshift(1./mid-1.)?.per_h_s;
            l.redshift(&r1);self.c4ar_gas_map(&mut s,mid)?;
            let pre_count:Vec<usize>=l.packets.iter().map(|r|r.len()).collect();
            let split_source=mode==1||mode==2;
            l.inject(rate,if split_source{dt/2.}else{dt},&weights);
            // Flatten packets once per stage, exact native chemistry solver with a new energy/signature array.
            chem.energies.clear();chem.signature.clear();s.photons.clear();
            let mut injected=Vec::new();
            for (k,ray) in l.packets.iter().enumerate(){for (j,&(e,n)) in ray.iter().enumerate(){
                chem.energies.push(e);s.photons.push(n);injected.push(j>=pre_count[k]);
                chem.signature.push([provider.cross_section(Absorber::HI,e)?,provider.cross_section(Absorber::HeI,e)?,provider.cross_section(Absorber::HeII,e)?]);
            }}
            let before=s.photons.clone();let before_ev=s.ledgers.photo_events;let before_gas=s.gas.fractions;
            if mode<2{chem.chemical_stage(&mut s,dt,&mut counter)?;}else{chem.ay_chemical_stage(&mut s,dt,&mut counter,mode,&injected)?;}
            let nh=self.n_h0_cm3/mid.powi(3);let nhe=self.n_he0_cm3/mid.powi(3);
            let [x,y,z]=if mode<2{s.gas.fractions}else{std::array::from_fn(|i|0.5*(s.gas.fractions[i]+before_gas[i]))};
            let abs=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let mut evs=[0.;3];let mut index=0;
            for ray in &mut l.packets{for(e,n) in ray.iter_mut(){
                let sig=chem.signature[index];let op=(0..3).map(|k|abs[k]*sig[k]).sum::<f64>();
                let tau=dt*c.c_cm_s*op;max_tau=max_tau.max(tau);
                let(nn,mean)=if mode<2{let z=before[index]/(1.+tau);(z,z)}else{Self::ay_photon(before[index],tau,mode,injected[index])?};
                assert_eq!(nn.to_bits(),s.photons[index].to_bits());
                max_stock_err=max_stock_err.max((nn-s.photons[index]).abs());*n=nn;
                for k in 0..3{
                    let v=dt*c.c_cm_s*abs[k]*sig[k]*mean;evs[k]+=v;l.ledger.events[k]+=v;l.ledger.absorbed_u+=v* *e;l.ledger.heat+=v*(*e-c.threshold_ev[k]);
                }
                index+=1;
            }}
            for k in 0..3{nr_res=nr_res.max((evs[k]-(s.ledgers.photo_events[k]-before_ev[k])).abs());}
            max_count=max_count.max(index);
            if split_source{l.inject(rate,dt/2.,&weights);}
            l.redshift(&r2);self.c4ar_gas_map(&mut s,end)?;
            let next=if step+1<split{if step+2==split{to}else{initial.a*(ln*(step+2)as f64/split as f64).exp()}}else{end};
            let future_mid=(end*next).sqrt();let rm=ray_driver.c4aq_ratios(end,future_mid)?;let re=ray_driver.c4aq_ratios(future_mid,next)?;
            let rs:Vec<[f64;3]>=(0..nr).map(|j|[1.,rm[j],re[j]]).collect();
            let (dn,du,dg)=self.c4at_compress(&mut l,bins,self.n_h0_cm3/end.powi(3),&rs,&mut forecast)?;
            max_dn=max_dn.max(dn);max_du=max_du.max(du);max_dg=max_dg.max(dg);
            let(n,u,k)=l.inventory();let eos=s.gas.eos(self.n_h0_cm3/s.a.powi(3),self.n_he0_cm3/s.a.powi(3))?;
            writeln!(st,"{case},{split},{name},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{},{}",step+1,s.a,dt,s.gas.fractions[0],s.gas.fractions[1],s.gas.fractions[2],eos.temperature_k,n,u,k,counter).map_err(ioerr)?;
        }
        let(n,u,k)=if native{let(n,u)=self.photon_inventory(&s);(n,u,nr*ne)}else{l.inventory()};
        let (sn,su,bn,bu,pw,ev,au,heat)=if native{
            let ev=std::array::from_fn::<f64,3,_>(|k|s.ledgers.photo_events[k]-initial.ledgers.photo_events[k]);
            (s.ledgers.source_n-initial.ledgers.source_n,s.ledgers.source_u-initial.ledgers.source_u,s.ledgers.boundary_n-initial.ledgers.boundary_n,s.ledgers.boundary_u-initial.ledgers.boundary_u,s.ledgers.photon_work-initial.ledgers.photon_work,ev,0.,0.)
        }else{let a=&l.ledger;(a.source_n,a.source_u,a.boundary_n,a.boundary_u,a.work,a.events,a.absorbed_u,a.heat)};
        let absorbed=s.ledgers.absorbed_n-initial.ledgers.absorbed_n;
        let ev_native=std::array::from_fn::<f64,3,_>(|k|s.ledgers.photo_events[k]-initial.ledgers.photo_events[k]);
        let ev_err=(0..3).map(|k|(ev[k]-ev_native[k]).abs()).fold(0.,f64::max);
        let dthermal=w_erg_per_h_to_ev(s.gas.w_erg_per_h)?-w_erg_per_h_to_ev(initial.gas.w_erg_per_h)?;
        let dbind=self.binding(&s.gas)-self.binding(&initial.gas);let esc=s.ledgers.escaped_u-initial.ledgers.escaped_u;let tw=s.ledgers.thermal_work-initial.ledgers.thermal_work;let cmb=s.ledgers.cmb_input-initial.ledgers.cmb_input;
        let nd=n-n0+absorbed+bn-sn;let ed=dthermal+dbind+u-u0+esc+bu+tw+pw-su-cmb;
        let phot_nd=n-n0+ev.iter().sum::<f64>()+bn-sn;let phot_ud=if native{0.}else{u-u0+au+bu+pw-su};
        assert!(nd.abs()<1e-8*(n0+sn).max(1.));assert!(ed.abs()<1e-8*(u0+su).max(1.));
        if !native{assert!(phot_nd.abs()<1e-9*(n0+sn));assert!(phot_ud.abs()<1e-9*(u0+su));assert!((au-heat-(0..3).map(|k|ev[k]*c.threshold_ev[k]).sum::<f64>()).abs()<1e-9*(u0+su));}
        let nh=self.n_h0_cm3/s.a.powi(3);let eos=s.gas.eos(nh,self.n_he0_cm3/s.a.powi(3))?;let g=if native{
            let mut g=[0.;3];for(j,n)in s.photons.iter().enumerate(){for k in 0..3{g[k]+=c.c_cm_s*nh*self.signature[j%ne][k]*n;}}g
        }else{l.rate(nh)?};
        let vals=[s.a,n0,u0,n,u,sn,su,bn,bu,pw,ev[0],ev[1],ev[2],au,heat,absorbed,dthermal,dbind,esc,tw,cmb,nd,ed,phot_nd,phot_ud,ev_err,nr_res,max_stock_err,max_dn,max_du,max_dg,s.max_newton_residual,s.gas.fractions[0],s.gas.fractions[1],s.gas.fractions[2],eos.temperature_k,g[0],g[1],g[2],timer.elapsed().as_secs_f64(),forecast.forecast_feature,forecast.forecast_splits as f64,forecast.rounded_refusals as f64,forecast.initial_splits as f64,forecast.initial_survival_abs,forecast.initial_survival_rel,forecast.survival_abs,forecast.survival_rel,forecast.initial_packets as f64,max_tau,mode as f64,nmu as f64,nr as f64];
        write!(out,"{case},{split},{name},{sub},{bins},{k},{max_count},{counter}").map_err(ioerr)?;
        for a in vals{write!(out,",{:.17e}",a).map_err(ioerr)?;}writeln!(out).map_err(ioerr)?;
        Ok(())
    }
}

#[derive(Clone,Default)]
struct C4atStats { forecast_feature:f64, forecast_splits:usize, rounded_refusals:usize, initial_splits:usize, initial_survival_abs:f64, initial_survival_rel:f64, survival_abs:f64, survival_rel:f64, initial_packets:usize }
impl Driver {
    fn c4at_class(e:f64)->u8 {
        [13.6,24.59,54.42].iter().filter(|&&b|e>=b).count() as u8
    }
    // Store [1,first-half ratio,second-half ratio], matching native operation order.
    fn c4at_energies(e:f64,r:[f64;3])->[f64;3]{
        let mid=e*r[1];[e,mid,mid*r[2]]
    }
    fn c4at_key(e:f64,r:[f64;3])->[u8;3] {
        let mapped=Self::c4at_energies(e,r);
        std::array::from_fn(|j|Self::c4at_class(mapped[j]))
    }
    fn c4at_features(p:&AtomicProvider,e:f64,r:[f64;3])->Result<[f64;18],ForwardError>{
        if !e.is_finite() || e<0. || r[0]!=1. || r.iter().any(|v|!v.is_finite()||*v<=0.) {return Err(err("C4AT_INPUT"))}
        let mut v=[0.;18];let mapped=Self::c4at_energies(e,r);
        for j in 0..3{
            let q=mapped[j];
            if q>=13.6 {
                let f=Self::c4as_features(p,q)?;
                for k in 0..6{v[6*j+k]=f[k];}
            }
        }
        Ok(v)
    }
    fn c4at_totals(l:&C4aqLane,rs:&[[f64;3]])->Result<[f64;18],ForwardError>{
        if rs.len()!=l.packets.len(){return Err(err("C4AT_RAY_SHAPE"))}
        let p=AtomicProvider::reference();let mut v=[0.;18];
        for (ray,r) in l.packets.iter().zip(rs){for &(e,n) in ray{
            if !n.is_finite()||n<0.{return Err(err("C4AT_WEIGHT"))}
            let f=Self::c4at_features(&p,e,*r)?;
            for j in 0..18{v[j]+=n*f[j];}
        }}Ok(v)
    }
    fn c4at_merge_slice(p:&AtomicProvider,a:&[(f64,f64,[f64;18])],r:[f64;3],tol:f64,nfeature:usize,ret:&mut Vec<(f64,f64)>,st:&mut C4atStats)->Result<(),ForwardError>{
        if a.is_empty(){return Ok(())}
        if a.len()==1{ret.push((a[0].0,a[0].1));return Ok(())}
        let(mut n,mut u)=(0.,0.);let mut v=[0.;18];
        for &(e,w,m) in a {n+=w;u+=w*e;for j in 0..18{v[j]+=w*m[j];}}
        if n==0.{return Ok(())}
        let e=u/n;let key=Self::c4at_key(a[0].0,r);
        let class_ok=Self::c4at_key(e,r)==key&&Self::c4at_key(a[a.len()-1].0,r)==key;
        if !class_ok {st.rounded_refusals+=1;}
        let f=Self::c4at_features(p,e,r)?;
        if class_ok&&(0..nfeature).all(|j|(n*f[j]-v[j]).abs()<=tol*v[j].max(1e-300)){
            ret.push((e,n));return Ok(())
        }
        let k=a.len()/2;
        Self::c4at_merge_slice(p,&a[..k],r,tol,nfeature,ret,st)?;
        Self::c4at_merge_slice(p,&a[k..],r,tol,nfeature,ret,st)
    }
    fn c4at_compress(&self,l:&mut C4aqLane,bins:usize,nh:f64,rs:&[[f64;3]],st:&mut C4atStats)->Result<(f64,f64,f64),ForwardError>{
        if bins==0{return Ok((0.,0.,0.))}
        let(n0,u0,_)=l.inventory();let v0=Self::c4at_totals(l,rs)?;let q0=Self::av_survival(l,rs);
        if bins<20000 {self.c4as_compress(l,bins,nh)?;} else {
            let class_only=bins>=30000;let tol=10_f64.powi(-((bins-if class_only{30000}else{20000})as i32));let nfeature=if class_only{6}else{18};let p=AtomicProvider::reference();
            for (ray,r) in l.packets.iter_mut().zip(rs){
                ray.sort_by(|a,b|a.0.total_cmp(&b.0));
                let mut a=Vec::with_capacity(ray.len());
                for &(e,n) in ray.iter(){if n>0.{a.push((e,n,Self::c4at_features(&p,e,*r)?));}}
                let mut ret=Vec::with_capacity(a.len());let mut start=0;
                for j in 1..=a.len(){
                    if j==a.len()||Self::c4at_key(a[j].0,*r)!=Self::c4at_key(a[start].0,*r){
                        if j<a.len()&&Self::c4at_class(a[j].0)==Self::c4at_class(a[j-1].0){st.forecast_splits+=1;}
                        Self::c4at_merge_slice(&p,&a[start..j],*r,tol,nfeature,&mut ret,st)?;start=j;
                    }
                }
                *ray=ret;
            }
        }
        let(n,u,_)=l.inventory();let v=Self::c4at_totals(l,rs)?;let q=Self::av_survival(l,rs);
        for (x,y) in q0.iter().zip(&q) {
            let abs=(0..6).map(|i|(x[i]-y[i]).abs()).fold(0.,f64::max);
            let rel=abs/x[6].max(1e-300);
            st.survival_abs=st.survival_abs.max(abs);st.survival_rel=st.survival_rel.max(rel);
            if bins>=20000{assert!(rel<2e-12,"forecast survivor number {rel}");}
        }
        let dn=(n-n0).abs()/n0.max(1e-300);let du=(u-u0).abs()/u0.max(1e-300);
        let dg=(0..6).map(|j|(v[j]-v0[j]).abs()/v0[j].max(1e-300)).fold(0.,f64::max);
        let fg=(0..18).map(|j|(v[j]-v0[j]).abs()/v0[j].max(1e-300)).fold(0.,f64::max);
        st.forecast_feature=st.forecast_feature.max(fg);
        assert!(dn<1e-11&&du<1e-11);
        if bins>=30000 {assert!(dg<=10_f64.powi(-((bins-30000)as i32))+5e-12);}else if bins>=20000 {assert!(fg<=10_f64.powi(-((bins-20000)as i32))+5e-12);}
        Ok((dn,du,dg))
    }
    pub fn c4at_selftest(&self)->Result<String,ForwardError>{
        let p=AtomicProvider::reference();let mut groups=0;let mut refusals=0;
        for b in [13.6_f64,24.59,54.42]{
            for r in [0.9,1.,1.1]{
                let q=b/r;let rs=[1.,r,(1.+r)/2.];let es=[f64::from_bits(q.to_bits()-1),q,f64::from_bits(q.to_bits()+1)];
                let mut a=Vec::new();for(k,e)in es.iter().enumerate(){a.push((*e,(k+1)as f64,Self::c4at_features(&p,*e,rs)?));}
                let mut start=0;
                for j in 1..=a.len(){
                    if j==a.len()||Self::c4at_key(a[j].0,rs)!=Self::c4at_key(a[start].0,rs){
                        let mut ret=Vec::new();let mut st=C4atStats::default();
                        Self::c4at_merge_slice(&p,&a[start..j],rs,1e-4,18,&mut ret,&mut st)?;
                        let key=Self::c4at_key(a[start].0,rs);assert!(ret.iter().all(|q|Self::c4at_key(q.0,rs)==key));
                        let n0=a[start..j].iter().map(|q|q.1).sum::<f64>();let u0=a[start..j].iter().map(|q|q.0*q.1).sum::<f64>();
                        let n=ret.iter().map(|q|q.1).sum::<f64>();let u=ret.iter().map(|q|q.0*q.1).sum::<f64>();
                        assert!((n-n0).abs()<1e-14*n0&&(u-u0).abs()<1e-14*u0);
                        groups+=1;refusals+=st.rounded_refusals;start=j;
                    }
                }
            }
        }
        // The actual Verner provider, not the R7 inverse-cube hand model.
        let es=[13.60001,13.60003];let r=13.6/13.600019;let mut old=Vec::new();
        let a:Vec<_>=es.iter().map(|e|Ok((*e,0.5,Self::c4as_features(&p,*e)?))).collect::<Result<_,ForwardError>>()?;
        Self::c4as_merge_slice(&p,&a,1e-6,&mut old)?;assert_eq!(old.len(),1);
        let surv_ref=es.iter().filter(|e|**e*r>=13.6).count()as f64*0.5;
        let surv_old=old.iter().filter(|v|v.0*r>=13.6).map(|v|v.1).sum::<f64>();
        assert_eq!(surv_ref,0.5);assert_eq!(surv_old,1.);
        let keys:Vec<_>=es.iter().map(|e|Self::c4at_key(*e,[1.,r,r])).collect();assert_ne!(keys[0],keys[1]);
        // Actual binary64 counterexample: one direct multiplication misses a split-end cut.
        let r1=0.999155578148475_f64;let r2=0.9992420455970596_f64;let rd=r1*r2;
        let ee=[13.621818560186531_f64,13.621818560186533_f64];
        assert_eq!(Self::c4at_class(ee[0]*rd),Self::c4at_class(ee[1]*rd));
        assert_ne!(Self::c4at_key(ee[0],[1.,r1,r2]),Self::c4at_key(ee[1],[1.,r1,r2]));
        assert_eq!(Self::c4at_energies(ee[1],[1.,r1,r2])[2],13.6);
        let zero=Self::c4at_features(&p,1.,[1.,1.,1.])?;assert!(zero.iter().all(|v|*v==0.));
        assert_eq!(Self::c4at_class(101.),3);assert!(Self::c4at_features(&p,101.,[1.,1.,1.])?.iter().all(|v|v.is_finite()));
        assert!(Self::c4at_features(&p,14.,[1.,0.,1.]).is_err());
        Ok(format!("{{\"status\":\"ACTUAL_PROVIDER_SELFTEST_PASS\",\"cut_adjacent_groups\":{groups},\"rounded_refusals\":{refusals},\"current_merge_survival\":{surv_old},\"reference_survival\":{surv_ref},\"forecast_separates\":true,\"sequential_rounding_regression\":true}}"))
    }
}

impl Driver{
 fn av_survival(l:&C4aqLane,rs:&[[f64;3]])->Vec<[f64;7]>{
  l.packets.iter().zip(rs).map(|(ray,r)|{
   let mut a=[0.;7];
   for &(e,n) in ray{
    let v=Self::c4at_energies(e,*r);
    a[6]+=n;
    for j in 0..2{for (k,b) in [13.6,24.59,54.42].iter().enumerate(){if v[j+1]>=*b{a[3*j+k]+=n;}}}
   }a
  }).collect()
 }
 // Two positive Gaussian nodes per threshold-separated source cell.
 fn av_g2(lo:f64,hi:f64,kt:f64,steps:usize)->[(f64,f64);2]{
  let mid=(lo+hi)*0.5;let half=(hi-lo)*0.5;
  let mut p=[0.;4];let mut vals=Vec::with_capacity(steps+1);
  for i in 0..=steps{
   let t=-1.+2.*i as f64/steps as f64;let e=mid+half*t;
   let c=if i==0||i==steps{1.}else if i%2==0{2.}else{4.};
   let w=c*e*e/(e/kt).exp_m1();vals.push((t,w));p[0]+=w;p[1]+=w*t;
  }
  let m=p[1]/p[0];let v=vals.iter().map(|(t,w)|w*(t-m).powi(2)).sum::<f64>()/p[0];
  let c=vals.iter().map(|(t,w)|w*(t-m).powi(3)).sum::<f64>()/p[0];
  assert!(v>0.);let d=m+c/v;let r=((m-d)*0.5).hypot(v.sqrt());let z1=(m+d)*0.5-r;let z2=(m+d)*0.5+r;
  let a=(z2-m)/(z2-z1);assert!(a>0.&&a<1.&&z1>-1.&&z2<1.);
  for k in 0..=3{
   let direct=vals.iter().map(|(t,w)|w*t.powi(k)).sum::<f64>()/p[0];
   assert!((a*z1.powi(k)+(1.-a)*z2.powi(k)-direct).abs()<2e-13);
  }
  let mass=p[0]*(hi-lo)/(3.*steps as f64);
  [(mid+half*z1,mass*a),(mid+half*z2,mass*(1.-a))]
 }
 pub fn av_gauss_source(&self,out:&mut impl Write)->Result<(),ForwardError>{
  let p=AtomicProvider::reference();let c=HHeModel::controlled_fixture();let kt=c.kb_erg_k/c.ev_erg*50000.;
  let phi=|e:f64|->Result<[f64;9],ForwardError>{let f=Self::c4as_features(&p,e)?;Ok([e,e*e,e*e*e,f[0],f[1],f[2],f[3],f[4],f[5]])};
  let emit=|out:&mut dyn Write,lane:&str,sub:usize,ns:usize,nodes:&[(f64,f64)]|->Result<(),ForwardError>{
   let n=nodes.iter().map(|v|v.1).sum::<f64>();let mut x=[0.;9];
   for &(e,w) in nodes{assert!(w>0.);let f=phi(e)?;for j in 0..9{x[j]+=w*f[j];}}
   write!(out,"{lane},{sub},{ns},{},{n:.17e}",nodes.len()).map_err(ioerr)?;
   for a in x{write!(out,",{:.17e}",a/n).map_err(ioerr)?;}writeln!(out).map_err(ioerr)?;Ok(())
  };
  let edges=[13.6_f64,24.59,54.42,100.];
  for sub in [8,16,32,64,128]{
   let src=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,2*sub,self.config.n_mu)?;
   let cells:Vec<_>=src.spectral_cells.iter().map(|q|(q.energy_ev,q.photon_fraction)).collect();
   emit(out,"native_mean",2*sub,0,&cells)?;
   for steps in [128,256]{
    let mut nodes=Vec::new();
    for e in edges.windows(2){
     for j in 0..sub{
      let l=if j==0{e[0]}else{e[0]*(e[1]/e[0]).powf(j as f64/sub as f64)};
      let h=if j+1==sub{e[1]}else{e[0]*(e[1]/e[0]).powf((j+1)as f64/sub as f64)};
      nodes.extend(Self::av_g2(l,h,kt,steps));
     }
    }
    emit(out,"gauss2",sub,steps,&nodes)?;
   }
  }
  // Independent midpoint reference, threshold-split.
  for sub in [32768,65536,131072]{
   let mut nodes=Vec::new();
   for e in edges.windows(2){let h=(e[1]-e[0])/sub as f64;
    for j in 0..sub{let x=e[0]+h*(j as f64+0.5);nodes.push((x,h*x*x/(x/kt).exp_m1()));}
   }emit(out,"midpoint",sub,0,&nodes)?;
  }
  Ok(())
 }
}

impl Driver {
 fn av_source(&self,sub:usize)->Result<AxbiSource,ForwardError>{
  if sub<10000{return AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,sub,self.config.n_mu)}
  let n=sub-10000;assert!(n>0&&n<=512);
  let mut s=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,2*n,self.config.n_mu)?;
  let c=HHeModel::controlled_fixture();let kt=c.kb_erg_k/c.ev_erg*50000.;
  let edges=[13.6_f64,24.59,54.42,100.];let mut cells=Vec::new();let mut norm=0.;
  for e in edges.windows(2){
   for j in 0..n{
    let l=if j==0{e[0]}else{e[0]*(e[1]/e[0]).powf(j as f64/n as f64)};
    let h=if j+1==n{e[1]}else{e[0]*(e[1]/e[0]).powf((j+1)as f64/n as f64)};
    for (energy,weight) in Self::av_g2(l,h,kt,256){
     assert!(energy>l&&energy<h&&weight>0.);norm+=weight;
     cells.push(crate::axbi_sources::SpectralCell{lower_ev:l,upper_ev:h,energy_ev:energy,photon_fraction:weight});
    }
   }
  }
  for cell in &mut cells{cell.photon_fraction/=norm;}
  assert_eq!(cells.len(),6*n);
  assert!((cells.iter().map(|v|v.photon_fraction).sum::<f64>()-1.).abs()<1e-12);
  s.spectral_cells=cells;
  Ok(s)
 }
}

impl Driver{
 fn ay_photon(n:f64,tau:f64,mode:usize,injected:bool)->Result<(f64,f64),ForwardError>{
  if !n.is_finite()||!tau.is_finite()||n<0.||tau<0.{return Err(err("C4AY_PHOTON_DOMAIN"))}
  if mode==2{
   if tau>2.{return Err(err("C4AY_MIDPOINT_OPTICAL_DEPTH"))}
   return Ok((n*(1.-tau/2.)/(1.+tau/2.),n/(1.+tau/2.)));
  }
  assert_eq!(mode,3);
  let(p1,p2)=if tau<1e-3{
   let t=tau;let t2=t*t;let t3=t2*t;let t4=t3*t;
   (1.-t/2.+t2/6.-t3/24.+t4/120.,0.5-t/6.+t2/24.-t3/120.+t4/720.)
  }else{let p=-(-tau).exp_m1()/tau;(p,(1.-p)/tau)};
  let(end,avg)=if injected{(n*p1,n*p2)}else{(n*(-tau).exp(),n*p1)};
  if end<0.||avg<0.||(end+tau*avg-n).abs()>3e-13*n.max(1e-300){return Err(err("C4AY_PHOTON_EVENT"))}
  Ok((end,avg))
 }
    fn ay_evaluate(
        &self,
        old: &DriverState,
        unknown: [f64; 4],
        dt: f64,
        counter: &mut usize, mode:usize, injected:&[bool],
    ) -> Result<([f64; 4], Vec<f64>, IgmPointRhs), ForwardError> {
        let _ax11_time = self.ax11_timer("evaluate_inclusive");
        if *counter >= self.config.max_rhs {
            return Err(err("AXBI_RHS_CAP"));
        }
        *counter += 1;
        // Check the actual endpoint first, then evaluate the midpoint gas.
        let _end = IgmGasState::new([unknown[0],unknown[1],unknown[2]],w_ev_per_h_to_erg(unknown[3])?)?;
        let gas=IgmGasState::new(std::array::from_fn(|i|0.5*(unknown[i]+old.gas.fractions[i])),
            w_ev_per_h_to_erg(0.5*(unknown[3]+w_erg_per_h_to_ev(old.gas.w_erg_per_h)?))?)?;
        assert_eq!(injected.len(),old.photons.len());
        let nh = self.n_h0_cm3 / old.a.powi(3);
        let nhe = self.n_he0_cm3 / old.a.powi(3);
        let [x, y, z] = gas.fractions;
        let absorbers = [nh * (1.0 - x), nhe * (1.0 - y - z), nhe * y];
        let c = HHeModel::controlled_fixture();
        let ne = self.energies.len();
        let mut stocks = Vec::with_capacity(old.photons.len());
        let mut photo = IgmPhotoInput::default();
        for (j, &nstar) in old.photons.iter().enumerate() {
            let i = j % ne;
            let opacity = (0..3)
                .map(|k| absorbers[k] * self.signature[i][k])
                .sum::<f64>();
            let tau=dt*c.c_cm_s*opacity;
            let (end,n)=Self::ay_photon(nstar,tau,mode,injected[j])?;
            stocks.push(end);
            for k in 0..3 {
                let rate = c.c_cm_s * nh * self.signature[i][k] * n;
                photo.gamma_s[k] += rate;
                if rate != 0.0 {
                    if self.energies[i] < c.threshold_ev[k] {
                        return Err(err("AXBI_THRESHOLD_OWNERSHIP"));
                    }
                    photo.heat_erg_per_absorber_s[k] +=
                        rate * (self.energies[i] - c.threshold_ev[k]) * c.ev_erg;
                }
            }
        }
        let point = AxbiProvider.point(&gas, nh, nhe, 0.0, 2.7255 / old.a, photo)?;
        let mut residual = [0.0; 4];
        for i in 0..3 {
            residual[i] = unknown[i] - old.gas.fractions[i] - dt * point.rhs.fraction_dt[i];
        }
        residual[3] = unknown[3]
            - w_erg_per_h_to_ev(old.gas.w_erg_per_h)?
            - dt * point.rhs.w_dt_erg_per_h_s / c.ev_erg;
        for &r in &residual {
            f(r)?;
        }
        Ok((residual, stocks, point.rhs))
    }
    fn ay_chemical_stage(
        &self,
        s: &mut DriverState,
        dt: f64,
        counter: &mut usize, mode:usize, injected:&[bool],
    ) -> Result<(), ForwardError> {
        let _ax11_time = self.ax11_timer("chemical_stage_inclusive");
        if !dt.is_finite() || dt <= 0.0 {
            return Err(err("AXBI_STAGE_DT"));
        }
        let old = s.clone();
        let old_w = w_erg_per_h_to_ev(old.gas.w_erg_per_h)?;
        let mut x = [
            old.gas.fractions[0],
            old.gas.fractions[1],
            old.gas.fractions[2],
            old_w,
        ];
        for _ in 0..50 {
            let (residual, stocks, rhs) = self.ay_evaluate(&old, x, dt, counter,mode,injected)?;
            let norm = self.norm(residual, old_w, x[3]);
            if norm <= 1e-11 {
                let nh = self.n_h0_cm3 / old.a.powi(3);
                let c = HHeModel::controlled_fixture();
                let nold = old.photons.iter().sum::<f64>();
                let nnew = stocks.iter().sum::<f64>();
                let events = rhs.photo_events_cm3_s.map(|e| e * dt / nh);
                let event_total = events.iter().sum::<f64>();
                if (nold - nnew - event_total).abs() > 1e-10 * old.ledgers.source_n.max(1.0) {
                    return Err(err("AXBI_ABSORPTION_LEDGER"));
                }
                s.gas = IgmGasState::new([x[0], x[1], x[2]], w_ev_per_h_to_erg(x[3])?)?;
                s.photons = stocks;
                s.ledgers.absorbed_n += event_total;
                for k in 0..3 {
                    s.ledgers.photo_events[k] += events[k];
                    s.ledgers.rr_events[k] += rhs.rr_events_cm3_s[k] * dt / nh;
                    s.ledgers.ci_events[k] += rhs.ci_events_cm3_s[k] * dt / nh;
                    s.ledgers.ci_floor_events[k] += rhs.ci_floor_events_cm3_s[k] * dt / nh;
                }
                s.ledgers.dr_events += rhs.dr_events_cm3_s * dt / nh;
                s.ledgers.ce_cap_ev +=
                    rhs.ce_cap_cooling_erg_cm3_s.iter().sum::<f64>() * dt / (nh * c.ev_erg);
                s.ledgers.excluded_dr_ev +=
                    rhs.excluded_dr_cooling_erg_cm3_s * dt / (nh * c.ev_erg);
                s.ledgers.escaped_u += rhs.escape_erg_cm3_s * dt / (nh * c.ev_erg);
                s.ledgers.cmb_input += rhs.cmb_to_gas_erg_cm3_s * dt / (nh * c.ev_erg);
                s.max_newton_residual = s.max_newton_residual.max(norm);
                return Ok(());
            }
            let mut jac = [[0.0; 4]; 4];
            for j in 0..4 {
                let delta = 1e-7 * x[j].abs().max(if j == 3 { 1e-6 } else { 1e-4 });
                let mut xp = x;
                xp[j] += delta;
                let trial = self.ay_evaluate(&old, xp, dt, counter,mode,injected);
                let (rp, sign) = match trial {
                    Ok((r, _, _)) => (r, 1.0),
                    Err(_) => {
                        xp = x;
                        xp[j] -= delta;
                        let (r, _, _) = self.ay_evaluate(&old, xp, dt, counter,mode,injected)?;
                        (r, -1.0)
                    }
                };
                for i in 0..4 {
                    jac[i][j] = (rp[i] - residual[i]) / (sign * delta);
                }
            }
            let direction = solve4(jac, residual.map(|r| -r))?;
            let mut alpha = 1.0;
            let mut accepted = None;
            for _ in 0..40 {
                let trial = std::array::from_fn(|i| x[i] + alpha * direction[i]);
                if let Ok((r, _, _)) = self.ay_evaluate(&old, trial, dt, counter,mode,injected) {
                    if self.norm(r, old_w, trial[3]) < norm {
                        accepted = Some(trial);
                        break;
                    }
                }
                alpha *= 0.5;
            }
            x = accepted.ok_or(err("AXBI_NEWTON_LINESEARCH"))?;
        }
        Err(err("AXBI_NEWTON_ITERATIONS"))
    }

}

#[derive(Clone)]
struct AzState {
 s:DriverState,l:C4aqLane,forecast:C4atStats,
 max_dn:f64,max_du:f64,max_dg:f64,max_stock_err:f64,max_count:usize,nr_res:f64,max_tau:f64,
}
impl Driver {
 fn az_init(&self,s:&DriverState,sub:usize)->Result<AzState,ForwardError>{
  let mut s=s.clone();s.max_newton_residual=0.;
  let ne=self.energies.len();let nr=self.source.angular_cells.len();
  let packets=(0..nr).map(|k|self.energies.iter().enumerate().filter_map(|(i,e)|{let n=s.photons[k*ne+i];if n>0.{Some((*e,n))}else{None}}).collect()).collect();
  let l=C4aqLane{name:"ba".into(),sub,exponential:false,source:self.av_source(sub)?,packets,ledger:Default::default()};
  Ok(AzState{s,l,forecast:Default::default(),max_dn:0.,max_du:0.,max_dg:0.,max_stock_err:0.,max_count:0,nr_res:0.,max_tau:0.})
 }
 fn az_step(&self,old:&AzState,end:f64,mode:usize,bins:usize,chem:&mut Driver,counter:&mut usize)->Result<AzState,ForwardError>{
  assert!(end>old.s.a);let AzState{mut s,mut l,mut forecast,mut max_dn,mut max_du,mut max_dg,mut max_stock_err,mut max_count,mut nr_res,mut max_tau}=old.clone();
  let nr=self.source.angular_cells.len();let c=HHeModel::controlled_fixture();let provider=AtomicProvider::reference();
  let mid=(s.a*end).sqrt();let dt=self.background.point_at_scale(end)?.time_s-self.background.point_at_scale(s.a)?.time_s;
            let r1=self.c4aq_ratios(s.a,mid)?;let r2=self.c4aq_ratios(mid,end)?;let weights=self.c4aq_weights(mid)?;let rate=self.source.at_redshift(1./mid-1.)?.per_h_s;
            let rs:Vec<[f64;3]>=(0..nr).map(|j|[1.,r1[j],r2[j]]).collect();
            let (dn,du,dg)=self.c4at_compress(&mut l,bins,self.n_h0_cm3/s.a.powi(3),&rs,&mut forecast)?;
            max_dn=max_dn.max(dn);max_du=max_du.max(du);max_dg=max_dg.max(dg);
            l.redshift(&r1);self.c4ar_gas_map(&mut s,mid)?;
            let pre_count:Vec<usize>=l.packets.iter().map(|r|r.len()).collect();
            let split_source=mode==1||mode==2;
            l.inject(rate,if split_source{dt/2.}else{dt},&weights);
            // Flatten packets once per stage, exact native chemistry solver with a new energy/signature array.
            chem.energies.clear();chem.signature.clear();s.photons.clear();
            let mut injected=Vec::new();
            for (k,ray) in l.packets.iter().enumerate(){for (j,&(e,n)) in ray.iter().enumerate(){
                chem.energies.push(e);s.photons.push(n);injected.push(j>=pre_count[k]);
                chem.signature.push([provider.cross_section(Absorber::HI,e)?,provider.cross_section(Absorber::HeI,e)?,provider.cross_section(Absorber::HeII,e)?]);
            }}
            let before=s.photons.clone();let before_ev=s.ledgers.photo_events;let before_gas=s.gas.fractions;
            if mode<2{chem.chemical_stage(&mut s,dt,counter)?;}else{chem.ay_chemical_stage(&mut s,dt,counter,mode,&injected)?;}
            let nh=self.n_h0_cm3/mid.powi(3);let nhe=self.n_he0_cm3/mid.powi(3);
            let [x,y,z]=if mode<2{s.gas.fractions}else{std::array::from_fn(|i|0.5*(s.gas.fractions[i]+before_gas[i]))};
            let abs=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let mut evs=[0.;3];let mut index=0;
            for ray in &mut l.packets{for(e,n) in ray.iter_mut(){
                let sig=chem.signature[index];let op=(0..3).map(|k|abs[k]*sig[k]).sum::<f64>();
                let tau=dt*c.c_cm_s*op;max_tau=max_tau.max(tau);
                let(nn,mean)=if mode<2{let z=before[index]/(1.+tau);(z,z)}else{Self::ay_photon(before[index],tau,mode,injected[index])?};
                assert_eq!(nn.to_bits(),s.photons[index].to_bits());
                max_stock_err=max_stock_err.max((nn-s.photons[index]).abs());*n=nn;
                for k in 0..3{
                    let v=dt*c.c_cm_s*abs[k]*sig[k]*mean;evs[k]+=v;l.ledger.events[k]+=v;l.ledger.absorbed_u+=v* *e;l.ledger.heat+=v*(*e-c.threshold_ev[k]);
                }
                index+=1;
            }}
            for k in 0..3{nr_res=nr_res.max((evs[k]-(s.ledgers.photo_events[k]-before_ev[k])).abs());}
            max_count=max_count.max(index);
            if split_source{l.inject(rate,dt/2.,&weights);}
            l.redshift(&r2);self.c4ar_gas_map(&mut s,end)?;

  Ok(AzState{s,l,forecast,max_dn,max_du,max_dg,max_stock_err,max_count,nr_res,max_tau})
 }
 fn az_observables(&self,s:&AzState)->Result<[f64;10],ForwardError>{
  let nh=self.n_h0_cm3/s.s.a.powi(3);let eos=s.s.gas.eos(nh,self.n_he0_cm3/s.s.a.powi(3))?;
  let(n,u,_)=s.l.inventory();let g=s.l.rate(nh)?;
  Ok([s.s.gas.fractions[0],s.s.gas.fractions[1],s.s.gas.fractions[2],w_erg_per_h_to_ev(s.s.gas.w_erg_per_h)?,eos.temperature_k,n,u,g[0],g[1],g[2]])
 }
 fn az_indicator(a:[f64;10],b:[f64;10])->[f64;2]{
  let floors=[1e-5,1e-5,1e-5,1e-6,1.,1e-8,1e-8,1e-25,1e-25,1e-25];
  let e: [f64;10]=std::array::from_fn(|i|(a[i]-b[i]).abs()/b[i].abs().max(floors[i]));
  let gas=e[..5].iter().copied().fold(0.,f64::max);let stock=e[5..].iter().copied().fold(0.,f64::max);
  [gas,stock]
 }
 fn az_factor(e:f64,tol:f64,p:f64)->f64{
  if e==0.{2.}else if !e.is_finite()||e<0.{0.25}else{(0.85*(tol/e).powf(1./(p+1.))).clamp(0.25,2.)}
 }
 pub fn az_run(&self,initial:&DriverState,case:&str,mode:usize,policy:usize,tol:f64,radtol:f64,eventtol:f64,split:usize,sub:usize,nmu:usize,bins:usize,out:&mut impl Write,trials:&mut impl Write)->Result<(),ForwardError>{
  let timer=Instant::now();let to=(initial.a*(initial.next_dln_a*65536.).exp()).min(1./(1.+self.config.end_zbar));let ln=(to/initial.a).ln();
  let grid=1usize<<20;let mut pos=0usize;let mut h=grid/if policy==0{split}else{128};
  assert!(h>0&&grid%h==0);let endpoint=|p:usize|if p==grid{to}else{initial.a*(ln*p as f64/grid as f64).exp()};
  let mut s=self.az_init(initial,sub)?;let mut ray_driver=self.clone();let old_nr=self.source.angular_cells.len();
  if nmu!=old_nr {
    let fine=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,16,nmu)?;
    for c in &mut ray_driver.source.angular_cells{c.count_fraction=0.;}
    ray_driver.source.angular_cells.extend(fine.angular_cells);s.l.packets.extend((0..nmu).map(|_|Vec::new()));
  }
  assert_eq!(ray_driver.source.angular_cells.len(),s.l.packets.len());
  let total_dt=self.background.point_at_scale(to)?.time_s-self.background.point_at_scale(initial.a)?.time_s;
  let total_src=self.source.at_redshift(1./(initial.a*to).sqrt()-1.)?.per_h_s*total_dt;
  let source_mean=s.l.source.spectral_cells.iter().map(|c|c.photon_fraction*c.energy_ev).sum::<f64>();
  let mut chem=self.clone();let mut counter=0;let mut accepted=0;let mut reject=0;let mut refused=0;let mut trial_starts=0;let mut local_max=0_f64;let mut stock_max=0_f64;
  let (n0,u0,_)=s.l.inventory();let name=format!("{}_p{}_s{}_g{:.1e}_r{:.1e}_e{:.1e}_q{}_mu{}_b{}",if mode==0{"be"}else{"fit"},policy,split,tol,radtol,eventtol,sub,nmu,bins);
  while pos<grid {
   if trial_starts>196608||counter>3_000_000||timer.elapsed().as_secs_f64()>200. {return Err(err("C4AZ_DIAGNOSTIC_CAP"))}
   let oldpos=pos;let hh=h.min(grid-pos);let end=endpoint(pos+hh);assert!(end>s.s.a);
   if policy==0 {
    trial_starts+=1;s=ray_driver.az_step(&s,end,mode,bins,&mut chem,&mut counter)?;pos+=hh;accepted+=1;
   }else{
    assert!(hh>=2&&hh%2==0);let mid=endpoint(pos+hh/2);
    let before=counter;let before_ob=self.az_observables(&s)?;let before_ledger=(s.l.ledger.source_n,s.l.ledger.source_u,s.l.ledger.boundary_n,s.l.ledger.events,s.s.ledgers.photo_events);
    let run=(||{
      trial_starts+=1;let full=ray_driver.az_step(&s,end,mode,bins,&mut chem,&mut counter)?;
      trial_starts+=1;let a=ray_driver.az_step(&s,mid,mode,bins,&mut chem,&mut counter)?;
      trial_starts+=1;let half=ray_driver.az_step(&a,end,mode,bins,&mut chem,&mut counter)?;
      let ee=Self::az_indicator(self.az_observables(&full)?,self.az_observables(&half)?);
      let ev=((full.l.ledger.events[0]-half.l.ledger.events[0]).abs()/total_src.max(1e-20))
             .max((full.l.ledger.heat-half.l.ledger.heat).abs()/(total_src*source_mean).max(1e-20));
      let score=if policy==1{ee[0]/tol}else{(ee[0]/tol).max(ee[1]/radtol)};
      let score=if policy==4{score.max(ev/eventtol)}else{score};
      Ok::<_,ForwardError>((half,[score,ee[0],ee[1],ev]))
    })();
    let(mut e,mut eg,mut es,mut ee0,mut ok,mut status)=(f64::NAN,f64::NAN,f64::NAN,f64::NAN,false,"REFUSED");
    match run{
     Ok((half,ee))=>{e=ee[0];eg=ee[1];es=ee[2];ee0=ee[3];if e.is_finite()&&e<=1. {s=half;pos+=hh;accepted+=1;local_max=local_max.max(e);stock_max=stock_max.max(es);ok=true;status="ACCEPT";}else{reject+=1;status="REJECT";}},
     Err(_)=>{reject+=1;refused+=1;}
    }
    if !ok {assert_eq!(pos,oldpos);assert_eq!(before_ob,self.az_observables(&s)?);assert_eq!(before_ledger,(s.l.ledger.source_n,s.l.ledger.source_u,s.l.ledger.boundary_n,s.l.ledger.events,s.s.ledgers.photo_events));}
    writeln!(trials,"{case},{name},{oldpos},{hh},{status},{:.17e},{:.17e},{:.17e},{:.17e},{},{}",e,eg,es,ee0,counter-before,counter).map_err(ioerr)?;
    if !ok {if hh<=2{return Err(err("C4AZ_MIN_STEP"));}h=hh/2;}else{
     let f=Self::az_factor(e,1.,if mode==0{1.}else{2.});
     h=if f>=1.7{(hh*2).min(grid/8)}else if f<0.75{(hh/2).max(2)}else{hh};
     // Keep next step aligned to dyadic grid and even for half trials.
     while pos<grid && (h>grid-pos||pos%h!=0){h/=2;}if pos<grid{assert!(h>=2);}
    }
   }
  }
  assert_eq!(s.s.a.to_bits(),to.to_bits());
  let obs=self.az_observables(&s)?;let(n,u,k)=s.l.inventory();let a=&s.l.ledger;
  let absorbed=s.s.ledgers.absorbed_n-initial.ledgers.absorbed_n;
  let ev_native=std::array::from_fn::<f64,3,_>(|k|s.s.ledgers.photo_events[k]-initial.ledgers.photo_events[k]);
  let ev_err=(0..3).map(|k|(a.events[k]-ev_native[k]).abs()).fold(0.,f64::max);
  let dthermal=w_erg_per_h_to_ev(s.s.gas.w_erg_per_h)?-w_erg_per_h_to_ev(initial.gas.w_erg_per_h)?;
  let dbind=self.binding(&s.s.gas)-self.binding(&initial.gas);let esc=s.s.ledgers.escaped_u-initial.ledgers.escaped_u;let tw=s.s.ledgers.thermal_work-initial.ledgers.thermal_work;let cmb=s.s.ledgers.cmb_input-initial.ledgers.cmb_input;
  let nd=n-n0+absorbed+a.boundary_n-a.source_n;let ed=dthermal+dbind+u-u0+esc+a.boundary_u+tw+a.work-a.source_u-cmb;
  let phot_nd=n-n0+a.events.iter().sum::<f64>()+a.boundary_n-a.source_n;let phot_ud=u-u0+a.absorbed_u+a.boundary_u+a.work-a.source_u;
  let c=HHeModel::controlled_fixture();
  if nd.abs()>=1e-8*(n0+a.source_n).max(1.)||ed.abs()>=1e-8*(u0+a.source_u).max(1.){
   eprintln!("C4BA_LEDGER_REFUSED {case} {name} Ndef={:.17e} Udef={:.17e} Nlim={:.17e} Ulim={:.17e} dthermal={:.17e} dbind={:.17e} u-u0={:.17e} esc={:.17e} bu={:.17e} tw={:.17e} pw={:.17e} su={:.17e} cmb={:.17e} max_newton={:.17e} counter={}",nd,ed,1e-8*(n0+a.source_n).max(1.),1e-8*(u0+a.source_u).max(1.),dthermal,dbind,u-u0,esc,a.boundary_u,tw,a.work,a.source_u,cmb,s.s.max_newton_residual,counter);
   return Err(err("C4BA_LEDGER_REFUSED"));
  }
  assert!(phot_nd.abs()<1e-9*(n0+a.source_n));assert!(phot_ud.abs()<1e-9*(u0+a.source_u));assert!((a.absorbed_u-a.heat-(0..3).map(|k|a.events[k]*c.threshold_ev[k]).sum::<f64>()).abs()<1e-9*(u0+a.source_u));
  assert!(s.max_stock_err==0.&&s.forecast.survival_rel<2e-12&&s.l.packets.iter().flatten().all(|p|p.0>=13.6&&p.1>=0.));
  write!(out,"{case},{name},{mode},{policy},{tol:.17e},{radtol:.17e},{eventtol:.17e},{sub},{nmu},{bins},{split},{accepted},{reject},{refused},{trial_starts},{counter},{k},{}",s.max_count).map_err(ioerr)?;
  for v in [to,obs[0],obs[1],obs[2],obs[3],obs[4],n,u,obs[7],obs[8],obs[9],a.source_n,a.source_u,a.boundary_n,a.boundary_u,a.events[0],a.events[1],a.events[2],a.heat,nd,ed,phot_nd,phot_ud,ev_err,s.nr_res,s.max_tau,s.forecast.survival_rel,s.max_dn,s.max_du,s.max_dg,local_max,stock_max,total_src,source_mean,timer.elapsed().as_secs_f64()]{write!(out,",{v:.17e}").map_err(ioerr)?}
  writeln!(out).map_err(ioerr)?;Ok(())
 }
}

impl Driver{
    fn bb_chemical_stage(
        &self,
        s: &mut DriverState,
        dt: f64,
        counter: &mut usize, mode:usize, injected:&[bool],policy:usize,budget:f64,
    ) -> Result<[f64;4], ForwardError> {
        let _ax11_time = self.ax11_timer("chemical_stage_inclusive");
        if !dt.is_finite() || dt <= 0.0 {
            return Err(err("AXBI_STAGE_DT"));
        }
        let old = s.clone();
        let old_w = w_erg_per_h_to_ev(old.gas.w_erg_per_h)?;
        let c=HHeModel::controlled_fixture();let f_he=self.n_he0_cm3/self.n_h0_cm3;
        let weights=[c.threshold_ev[0],f_he*c.threshold_ev[1],f_he*(c.threshold_ev[1]+c.threshold_ev[2]),1.];
        let evaluate=|unknown:[f64;4],cnt:&mut usize|if mode==0{self.evaluate(&old,unknown,dt,cnt)}else{self.ay_evaluate(&old,unknown,dt,cnt,mode,injected)};
        let mut x = [
            old.gas.fractions[0],
            old.gas.fractions[1],
            old.gas.fractions[2],
            old_w,
        ];
        for _ in 0..50 {
            let (residual, stocks, rhs) = evaluate(x,counter)?;
            let norm = self.norm(residual, old_w, x[3]);
            let signed=(0..4).map(|i|weights[i]*residual[i]).sum::<f64>();
            let gross=(0..4).map(|i|(weights[i]*residual[i]).abs()).sum::<f64>();
            let tolerance=if policy==1{1e-13}else{1e-11};
            if norm<=tolerance && (policy!=2||gross<=budget) {
                let nh = self.n_h0_cm3 / old.a.powi(3);
                let c = HHeModel::controlled_fixture();
                let nold = old.photons.iter().sum::<f64>();
                let nnew = stocks.iter().sum::<f64>();
                let events = rhs.photo_events_cm3_s.map(|e| e * dt / nh);
                let event_total = events.iter().sum::<f64>();
                if (nold - nnew - event_total).abs() > 1e-10 * old.ledgers.source_n.max(1.0) {
                    return Err(err("AXBI_ABSORPTION_LEDGER"));
                }
                s.gas = IgmGasState::new([x[0], x[1], x[2]], w_ev_per_h_to_erg(x[3])?)?;
                s.photons = stocks;
                s.ledgers.absorbed_n += event_total;
                for k in 0..3 {
                    s.ledgers.photo_events[k] += events[k];
                    s.ledgers.rr_events[k] += rhs.rr_events_cm3_s[k] * dt / nh;
                    s.ledgers.ci_events[k] += rhs.ci_events_cm3_s[k] * dt / nh;
                    s.ledgers.ci_floor_events[k] += rhs.ci_floor_events_cm3_s[k] * dt / nh;
                }
                s.ledgers.dr_events += rhs.dr_events_cm3_s * dt / nh;
                s.ledgers.ce_cap_ev +=
                    rhs.ce_cap_cooling_erg_cm3_s.iter().sum::<f64>() * dt / (nh * c.ev_erg);
                s.ledgers.excluded_dr_ev +=
                    rhs.excluded_dr_cooling_erg_cm3_s * dt / (nh * c.ev_erg);
                s.ledgers.escaped_u += rhs.escape_erg_cm3_s * dt / (nh * c.ev_erg);
                s.ledgers.cmb_input += rhs.cmb_to_gas_erg_cm3_s * dt / (nh * c.ev_erg);
                s.max_newton_residual = s.max_newton_residual.max(norm);
                return Ok(residual);
            }
            let mut jac = [[0.0; 4]; 4];
            for j in 0..4 {
                let delta = 1e-7 * x[j].abs().max(if j == 3 { 1e-6 } else { 1e-4 });
                let mut xp = x;
                xp[j] += delta;
                let trial = evaluate(xp,counter);
                let (rp, sign) = match trial {
                    Ok((r, _, _)) => (r, 1.0),
                    Err(_) => {
                        xp = x;
                        xp[j] -= delta;
                        let (r, _, _) = evaluate(xp,counter)?;
                        (r, -1.0)
                    }
                };
                for i in 0..4 {
                    jac[i][j] = (rp[i] - residual[i]) / (sign * delta);
                }
            }
            let direction = solve4(jac, residual.map(|r| -r))?;
            let mut alpha = 1.0;
            let mut accepted = None;
            for _ in 0..40 {
                let trial = std::array::from_fn(|i| x[i] + alpha * direction[i]);
                if let Ok((r, _, _)) = evaluate(trial,counter) {
                    if self.norm(r, old_w, trial[3]) < norm {
                        accepted = Some(trial);
                        break;
                    }
                }
                alpha *= 0.5;
            }
            x = accepted.ok_or(err("AXBI_NEWTON_LINESEARCH"))?;
        }
        Err(err("AXBI_NEWTON_ITERATIONS"))
    }

 fn bb_step(&self,old:&AzState,end:f64,mode:usize,policy:usize,total_dt:f64,bins:usize,chem:&mut Driver,counter:&mut usize)->Result<(AzState,[f64;11]),ForwardError>{
  assert!(end>old.s.a);let AzState{mut s,mut l,mut forecast,mut max_dn,mut max_du,mut max_dg,mut max_stock_err,mut max_count,mut nr_res,mut max_tau}=old.clone();
  let nr=self.source.angular_cells.len();let c=HHeModel::controlled_fixture();let provider=AtomicProvider::reference();
  let mid=(s.a*end).sqrt();let dt=self.background.point_at_scale(end)?.time_s-self.background.point_at_scale(s.a)?.time_s;
            let r1=self.c4aq_ratios(s.a,mid)?;let r2=self.c4aq_ratios(mid,end)?;let weights=self.c4aq_weights(mid)?;let rate=self.source.at_redshift(1./mid-1.)?.per_h_s;
            let rs:Vec<[f64;3]>=(0..nr).map(|j|[1.,r1[j],r2[j]]).collect();
            let (dn,du,dg)=self.c4at_compress(&mut l,bins,self.n_h0_cm3/s.a.powi(3),&rs,&mut forecast)?;
            max_dn=max_dn.max(dn);max_du=max_du.max(du);max_dg=max_dg.max(dg);
            l.redshift(&r1);self.c4ar_gas_map(&mut s,mid)?;
            let pre_count:Vec<usize>=l.packets.iter().map(|r|r.len()).collect();
            let split_source=mode==1||mode==2;
            l.inject(rate,if split_source{dt/2.}else{dt},&weights);
            // Flatten packets once per stage, exact native chemistry solver with a new energy/signature array.
            chem.energies.clear();chem.signature.clear();s.photons.clear();
            let mut injected=Vec::new();
            for (k,ray) in l.packets.iter().enumerate(){for (j,&(e,n)) in ray.iter().enumerate(){
                chem.energies.push(e);s.photons.push(n);injected.push(j>=pre_count[k]);
                chem.signature.push([provider.cross_section(Absorber::HI,e)?,provider.cross_section(Absorber::HeI,e)?,provider.cross_section(Absorber::HeII,e)?]);
            }}
            let before=s.photons.clone();let before_ev=s.ledgers.photo_events;let before_gas=s.gas.fractions;
            let limit=1e-9*dt/total_dt;let before_rhs=*counter;
            let res=chem.bb_chemical_stage(&mut s,dt,counter,mode,&injected,policy,limit)?;
            let fh=self.n_he0_cm3/self.n_h0_cm3;let wt=[c.threshold_ev[0],fh*c.threshold_ev[1],fh*(c.threshold_ev[1]+c.threshold_ev[2]),1.];
            let es=(0..4).map(|i|wt[i]*res[i]).sum::<f64>();let eg=(0..4).map(|i|(wt[i]*res[i]).abs()).sum::<f64>();
            let norm=self.norm(res,w_erg_per_h_to_ev(old.s.gas.w_erg_per_h)?,w_erg_per_h_to_ev(s.gas.w_erg_per_h)?);
            let row=[end,dt,res[0],res[1],res[2],res[3],es,eg,limit,norm,(*counter-before_rhs) as f64];
            let nh=self.n_h0_cm3/mid.powi(3);let nhe=self.n_he0_cm3/mid.powi(3);
            let [x,y,z]=if mode<2{s.gas.fractions}else{std::array::from_fn(|i|0.5*(s.gas.fractions[i]+before_gas[i]))};
            let abs=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let mut evs=[0.;3];let mut index=0;
            for ray in &mut l.packets{for(e,n) in ray.iter_mut(){
                let sig=chem.signature[index];let op=(0..3).map(|k|abs[k]*sig[k]).sum::<f64>();
                let tau=dt*c.c_cm_s*op;max_tau=max_tau.max(tau);
                let(nn,mean)=if mode<2{let z=before[index]/(1.+tau);(z,z)}else{Self::ay_photon(before[index],tau,mode,injected[index])?};
                assert_eq!(nn.to_bits(),s.photons[index].to_bits());
                max_stock_err=max_stock_err.max((nn-s.photons[index]).abs());*n=nn;
                for k in 0..3{
                    let v=dt*c.c_cm_s*abs[k]*sig[k]*mean;evs[k]+=v;l.ledger.events[k]+=v;l.ledger.absorbed_u+=v* *e;l.ledger.heat+=v*(*e-c.threshold_ev[k]);
                }
                index+=1;
            }}
            for k in 0..3{nr_res=nr_res.max((evs[k]-(s.ledgers.photo_events[k]-before_ev[k])).abs());}
            max_count=max_count.max(index);
            if split_source{l.inject(rate,dt/2.,&weights);}
            l.redshift(&r2);self.c4ar_gas_map(&mut s,end)?;

  Ok((AzState{s,l,forecast,max_dn,max_du,max_dg,max_stock_err,max_count,nr_res,max_tau},row))
 }

 pub fn bb_run(&self,initial:&DriverState,case:&str,mode:usize,policy:usize,split:usize,out:&mut impl Write,stages:&mut impl Write)->Result<(),ForwardError>{
  let timer=Instant::now();let to=(initial.a*(initial.next_dln_a*65536.).exp()).min(1./(1.+self.config.end_zbar));let ln=(to/initial.a).ln();

  assert!(mode==0||mode==3);let sub=10008;let nmu=8;let bins=30006;
  let mut s=self.az_init(initial,sub)?;let mut chem=self.clone();let mut counter=0;
  let total_dt=self.background.point_at_scale(to)?.time_s-self.background.point_at_scale(initial.a)?.time_s;
  let(n0,u0,_)=s.l.inventory();let name=format!("{}_p{}_s{}",if mode==0{"be"}else{"fit"},policy,split);
  let(mut signed,mut gross,mut allocated,mut maxratio,mut maxnorm)=(0_f64,0_f64,0_f64,0_f64,0_f64);
  for i in 1..=split {
   let end=if i==split{to}else{initial.a*(ln*i as f64/split as f64).exp()};
   if timer.elapsed().as_secs_f64()>180.||counter>3_000_000{return Err(err("C4BB_CAP"))}
   let (next,row)=self.bb_step(&s,end,mode,policy,total_dt,bins,&mut chem,&mut counter)?;
   signed+=row[6];gross+=row[7];allocated+=row[8];maxratio=maxratio.max(row[7]/row[8]);maxnorm=maxnorm.max(row[9]);
   write!(stages,"{case},{name},{i}").map_err(ioerr)?;
   for x in row{write!(stages,",{x:.17e}").map_err(ioerr)?;}writeln!(stages).map_err(ioerr)?;
   s=next;
  }
  assert_eq!(s.s.a.to_bits(),to.to_bits());
  let obs=self.az_observables(&s)?;let(n,u,k)=s.l.inventory();let a=&s.l.ledger;
  let absorbed=s.s.ledgers.absorbed_n-initial.ledgers.absorbed_n;
  let dthermal=w_erg_per_h_to_ev(s.s.gas.w_erg_per_h)?-w_erg_per_h_to_ev(initial.gas.w_erg_per_h)?;
  let dbind=self.binding(&s.s.gas)-self.binding(&initial.gas);let esc=s.s.ledgers.escaped_u-initial.ledgers.escaped_u;let tw=s.s.ledgers.thermal_work-initial.ledgers.thermal_work;let cmb=s.s.ledgers.cmb_input-initial.ledgers.cmb_input;
  let nd=n-n0+absorbed+a.boundary_n-a.source_n;let ed=dthermal+dbind+u-u0+esc+a.boundary_u+tw+a.work-a.source_u-cmb;
  let phot_nd=n-n0+a.events.iter().sum::<f64>()+a.boundary_n-a.source_n;let phot_ud=u-u0+a.absorbed_u+a.boundary_u+a.work-a.source_u;
  let pass=nd.abs()<1e-8*(n0+a.source_n).max(1.)&&ed.abs()<1e-8*(u0+a.source_u).max(1.)&&phot_nd.abs()<1e-9*(n0+a.source_n)&&phot_ud.abs()<1e-9*(u0+a.source_u);
  assert!(s.max_stock_err==0.&&s.forecast.survival_rel<2e-12&&s.l.packets.iter().flatten().all(|p|p.0>=13.6&&p.1>=0.));
  assert!(policy!=2||maxratio<=1.&&gross<=allocated*(1.+1e-12));
  write!(out,"{case},{name},{mode},{policy},{split},{counter},{k},{}",if pass{1}else{0}).map_err(ioerr)?;
  for v in [to,obs[0],obs[1],obs[2],obs[3],obs[4],n,u,obs[7],obs[8],obs[9],a.source_n,a.source_u,a.boundary_n,a.boundary_u,a.events[0],a.events[1],a.events[2],a.heat,nd,ed,phot_nd,phot_ud,signed,gross,allocated,maxratio,maxnorm,ed-signed,timer.elapsed().as_secs_f64()]{write!(out,",{v:.17e}").map_err(ioerr)?;}
  writeln!(out).map_err(ioerr)?;Ok(())
 }

}
