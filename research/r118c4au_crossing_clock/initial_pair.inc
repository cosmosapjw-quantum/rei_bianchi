
#[derive(Clone,Default)]
struct C4aqLedger {
    source_n:f64,source_u:f64,boundary_n:f64,boundary_u:f64,work:f64,
    events:[f64;3],absorbed_u:f64,heat:f64,
}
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
    pub fn c4at_run(&self,initial:&DriverState,case:&str,split:usize,sub:usize,bins:usize,native:bool,out:&mut impl Write,st:&mut impl Write)->Result<(),ForwardError>{
        let timer=Instant::now();let span=1;let to=(initial.a*(initial.next_dln_a*span as f64).exp()).min(1./(1.+self.config.end_zbar));let ln=(to/initial.a).ln();
        let mut s=initial.clone();let ne=self.energies.len();let nr=self.source.angular_cells.len();let(n0,u0)=self.photon_inventory(initial);
        let mut counter=0;let source=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,sub,self.config.n_mu)?;
        let packets=(0..nr).map(|k|self.energies.iter().enumerate().filter_map(|(i,e)|{let n=s.photons[k*ne+i];if n>0.{Some((*e,n))}else{None}}).collect()).collect();
        let name=if bins==30006{"initial_current".to_string()}else if bins==40006{"initial_forecast".to_string()}else if native{"native".to_string()}else if bins==0{format!("packet_{sub}")}else if bins>=20000{format!("future_{sub}_{}",bins-20000)}else if bins>=10000{format!("rate_{sub}_{}",bins-10000)}else{format!("compressed_{sub}_{bins}")};
        let mut l=C4aqLane{name:name.clone(),sub,exponential:false,source,packets,ledger:Default::default()};
        let c=HHeModel::controlled_fixture();let provider=AtomicProvider::reference();let mut chem=self.clone();let mut max_dn=0_f64;let mut max_du=0_f64;let mut max_dg=0_f64;let mut max_stock_err=0_f64;let mut max_count=0;let mut nr_res=0_f64;let mut forecast=C4atStats::default();
        // Native checkpoint max residual is inherited; measure the diagnostic segment separately.
        s.max_newton_residual=0.;
        if bins==30006||bins==40006{
          let (pairs,merged)=self.au_initial_pairs(&mut l,initial.a,to,bins==40006)?;
          if bins==40006{forecast.forecast_splits=pairs;}
          eprintln!("INITIAL_PAIR_COUNTS {case} {name} {pairs} {merged}");
          assert!(pairs>0);
        }
        for step in 0..split{
            let end=if step+1==split{to}else{initial.a*(ln*(step+1) as f64/split as f64).exp()};
            let mid=(s.a*end).sqrt();let dt=self.background.point_at_scale(end)?.time_s-self.background.point_at_scale(s.a)?.time_s;
            if native {
                s=self.tentative(&s,end,&mut counter)?;
                let(n,u)=self.photon_inventory(&s);let eos=s.gas.eos(self.n_h0_cm3/s.a.powi(3),self.n_he0_cm3/s.a.powi(3))?;
                writeln!(st,"{case},{split},{name},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{},{}",step+1,s.a,dt,s.gas.fractions[0],s.gas.fractions[1],s.gas.fractions[2],eos.temperature_k,n,u,nr*ne,counter).map_err(ioerr)?;
                continue
            }
            let r1=self.c4aq_ratios(s.a,mid)?;let r2=self.c4aq_ratios(mid,end)?;let weights=self.c4aq_weights(mid)?;let rate=self.source.at_redshift(1./mid-1.)?.per_h_s;
            l.redshift(&r1);self.c4ar_gas_map(&mut s,mid)?;l.inject(rate,dt,&weights);
            // Flatten packets once per stage, exact native chemistry solver with a new energy/signature array.
            chem.energies.clear();chem.signature.clear();s.photons.clear();
            for ray in &l.packets{for &(e,n) in ray{
                chem.energies.push(e);s.photons.push(n);
                chem.signature.push([provider.cross_section(Absorber::HI,e)?,provider.cross_section(Absorber::HeI,e)?,provider.cross_section(Absorber::HeII,e)?]);
            }}
            let before=s.photons.clone();let before_ev=s.ledgers.photo_events;
            chem.chemical_stage(&mut s,dt,&mut counter)?;
            let nh=self.n_h0_cm3/mid.powi(3);let nhe=self.n_he0_cm3/mid.powi(3);let [x,y,z]=s.gas.fractions;let abs=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let mut evs=[0.;3];let mut index=0;
            for ray in &mut l.packets{for(e,n) in ray.iter_mut(){
                let sig=chem.signature[index];let op=(0..3).map(|k|abs[k]*sig[k]).sum::<f64>();
                let nn=before[index]/(1.+dt*c.c_cm_s*op);
                assert_eq!(nn.to_bits(),s.photons[index].to_bits());
                max_stock_err=max_stock_err.max((nn-s.photons[index]).abs());*n=nn;
                for k in 0..3{
                    let v=dt*c.c_cm_s*abs[k]*sig[k]*nn;evs[k]+=v;l.ledger.events[k]+=v;l.ledger.absorbed_u+=v* *e;l.ledger.heat+=v*(*e-c.threshold_ev[k]);
                }
                index+=1;
            }}
            for k in 0..3{nr_res=nr_res.max((evs[k]-(s.ledgers.photo_events[k]-before_ev[k])).abs());}
            max_count=max_count.max(index);
            l.redshift(&r2);self.c4ar_gas_map(&mut s,end)?;
            let next=if step+1<split{if step+2==split{to}else{initial.a*(ln*(step+2)as f64/split as f64).exp()}}else{end};
            let future_mid=(end*next).sqrt();let rm=self.c4aq_ratios(end,future_mid)?;let re=self.c4aq_ratios(future_mid,next)?;
            let rs:Vec<[f64;3]>=(0..nr).map(|j|[1.,rm[j],re[j]]).collect();
            let (dn,du,dg)=if bins>=30000{(0.,0.,0.)}else{self.c4at_compress(&mut l,bins,self.n_h0_cm3/end.powi(3),&rs,&mut forecast)?};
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
        let vals=[s.a,n0,u0,n,u,sn,su,bn,bu,pw,ev[0],ev[1],ev[2],au,heat,absorbed,dthermal,dbind,esc,tw,cmb,nd,ed,phot_nd,phot_ud,ev_err,nr_res,max_stock_err,max_dn,max_du,max_dg,s.max_newton_residual,s.gas.fractions[0],s.gas.fractions[1],s.gas.fractions[2],eos.temperature_k,g[0],g[1],g[2],timer.elapsed().as_secs_f64(),forecast.forecast_feature,forecast.forecast_splits as f64,forecast.rounded_refusals as f64];
        write!(out,"{case},{split},{name},{sub},{bins},{k},{max_count},{counter}").map_err(ioerr)?;
        for a in vals{write!(out,",{:.17e}",a).map_err(ioerr)?;}writeln!(out).map_err(ioerr)?;
        Ok(())
    }
}

#[derive(Default)]
struct C4atStats { forecast_feature:f64, forecast_splits:usize, rounded_refusals:usize }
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
    fn c4at_merge_slice(p:&AtomicProvider,a:&[(f64,f64,[f64;18])],r:[f64;3],tol:f64,ret:&mut Vec<(f64,f64)>,st:&mut C4atStats)->Result<(),ForwardError>{
        if a.is_empty(){return Ok(())}
        if a.len()==1{ret.push((a[0].0,a[0].1));return Ok(())}
        let(mut n,mut u)=(0.,0.);let mut v=[0.;18];
        for &(e,w,m) in a {n+=w;u+=w*e;for j in 0..18{v[j]+=w*m[j];}}
        if n==0.{return Ok(())}
        let e=u/n;let key=Self::c4at_key(a[0].0,r);
        let class_ok=Self::c4at_key(e,r)==key&&Self::c4at_key(a[a.len()-1].0,r)==key;
        if !class_ok {st.rounded_refusals+=1;}
        let f=Self::c4at_features(p,e,r)?;
        if class_ok&&(0..18).all(|j|(n*f[j]-v[j]).abs()<=tol*v[j].max(1e-300)){
            ret.push((e,n));return Ok(())
        }
        let k=a.len()/2;
        Self::c4at_merge_slice(p,&a[..k],r,tol,ret,st)?;
        Self::c4at_merge_slice(p,&a[k..],r,tol,ret,st)
    }
    fn c4at_compress(&self,l:&mut C4aqLane,bins:usize,nh:f64,rs:&[[f64;3]],st:&mut C4atStats)->Result<(f64,f64,f64),ForwardError>{
        if bins==0{return Ok((0.,0.,0.))}
        let(n0,u0,_)=l.inventory();let v0=Self::c4at_totals(l,rs)?;
        if bins<20000 {self.c4as_compress(l,bins,nh)?;} else {
            let tol=10_f64.powi(-((bins-20000)as i32));let p=AtomicProvider::reference();
            for (ray,r) in l.packets.iter_mut().zip(rs){
                ray.sort_by(|a,b|a.0.total_cmp(&b.0));
                let mut a=Vec::with_capacity(ray.len());
                for &(e,n) in ray.iter(){if n>0.{a.push((e,n,Self::c4at_features(&p,e,*r)?));}}
                let mut ret=Vec::with_capacity(a.len());let mut start=0;
                for j in 1..=a.len(){
                    if j==a.len()||Self::c4at_key(a[j].0,*r)!=Self::c4at_key(a[start].0,*r){
                        if j<a.len()&&Self::c4at_class(a[j].0)==Self::c4at_class(a[j-1].0){st.forecast_splits+=1;}
                        Self::c4at_merge_slice(&p,&a[start..j],*r,tol,&mut ret,st)?;start=j;
                    }
                }
                *ray=ret;
            }
        }
        let(n,u,_)=l.inventory();let v=Self::c4at_totals(l,rs)?;
        let dn=(n-n0).abs()/n0.max(1e-300);let du=(u-u0).abs()/u0.max(1e-300);
        let dg=(0..6).map(|j|(v[j]-v0[j]).abs()/v0[j].max(1e-300)).fold(0.,f64::max);
        let fg=(0..18).map(|j|(v[j]-v0[j]).abs()/v0[j].max(1e-300)).fold(0.,f64::max);
        st.forecast_feature=st.forecast_feature.max(fg);
        assert!(dn<1e-11&&du<1e-11);
        if bins>=20000 {assert!(fg<=10_f64.powi(-((bins-20000)as i32))+5e-12);}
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
                        Self::c4at_merge_slice(&p,&a[start..j],rs,1e-4,&mut ret,&mut st)?;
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

impl Driver {
    fn au_ratios(&self,from:f64,to:f64)->Result<Vec<f64>,ForwardError>{
        let g0=self.background.point_at_scale(from)?.geometry()?;
        let g1=self.background.point_at_scale(to)?.geometry()?;
        (0..self.source.angular_cells.len()).map(|k|{
            let l=self.ray(k,from)?;let q=l.pullback(&g0,&g1)?;
            Ok(q.energy_ev/l.energy_ev)
        }).collect()
    }
    fn au_class(e:f64)->usize{[13.6,24.59,54.42].iter().filter(|&&b|e>=b).count()}
    fn au_key(e:f64,r1:f64,r2:f64)->[usize;3]{
        let m=e*r1;[Self::au_class(e),Self::au_class(m),Self::au_class(m*r2)]
    }
    fn au_features(p:&AtomicProvider,e:f64)->Result<[f64;6],ForwardError>{
        let chi=HHeModel::controlled_fixture().threshold_ev;
        let s=[p.cross_section(Absorber::HI,e)?,p.cross_section(Absorber::HeI,e)?,p.cross_section(Absorber::HeII,e)?];
        Ok([s[0],s[1],s[2],s[0]*(e-chi[0]),s[1]*(e-chi[1]),s[2]*(e-chi[2])])
    }
    fn au_pair(p:&AtomicProvider,a:(f64,f64),b:(f64,f64),eps:f64)->Result<bool,ForwardError>{
        let (e,n)=a;let (f,m)=b;
        if Self::au_class(e)!=Self::au_class(f)||n<=0.||m<=0.{return Ok(false)}
        let x=(e*n+f*m)/(n+m);
        let (v,w,u)=(Self::au_features(p,e)?,Self::au_features(p,f)?,Self::au_features(p,x)?);
        Ok(Self::au_class(x)==Self::au_class(e)&&(0..6).all(|j|{
            let target=n*v[j]+m*w[j];
            ((n+m)*u[j]-target).abs()<=eps*target.abs().max(1e-300)
        }))
    }
    pub fn au_probe(&self,s:&DriverState,case:&str,out:&mut impl Write)->Result<(),ForwardError>{
        let p=AtomicProvider::reference();let ne=self.energies.len();
        let fesc=self.config.escape_fraction;
        for sub in [16,128] {
            let src=AxbiSource::new(self.n_h0_cm3,fesc,sub,self.config.n_mu)?;
            for span in [1,16,256,4096,65536]{
                let end=(s.a*(s.next_dln_a*span as f64).exp()).min(1./(1.+self.config.end_zbar));
                let mid=(s.a*end).sqrt();let r1=self.au_ratios(s.a,mid)?;let r2=self.au_ratios(mid,end)?;
                for label in ["stock","source"] {
                    if label=="stock"&&sub!=16{continue}
                    for eps in [1e-4,1e-6,1e-8]{
                        let(mut pairs,mut split,mut eligible,mut both)=(0,0,0,0);
                        let mut cross_weight=0.;
                        for k in 0..r1.len(){
                            let mut packets:Vec<(f64,f64)>=if label=="stock"{
                                self.energies.iter().enumerate().filter_map(|(j,e)|{
                                  let n=s.photons[k*ne+j];if n>0.{Some((*e,n))}else{None}
                                }).collect()
                            }else{src.spectral_cells.iter().map(|c|(c.energy_ev,c.photon_fraction)).collect()};
                            packets.sort_by(|a,b|a.0.total_cmp(&b.0));
                            for v in packets.windows(2){
                                let a=v[0];let b=v[1];if Self::au_class(a.0)!=Self::au_class(b.0){continue}
                                pairs+=1;let changes=Self::au_key(a.0,r1[k],r2[k])!=Self::au_key(b.0,r1[k],r2[k]);
                                let ok=Self::au_pair(&p,a,b,eps)?;
                                if changes{split+=1;cross_weight+=a.1.min(b.1)}
                                if ok{eligible+=1;if changes{both+=1}}
                            }
                        }
                        writeln!(out,"{case},{label},{sub},{span},{eps:.1e},{:.17e},{:.17e},{pairs},{split},{eligible},{both},{cross_weight:.17e}",s.a,end).map_err(ioerr)?;
                    }
                }
            }
        }
        Ok(())
    }
    pub fn au_source_moments(&self,out:&mut impl Write)->Result<(),ForwardError>{
        let p=AtomicProvider::reference();let c=HHeModel::controlled_fixture();
        let kt=c.kb_erg_k/c.ev_erg*50000.;
        let phi=|e:f64| -> Result<[f64;8],ForwardError>{
            let f=Self::au_features(&p,e)?;
            Ok([e,e*e,f[0],f[1],f[2],f[3],f[4],f[5]])
        };
        for sub in [16,32,64,128,256,1024]{
            let src=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,sub,self.config.n_mu)?;
            let(mut sum,mut v)=(0.,[0.;8]);
            for cell in &src.spectral_cells{
                let w=cell.photon_fraction;let f=phi(cell.energy_ev)?;sum+=w;
                for j in 0..8{v[j]+=w*f[j]}
            }
            write!(out,"native,{sub},{sum:.17e}").map_err(ioerr)?;
            for a in v{write!(out,",{a:.17e}").map_err(ioerr)?}writeln!(out).map_err(ioerr)?;
        }
        for n in [16384,32768,65536]{
            let(mut sum,mut v)=(0.,[0.;8]);
            let edges=[13.6,24.59,54.42,100.];
            for w in edges.windows(2){
                let step=(w[1]-w[0])/n as f64;
                for j in 0..n{
                    let e=w[0]+(j as f64+0.5)*step;
                    let weight=step*e*e/(e/kt).exp_m1();sum+=weight;let f=phi(e)?;
                    for k in 0..8{v[k]+=weight*f[k]}
                }
            }
            write!(out,"midpoint,{n},1").map_err(ioerr)?;
            for a in v{write!(out,",{:.17e}",a/sum).map_err(ioerr)?}writeln!(out).map_err(ioerr)?;
        }
        Ok(())
    }
}

impl Driver {
 fn au_initial_pairs(&self,l:&mut C4aqLane,a:f64,end:f64,guard:bool)->Result<(usize,usize),ForwardError>{
  let mid=(a*end).sqrt();let r1=self.au_ratios(a,mid)?;let r2=self.au_ratios(mid,end)?;
  let p=AtomicProvider::reference();let (n0,u0,_)=l.inventory();let(mut pairs,mut merged)=(0,0);
  for (k,ray) in l.packets.iter_mut().enumerate(){
   ray.sort_by(|x,y|x.0.total_cmp(&y.0));let mut ret=Vec::new();let mut i=0;
   while i<ray.len(){
    let a=ray[i];
    if i+1<ray.len(){
     let b=ray[i+1];
     if Self::au_pair(&p,a,b,1e-6)?&&Self::au_key(a.0,r1[k],r2[k])!=Self::au_key(b.0,r1[k],r2[k]){
      pairs+=1;let mean=(a.0*a.1+b.0*b.1)/(a.1+b.1);
      eprintln!("PAIR ray={k} guard={guard} E1={:.17e} N1={:.17e} E2={:.17e} N2={:.17e} mean={:.17e} r1={:.17e} r2={:.17e} key1={:?} key2={:?} keymean={:?}",a.0,a.1,b.0,b.1,mean,r1[k],r2[k],Self::au_key(a.0,r1[k],r2[k]),Self::au_key(b.0,r1[k],r2[k]),Self::au_key(mean,r1[k],r2[k]));
      if guard{ret.push(a);ret.push(b);}else{ret.push((mean,a.1+b.1));merged+=1;}
      i+=2;continue
     }
    }
    ret.push(a);i+=1;
   }
   *ray=ret;
  }
  let(n,u,_)=l.inventory();assert!((n-n0).abs()<1e-12*n0&&(u-u0).abs()<1e-12*u0);
  Ok((pairs,merged))
 }
}
