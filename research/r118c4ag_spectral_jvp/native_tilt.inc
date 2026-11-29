
    fn c4ag_tilt(&self,id:usize,mode:usize,h:f64,dm:f64,a:[f64;3],nh:f64,dt:f64)->Result<(),ForwardError>{
        let n=sum(self.nodes.iter().map(|p|p.number));
        let lo=self.nodes.iter().map(|v|v.q).fold(f64::INFINITY,f64::min);
        let hi=self.nodes.iter().map(|v|v.q).fold(f64::NEG_INFINITY,f64::max);
        if !(n>0.&&hi>lo){return Err(bad("C4AG_TILT_DOMAIN"));}
        let mu=sum(self.nodes.iter().map(|p|p.number/n*((p.q-lo)/(hi-lo))));
        let v:Vec<_>=self.nodes.iter().map(|p|(p.q-lo)/(hi-lo)-mu).collect();
        let var=sum(self.nodes.iter().zip(&v).map(|(p,v)|p.number/n*v*v));
        if !(var>0.){return Err(bad("C4AG_TILT_VAR"));}
        let mut lam=dm/var;
        let mut err=0.;
        for _ in 0..24{
            let av=sum(self.nodes.iter().zip(&v).map(|(p,v)|p.number/n*(lam*v).exp_m1()));
            let bv=sum(self.nodes.iter().zip(&v).map(|(p,v)|p.number/n*v*(lam*v).exp_m1()));
            err=bv/(1.+av)-dm;
            if err.abs()<=3e-15*dm.abs().max(1e-300){break;}
            let der=sum(self.nodes.iter().zip(&v).map(|(p,v)|p.number/n*(lam*v).exp()*(v-dm).powi(2)))/(1.+av);
            lam-=err/der;
        }
        if !lam.is_finite()||err.abs()>1e-11*dm.abs().max(1e-300){return Err(bad("C4AG_TILT_ROOT"));}
        let av=sum(self.nodes.iter().zip(&v).map(|(p,v)|p.number/n*(lam*v).exp_m1()));
        let d:Vec<_>=self.nodes.iter().zip(&v).map(|(p,v)|p.number*((lam*v).exp_m1()-av)/(1.+av)).collect();
        let model=HHeModel::controlled_fixture();let cd=model.c_cm_s*dt;
        let mut out=[0.;13];let mut corr=[0.;13];let mut direct=self.clone();
        for (j,(node,dn)) in self.nodes.iter().zip(&d).enumerate(){
            let z=cd*sum((0..3).map(|i|a[i]*node.sigma[i]));let (_,phi,psi)=exponential_factors(z);
            let mut s=[0.;13];s[0]=dn*phi;s[1]=node.q*s[0];
            for i in 0..3{
                s[2+i]=model.c_cm_s*nh*node.sigma[i]*dn*psi;
                s[5+i]=s[2+i]*node.excess_ev[i]*model.ev_erg;
                s[8+i]=cd*a[i]*node.sigma[i]*dn*psi;
                s[11]+=s[8+i]*model.threshold_ev[i];s[12]+=s[8+i]*node.excess_ev[i];
            }
            for i in 0..13{compensated_add(&mut out[i],&mut corr[i],s[i]);}
            direct.nodes[j].number+=dn;
            eprintln!("C4AG_TILT_NODE,{id},{mode},{h:.17e},{dm:.17e},{j},{dn:.17e}");
        }
        let a0=self.c4i_summary(a,nh,dt,2)?;let a1=direct.c4i_summary(a,nh,dt,2)?;
        let mut line=format!("C4AG_TILT,{id},{mode},{h:.17e},{dm:.17e},{lam:.17e},{var:.17e},{err:.17e}");
        for v in out.into_iter().chain((0..13).map(|i|a1[i]-a0[i])){line.push_str(&format!(",{v:.17e}"));}eprintln!("{line}");
        Ok(())
    }
