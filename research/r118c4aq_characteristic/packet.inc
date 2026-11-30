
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
    pub fn c4aq_run(&self,initial:&DriverState,case:&str,span:usize,split:usize,out:&mut impl Write,stage:&mut impl Write)->Result<(),ForwardError>{
        let to=(initial.a*(initial.next_dln_a*span as f64).exp()).min(1./(1.+self.config.end_zbar));
        let ln=(to/initial.a).ln();let mut s=initial.clone();let ne=self.energies.len();let nr=self.source.angular_cells.len();
        let (n0,u0)=self.photon_inventory(initial);let mut counter=s.rhs_evaluations;
        let mut lanes=Vec::new();
        for(sub,ex) in [(16,false),(32,false),(64,false),(16,true),(32,true),(64,true)]{
            let source=AxbiSource::new(self.n_h0_cm3,self.config.escape_fraction,sub,self.config.n_mu)?;
            let packets=(0..nr).map(|k|self.energies.iter().enumerate().filter_map(|(i,e)|{let n=s.photons[k*ne+i];if n>0.{Some((*e,n))}else{None}}).collect()).collect();
            lanes.push(C4aqLane{name:format!("packet_{}_{}",if ex{"exp"}else{"be"},sub),sub,exponential:ex,source,packets,ledger:Default::default()});
        }
        let c=HHeModel::controlled_fixture();let mut native_abs_u=0.;let mut native_heat=0.;let mut native_events=[0.;3];
        for step in 0..split{
            let end=if step+1==split{to}else{initial.a*(ln*(step+1) as f64/split as f64).exp()};
            let mid=(s.a*end).sqrt();let dt=self.background.point_at_scale(end)?.time_s-self.background.point_at_scale(s.a)?.time_s;
            let r1=self.c4aq_ratios(s.a,mid)?;let r2=self.c4aq_ratios(mid,end)?;let weights=self.c4aq_weights(mid)?;
            let rate=self.source.at_redshift(1./mid-1.)?.per_h_s;
            let mut refcount=counter;let expected=self.tentative(&s,end,&mut refcount)?;
            self.geometry_map(&mut s,mid)?;self.inject(&mut s,dt)?;let before=s.photons.clone();self.chemical_stage(&mut s,dt,&mut counter)?;
            let [x,y,z]=s.gas.fractions;let nh=self.n_h0_cm3/mid.powi(3);let nhe=self.n_he0_cm3/mid.powi(3);let abs=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let mut maxerr=0_f64;
            for (j,&n) in before.iter().enumerate(){
                let sig=self.signature[j%ne];let op=(0..3).map(|k|abs[k]*sig[k]).sum::<f64>();let nn=n/(1.+dt*c.c_cm_s*op);
                maxerr=maxerr.max((nn-s.photons[j]).abs());assert_eq!(nn.to_bits(),s.photons[j].to_bits());
                for k in 0..3{let ev=dt*c.c_cm_s*abs[k]*sig[k]*nn;native_events[k]+=ev;native_abs_u+=ev*self.energies[j%ne];native_heat+=ev*(self.energies[j%ne]-c.threshold_ev[k]);}
            }
            for l in &mut lanes {l.redshift(&r1);l.inject(rate,dt,&weights);l.absorb(dt,abs)?;l.redshift(&r2);}
            self.geometry_map(&mut s,end)?;assert_eq!(expected.photons,s.photons);assert_eq!(expected.gas.fractions,s.gas.fractions);assert_eq!(expected.gas.w_erg_per_h.to_bits(),s.gas.w_erg_per_h.to_bits());assert_eq!(expected.ledgers.photo_events,s.ledgers.photo_events);assert_eq!(counter,refcount);
            writeln!(stage,"{case},{span},{split},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",step+1,mid,end,dt,x,y,z,rate,maxerr).map_err(ioerr)?;
        }
        let nh=self.n_h0_cm3/s.a.powi(3);let (n,u)=self.photon_inventory(&s);let srcn=s.ledgers.source_n-initial.ledgers.source_n;let srcu=s.ledgers.source_u-initial.ledgers.source_u;let bn=s.ledgers.boundary_n-initial.ledgers.boundary_n;let bu=s.ledgers.boundary_u-initial.ledgers.boundary_u;let work=s.ledgers.photon_work-initial.ledgers.photon_work;
        let mut g=[0.;3];for (j,n) in s.photons.iter().enumerate(){for k in 0..3{g[k]+=c.c_cm_s*nh*self.signature[j%ne][k]*n;}}
        let mut evdef=0_f64;for k in 0..3 {evdef=evdef.max((native_events[k]-(s.ledgers.photo_events[k]-initial.ledgers.photo_events[k])).abs());}
        let e=native_events;let nl=n+bn+e.iter().sum::<f64>()-n0-srcn;let ul=u+bu+native_abs_u+work-u0-srcu;
        writeln!(out,"{case},{span},{split},native,16,{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",nr*ne,s.a,n0,u0,n,u,srcn,srcu,bn,bu,work,e[0],e[1],e[2],native_abs_u,native_heat,g[0],g[1],g[2],nl,ul,evdef).map_err(ioerr)?;
        for l in &lanes{
            let (n,u,k)=l.inventory();let a=&l.ledger;let e=a.events;let g=l.rate(nh)?;let nl=n+a.boundary_n+e.iter().sum::<f64>()-n0-a.source_n;let ul=u+a.boundary_u+a.absorbed_u+a.work-u0-a.source_u;
            assert!(nl.abs()<1e-10*(n0+a.source_n));assert!(ul.abs()<1e-10*(u0+a.source_u));
            assert!((a.absorbed_u-a.heat-(0..3).map(|k|e[k]*c.threshold_ev[k]).sum::<f64>()).abs()<1e-10*(u0+a.source_u));
            writeln!(out,"{case},{span},{split},{},{},{},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",l.name,l.sub,k,s.a,n0,u0,n,u,a.source_n,a.source_u,a.boundary_n,a.boundary_u,a.work,e[0],e[1],e[2],a.absorbed_u,a.heat,g[0],g[1],g[2],nl,ul,0.).map_err(ioerr)?;
        }
        Ok(())
    }
}
