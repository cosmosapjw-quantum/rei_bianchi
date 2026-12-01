
// Isolated REI independent diagnostic methods appended to the exact pinned driver.
// No changes to the immutable tentative/chemical_stage/deposit algorithms.
impl Driver {
    pub fn independent_trial(&self,s:&DriverState,to:f64,counter:&mut usize)
        ->Result<(DriverState,DriverState,f64),ForwardError>{
        if !(to>s.a) {return Err(err("INDEPENDENT_STEP"))}
        let mid=(s.a*to).sqrt();
        if !(mid>s.a && mid<to){return Err(err("INDEPENDENT_STEP_RESOLUTION"))}
        let full=self.tentative(s,to,counter)?;
        let first=self.tentative(s,mid,counter)?;
        let half=self.tentative(&first,to,counter)?;
        let e=self.error_metric(&full,&half)?;
        Ok((full,half,e))
    }
    pub fn independent_obs(&self,s:&DriverState)->Result<Vec<f64>,ForwardError>{
        let p=self.background.point_at_scale(s.a)?;
        let nh=self.n_h0_cm3/s.a.powi(3);
        let eos=s.gas.eos(nh,self.n_he0_cm3/s.a.powi(3))?;
        let [x,y,z]=s.gas.fractions;
        let xe=x+(self.n_he0_cm3/self.n_h0_cm3)*(y+2.*z);
        let (n,u)=self.photon_inventory(s);
        let m=self.moments(s)?;
        let mut gamma=[0.;3]; let mut heat=[0.;3];
        let c=HHeModel::controlled_fixture();
        for (i,&v) in s.photons.iter().enumerate(){
            for j in 0..3 {
                let w=c.c_cm_s*nh*self.signature[i%self.energies.len()][j]*v;
                gamma[j]+=w; heat[j]+=w*(self.energies[i%self.energies.len()]-c.threshold_ev[j]);
            }
        }
        let (nr,ur)=self.residuals(s)?;
        Ok(vec![s.a,p.time_s,x,y,z,xe,eos.temperature_k,n,u,m[1],m[2],
            gamma[0],gamma[1],gamma[2],heat[0],heat[1],heat[2],s.ledgers.boundary_n,
            s.ledgers.boundary_u,s.ledgers.photon_work,s.ledgers.source_n,
            s.ledgers.source_u,s.ledgers.absorbed_n,nr,ur])
    }
    pub fn independent_regrid(&self,s:&DriverState,ne:usize,nmu:usize,ns:usize)
        -> Result<(Driver,DriverState),ForwardError>{
        let mut cfg=self.config.clone();cfg.energy_subdivisions=ne;cfg.n_mu=nmu;
        let (mut d,_)=Driver::new(cfg)?;
        let source=AxbiSource::new(d.n_h0_cm3,d.config.escape_fraction,ns,nmu)?;
        d.source.spectral_cells=source.spectral_cells;
        d.source.normalization_relative_residual=source.normalization_relative_residual;
        let mut t=s.clone();t.photons=vec![0.;d.energies.len()*d.source.angular_cells.len()];
        for k in 0..self.source.angular_cells.len(){
            let mu=self.ray(k,s.a)?.direction[2];
            let mut map=Vec::<(usize,f64)>::new();
            if nmu==self.source.angular_cells.len(){map.push((k,1.))}
            else {
                let mut support=Vec::new();
                for j in 0..nmu{
                    let v=d.ray(j,s.a)?.direction[2];
                    if v.signum()==mu.signum(){support.push((j,v*v));}
                }
                support.sort_by(|a,b|a.1.total_cmp(&b.1));
                let x=mu*mu;let i=support.partition_point(|a|a.1<x);
                if i==0 || i==support.len(){return Err(err("INDEPENDENT_ANGULAR_BRACKET"))}
                let l=support[i-1];let r=support[i];let w=(x-l.1)/(r.1-l.1);
                if !(0.0..=1.0).contains(&w){return Err(err("INDEPENDENT_ANGULAR_WEIGHT"))}
                map.push((l.0,1.-w));map.push((r.0,w));
            }
            for (i,&e) in self.energies.iter().enumerate(){
                let n=s.photons[k*self.energies.len()+i];
                // Nested energy grid: do not manufacture a shifted atom.
                let j=d.energies.partition_point(|v|*v<e);
                let mut best=None;
                for k2 in [j.checked_sub(1),if j<d.energies.len(){Some(j)}else{None}].into_iter().flatten(){
                    if (d.energies[k2]-e).abs()<=4e-14*e {
                        best=Some(k2);break
                    }
                }
                let en=best.ok_or(err("INDEPENDENT_NONNESTED_ENERGY"))?;
                for &(ray,w) in &map{t.photons[ray*d.energies.len()+en]+=w*n;}
            }
        }
        d.validate(&t,1e-8)?;
        let a=self.independent_obs(s)?;let b=d.independent_obs(&t)?;
        // N, U, parity, quadrupole, three opacity and three heat moments.
        for i in [7,8,9,10,11,12,13,14,15,16]{
            let scale=match i {9|10=>a[8].abs(),_=>a[i].abs().max(b[i].abs())}.max(1e-30);
            if (a[i]-b[i]).abs()>5e-12*scale {return Err(err("INDEPENDENT_REGRID_MOMENT"))}
        }
        Ok((d,t))
    }
    pub fn independent_source_moments(&self)->Result<Vec<f64>,ForwardError>{
        let pr=AtomicProvider::reference();
        let mut m=vec![0.;8];
        let c=HHeModel::controlled_fixture();
        for cell in &self.source.spectral_cells{
            let e=cell.energy_ev;let n=cell.photon_fraction;
            m[0]+=n;m[1]+=n*e;
            for (j,abs) in [Absorber::HI,Absorber::HeI,Absorber::HeII].into_iter().enumerate(){
                let sigma=pr.cross_section(abs,e)?;
                m[2+j]+=n*sigma;
                m[5+j]+=n*sigma*(e-c.threshold_ev[j]);
            }
        }
        Ok(m)
    }
    pub fn independent_exact_geometry(&self,s:&DriverState,to:f64)->Result<Vec<f64>,ForwardError>{
        let g0=self.background.point_at_scale(s.a)?.geometry()?;
        let g1=self.background.point_at_scale(to)?.geometry()?;
        let pr=AtomicProvider::reference();let c=HHeModel::controlled_fixture();
        let mut m=vec![0.;11];
        for k in 0..self.source.angular_cells.len(){
            let r0=self.ray(k,s.a)?;let r1=r0.pullback(&g0,&g1)?;
            let r=r1.energy_ev/r0.energy_ev;let mu=r1.direction[2];
            for (i,&e0) in self.energies.iter().enumerate(){
                let n=s.photons[k*self.energies.len()+i];let e=e0*r;
                m[10]+=n*(e0-e);
                if e<self.energies[0]{m[2]+=n;m[3]+=n*e;continue;}
                m[0]+=n;m[1]+=n*e;m[4]+=n*e*(3.*mu*mu-1.)/2.;
                for (j,abs) in [Absorber::HI,Absorber::HeI,Absorber::HeII].into_iter().enumerate(){
                    let sigma=pr.cross_section(abs,e)?;
                    m[5+j]+=n*sigma;
                    // total heating diagnostic across absorbers, separate source moment above.
                    m[8]+=n*sigma*(e-c.threshold_ev[j]);
                }
                m[9]+=n*e*e;
            }
        }
        Ok(m)
    }
    pub fn independent_discrete_geometry(&self,s:&DriverState,to:f64,nstep:usize)
       ->Result<Vec<f64>,ForwardError>{
        let mut t=s.clone();let u0=s.a.ln();let u1=to.ln();
        for i in 1..=nstep {
            let a=if i==nstep{to}else{(u0+(u1-u0)*i as f64/nstep as f64).exp()};
            self.geometry_map(&mut t,a)?;
        }
        let (n,u)=self.photon_inventory(&t);let m=self.moments(&t)?;
        let c=HHeModel::controlled_fixture();
        let mut o=vec![n,u,t.ledgers.boundary_n-s.ledgers.boundary_n,
            t.ledgers.boundary_u-s.ledgers.boundary_u,m[2],0.,0.,0.,0.,0.,
            t.ledgers.photon_work-s.ledgers.photon_work];
        for (i,&v) in t.photons.iter().enumerate(){
            let j=i%self.energies.len();let e=self.energies[j];
            for k in 0..3{o[5+k]+=v*self.signature[j][k];o[8]+=v*self.signature[j][k]*(e-c.threshold_ev[k]);}
            o[9]+=v*e*e;
        }
        self.validate(&t,1e-8)?;
        Ok(o)
    }
}
