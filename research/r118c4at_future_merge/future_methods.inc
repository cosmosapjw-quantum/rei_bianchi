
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
