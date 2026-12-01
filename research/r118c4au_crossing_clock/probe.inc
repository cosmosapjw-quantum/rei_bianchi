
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
