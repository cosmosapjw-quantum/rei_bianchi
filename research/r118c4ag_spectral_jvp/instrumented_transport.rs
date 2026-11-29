//! Fixed reference-energy photon moments with positive, threshold-cut spectra.
//!
//! Geometry changes the energy scale on each reference ray; it never remaps the
//! stored cells. Spectral reconstruction is a two-moment closure, not a claim
//! that the underlying spectrum is uniquely determined by those moments.
use crate::axbi_parallel::OrderedWorkerPool;
use crate::axbi_q_closure::positive_reconstruct;
use crate::axbi_sources::AxbiSource;
use crate::igm_thermal::IgmPhotoInput;
use crate::{
    Absorber, AtomicProvider, CharacteristicRay, ForwardError, GeometrySnapshot, HHeModel,
};
use std::sync::Arc;

pub const FIT_THRESHOLDS_EV: [f64; 3] = [13.60, 24.59, 54.42];
pub const MAX_NODES_PER_CELL: usize = 1024;
const X8: [f64; 8] = [
    -0.9602898564975363,
    -0.7966664774136267,
    -0.5255324099163290,
    -0.1834346424956498,
    0.1834346424956498,
    0.5255324099163290,
    0.7966664774136267,
    0.9602898564975363,
];
const W8: [f64; 8] = [
    0.1012285362903763,
    0.2223810344533745,
    0.3137066458778873,
    0.3626837833783619,
    0.3626837833783619,
    0.3137066458778873,
    0.2223810344533745,
    0.1012285362903763,
];
fn bad(tag: &'static str) -> ForwardError {
    ForwardError::InvalidInput(tag)
}
fn nonnegative(x: f64) -> bool {
    x.is_finite() && x >= 0.0
}
fn sum(xs: impl Iterator<Item = f64>) -> f64 {
    let (mut total, mut correction) = (0.0, 0.0);
    for x in xs {
        let y = x - correction;
        let next = total + y;
        correction = (next - total) - y;
        total = next;
    }
    total
}
fn compensated_add(total: &mut f64, correction: &mut f64, x: f64) {
    let y = x - *correction;
    let next = *total + y;
    *correction = (next - *total) - y;
    *total = next;
}
/// Evaluate the represented first moment relative to its nearer support end.
/// U == end*N forces an endpoint delta at binary64 moment resolution; this is
/// an exact equality branch, never a tolerance-based broad-support fallback.
fn support_mean(lo: f64, hi: f64, n: f64, u: f64) -> f64 {
    let lower_distance = u - lo * n;
    let upper_distance = hi * n - u;
    if lower_distance <= upper_distance {
        lo + lower_distance / n
    } else {
        hi - upper_distance / n
    }
}

/// All entries are ray-major, with fixed `cell_count()` length. Empty support
/// is exactly zero; occupied support is a physical envelope, not a full bin.
#[derive(Clone, Debug, PartialEq)]
pub struct PhotonState {
    pub number: Vec<f64>,
    pub energy_ref: Vec<f64>,
    pub support_lo: Vec<f64>,
    pub support_hi: Vec<f64>,
}
impl PhotonState {
    pub fn buffer_capacity_bytes(&self) -> usize {
        (self.number.capacity()
            + self.energy_ref.capacity()
            + self.support_lo.capacity()
            + self.support_hi.capacity())
            * std::mem::size_of::<f64>()
    }
}
#[derive(Clone, Copy, Debug)]
pub struct RayGeometry {
    pub scale: f64,
    pub mu: f64,
    /// Current locally isotropic source weight, normalized after one Jacobian.
    pub angular_weight: f64,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct SourceLedger {
    pub added_photons_per_h: f64,
    pub added_energy_ev_per_h: f64,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct QuadratureDiagnostics {
    pub max_count_relative_defect: f64,
    pub max_energy_relative_defect: f64,
    /// Explicit normalized exponential-tail bound for y > 48 (beta > 30).
    pub omitted_tail_number_bound_per_h: f64,
    pub omitted_tail_energy_bound_ev_per_h: f64,
    pub omitted_tail_endpoint_moment_bound_ev_per_h: f64,
    pub max_asymptotic_mean_defect_ev: f64,
}
#[derive(Clone, Debug)]
struct AbsorptionNode {
    cell: usize,
    q: f64,
    number: f64,
    sigma: [f64; 3],
    excess_ev: [f64; 3],
}
#[derive(Clone, Debug)]
pub struct PreparedAbsorption {
    template: PhotonState,
    nodes: Vec<AbsorptionNode>,
    pub diagnostics: QuadratureDiagnostics,
}
// Exact frozen-coefficient propagation of old stock and a uniform source.
fn exponential_factors(x:f64)->(f64,f64,f64){
    if x==0.{return (1.,1.,0.5)}
    let phi=-(-x).exp_m1()/x;
    let psi=if x<1e-3{0.5-x/6.+x*x/24.-x*x*x/120.+x*x*x*x/720.}else{(1.-phi)/x};
    ((-x).exp(),phi,psi)
}
impl PreparedAbsorption {
    pub(crate) fn c4ad_pair(&self,k:usize,mean:f64,m0:f64,m1:f64,r0:f64,r1:f64,a:[f64;3],nh:f64,dt:f64,id:usize,mode:usize,h:f64)->Result<(),ForwardError>{
        let n=self.template.number[k];let lo=self.template.support_lo[k];let hi=self.template.support_hi[k];
        let mut extra:Vec<f64>=FIT_THRESHOLDS_EV.iter().flat_map(|t|[*t/r0,*t/r1]).collect();
        let bound=|m:f64|(hi-lo)/(2.*(m-lo).min(hi-m));
        let fixed=std::env::var_os("C4AE_COMMON").is_some()&&bound(m0).max(bound(m1))<=40.;
        let panels=if fixed&&std::env::var_os("C4AF_ADAPTIVE").is_some(){((2.*bound(m0).max(bound(m1))/3.).ceil() as usize).max(1)}else{27};
        if fixed{for i in 1..panels{extra.push(lo+(hi-lo)*i as f64/panels as f64);}}


        let make=|m:f64,r:f64|->Result<Self,ForwardError>{
            let state=PhotonState{number:vec![n],energy_ref:vec![self.template.energy_ref[k]+n*(m-mean)],support_lo:vec![lo],support_hi:vec![hi]};
            let cell=prepare_cell_extra(0,&state,r,&extra,fixed)?;
            Ok(Self{template:state,nodes:cell.nodes,diagnostics:cell.diagnostics})
        };
        let p=make(m0,r0)?;let q=make(m1,r1)?;
        let same=p.nodes.len()==q.nodes.len()&&p.nodes.iter().zip(&q.nodes).all(|(a,b)|a.q==b.q);
        let mom=|x:&Self|{let n=sum(x.nodes.iter().map(|v|v.number));let u=sum(x.nodes.iter().map(|v|v.q*v.number));
            ((n-x.template.number[0]).abs()/x.template.number[0],(u-x.template.energy_ref[0]).abs()/x.template.energy_ref[0])};
        let m=mom(&p);let mm=mom(&q);
        eprintln!("C4AE_COMMON,{id},{mode},{h:.17e},{fixed},{same},{},{},{:.17e},{:.17e},{:.17e},{:.17e}",p.nodes.len(),q.nodes.len(),m.0,m.1,mm.0,mm.1);
        if fixed&&!same{return Err(bad("C4AE_COMMON_GRID"));}
        eprintln!("C4AF_GRID,{id},{mode},{h:.17e},{fixed},{same},{panels},{},{},{:.17e},{:.17e},{:.17e},{:.17e}",p.nodes.len(),q.nodes.len(),m.0,m.1,mm.0,mm.1);
        if same && std::env::var_os("C4AF_ADAPTIVE").is_some(){
            for (j,(v,w)) in p.nodes.iter().zip(&q.nodes).enumerate(){
                let mut s=format!("C4AF_NODE,{id},{mode},{h:.17e},{j},{:.17e},{:.17e},{:.17e}",v.q,v.number,w.number);
                for x in v.sigma.into_iter().chain(v.excess_ev).chain(w.sigma).chain(w.excess_ev){s.push_str(&format!(",{x:.17e}"));}
                eprintln!("{s}");
            }
        }


        if same&&std::env::var_os("C4AG_TILT").is_some(){
            let range=p.nodes.iter().map(|v|v.q).fold(f64::NEG_INFINITY,f64::max)-p.nodes.iter().map(|v|v.q).fold(f64::INFINITY,f64::min);
            for dm in [(m1-m0)/range,1e-12,1e-16]{
                if let Err(_)=p.c4ag_tilt(id,mode,h,dm,a,nh,dt){eprintln!("C4AG_TILT_REFUSED,{id},{mode},{h:.17e},{dm:.17e}");}
            }
        }
        let po=p.c4i_summary(a,nh,dt,2)?;let qo=q.c4i_summary(a,nh,dt,2)?;
        let p0=self.c4j_local_cell(k,r0,m0-mean,0.)?;let q0=self.c4j_local_cell(k,r1,m1-mean,0.)?;
        let b0=p0.c4i_summary(a,nh,dt,2)?;let b1=q0.c4i_summary(a,nh,dt,2)?;
        let mut line=format!("C4AD_CUT,{id},{mode},{h:.17e},{},{},{},{}",p0.nodes.len(),q0.nodes.len(),p.nodes.len(),q.nodes.len());
        for v in po.into_iter().chain(qo).chain(b0).chain(b1){line.push_str(&format!(",{v:.17e}"));}
        eprintln!("{line}");
        Ok(())
    }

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
    // C4K: export the actual re-prepared nodes and native output of a bounded represented-cell probe.
    pub(crate) fn c4k_dump(&self,id:usize,mode:usize,eps:f64,r:f64,mean:f64,a:[f64;3],nh:f64,dt:f64,scheme:u8)->Result<(),ForwardError>{
        let out=self.c4i_summary(a,nh,dt,scheme)?;
        let mut line=format!("C4K_CASE,{id},{mode},{eps:.17e},{r:.17e},{mean:.17e},{scheme},{nh:.17e},{dt:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{}",a[0],a[1],a[2],self.template.number[0],self.template.support_lo[0],self.template.support_hi[0],self.nodes.len());
        for v in out{line.push_str(&format!(",{v:.17e}"));}eprintln!("{line}");
        for (i,n) in self.nodes.iter().enumerate(){
            eprintln!("C4K_NODE,{id},{mode},{eps:.17e},{i},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",n.q,n.number,n.sigma[0],n.sigma[1],n.sigma[2],n.excess_ev[0],n.excess_ev[1],n.excess_ev[2]);
        }Ok(())
    }
    // C4J research-only selected represented-cell reconstruction and local derivatives.
    pub(crate) fn c4j_cells(&self, scales:&[f64], ne:usize)->Vec<(usize,f64,f64,f64,f64,f64,usize)>{
        let mut best:[Option<(usize,f64,f64,f64,f64,f64,usize)>;3]=[None,None,None];
        for k in 0..self.template.number.len(){
            let n=self.template.number[k];let lo=self.template.support_lo[k];let hi=self.template.support_hi[k];let u=self.template.energy_ref[k];
            if n<=0.||hi<=lo{continue}
            let m=support_mean(lo,hi,n,u);if m<=lo||m>=hi{continue}
            let r=scales[k/ne];let width=hi-lo;let gap=(m-lo).min(hi-m);
            if gap<width*1e-5{continue}
            let fit=positive_reconstruct(lo,hi,m).ok();
            let b=fit.map(|f|f.beta.abs()).unwrap_or(width/(2.*gap));
            let cross=FIT_THRESHOLDS_EV.iter().any(|&e|lo*r<e&&e<hi*r);
            let category=if cross{1}else if b>30.{2}else{0};
            let v=(k,n,lo,hi,m,b,category);
            if best[category].is_none_or(|x|n>x.1){best[category]=Some(v)}
        }best.into_iter().flatten().collect()
    }
    pub(crate) fn c4j_local_cell(&self,k:usize,r:f64,mean_shift:f64,log_scale:f64)->Result<Self,ForwardError>{
        let n=self.template.number[k];let lo=self.template.support_lo[k];let hi=self.template.support_hi[k];
        let u=self.template.energy_ref[k]+n*mean_shift;let r=r*log_scale.exp();
        let state=PhotonState{number:vec![n],energy_ref:vec![u],support_lo:vec![lo],support_hi:vec![hi]};
        let cell=prepare_cell(0,&state,r)?;
        Ok(Self{template:state,nodes:cell.nodes,diagnostics:cell.diagnostics})
    }
    pub(crate) fn c4j_fixed_score(&self,r:f64,mean_scale:f64,a:[f64;3],nh:f64,dt:f64,scheme:u8)->Result<([f64;13],[f64;13],f64,f64),ForwardError>{
        let n=self.template.number[0];let m=self.template.energy_ref[0]/n;
        let var=sum(self.nodes.iter().map(|q|q.number*(q.q-m).powi(2)))/n;
        if var<=0.{return Err(bad("C4J_DELTA_VARIANCE"))}
        let model=HHeModel::controlled_fixture();let cd=model.c_cm_s*dt;
        let species=[Absorber::HI,Absorber::HeI,Absorber::HeII];let provider=AtomicProvider::reference();
        let mut shape=[0.;13];let mut geom=[0.;13];let mut dn=0.;let mut du=0.;
        for q in &self.nodes{
            let e=q.q*r;let x=cd*sum((0..3).map(|j|a[j]*q.sigma[j]));let (ex,phi,psi)=exponential_factors(x);
            let (dp,dpsi)=if x<0.05{let(mut f,mut g,mut p,mut fac)=(0.,0.,1.,1.);for k in 1..=14{fac*=(k+1) as f64;let s=if k%2==0{1.}else{-1.};f+=s*k as f64*p/fac;g+=s*k as f64*p/(fac*(k+2)as f64);p*=x;}(f,g)}else{let d=(ex-phi)/x;(d,(-d-psi)/x)};
            let (sur,mean,ds,dm)=match scheme{0=>{let v=1./(1.+x);(v,v,-v*v,-v*v)},1=>(ex,phi,-ex,dp),_=>(phi,psi,dp,dpsi)};
            let score=(q.q-m)*mean_scale/var;let w=q.number;dn+=w*score;du+=w*score*(q.q-m);
            // Exact Verner smooth branch derivative in ln E; no threshold jump in this fixed-node derivative.
            let dsig:[f64;3]=std::array::from_fn(|i|{
                if q.sigma[i]==0.{return 0.}
                let(e0,ya,p,yw,y0,y1):(f64,f64,f64,f64,f64,f64)=match i{0=>(0.4298,32.88,2.963,0.,0.,0.),1=>(13.61,1.469,3.188,2.039,0.4434,2.136),_=>(1.720,32.88,2.963,0.,0.,0.)};
                let xx=e/e0-y0;let yy=(xx*xx+y1*y1).sqrt();let z=(yy/ya).sqrt();
                let dlog=(2.*(xx-1.)/((xx-1.).powi(2)+yw*yw)+(p/2.-5.5-p*0.5*z/(1.+z))*xx/(yy*yy))*e/e0;
                q.sigma[i]*dlog
            });
            let dx=cd*sum((0..3).map(|i|a[i]*dsig[i]));
            shape[0]+=w*score*sur;shape[1]+=w*score*sur*q.q;
            geom[0]+=w*ds*dx;geom[1]+=w*ds*dx*q.q;
            for i in 0..3{
                let sig=q.sigma[i];let rate=model.c_cm_s*nh*sig*w*mean;let event=cd*a[i]*sig*w*mean;
                let dr=model.c_cm_s*nh*w*(dsig[i]*mean+sig*dm*dx);let devent=cd*a[i]*w*(dsig[i]*mean+sig*dm*dx);
                let excess=q.excess_ev[i];let de=if sig>0.{e}else{0.};
                shape[2+i]+=score*rate;shape[5+i]+=score*rate*excess*model.ev_erg;shape[8+i]+=score*event;shape[11]+=score*event*model.threshold_ev[i];shape[12]+=score*event*excess;
                geom[2+i]+=dr;geom[5+i]+=(dr*excess+rate*de)*model.ev_erg;geom[8+i]+=devent;geom[11]+=devent*model.threshold_ev[i];geom[12]+=devent*excess+event*de;
            }
        }
        let _=(species,provider);
        Ok((shape,geom,dn/n,du/(n*mean_scale)-1.))
    }
    pub(crate) fn c4l_replace_cell(&self,k:usize,local:&Self)->Self{
        let mut v=self.c4j_replace_cell(k,local);v.template.number[k]=local.template.number[0];v.template.support_lo[k]=local.template.support_lo[0];v.template.support_hi[k]=local.template.support_hi[0];v
    }
    pub(crate) fn c4j_replace_cell(&self,k:usize,local:&Self)->Self{
        let mut v=self.clone();
        v.template.energy_ref[k]=local.template.energy_ref[0];
        v.nodes.retain(|x|x.cell!=k);
        let mut added=local.nodes.clone();for q in &mut added{q.cell=k;}
        // Match original cell-major ordering.
        let i=v.nodes.partition_point(|x|x.cell<k);v.nodes.splice(i..i,added);
        v
    }
    // C4I diagnostic: exact derivatives of frozen prepared quadrature node sums.
    // Output: N,Uref,Gamma[3],heat rate[3],events[3],binding,heat.
    pub(crate) fn c4i_summary(&self,a:[f64;3],nh:f64,dt:f64,scheme:u8)->Result<[f64;13],ForwardError>{
        let v=self.evaluate_temporal(a,nh,dt,scheme)?;
        let mut out=[0.;13];out[0]=sum(v.state.number.iter().copied());out[1]=sum(v.state.energy_ref.iter().copied());
        out[2..5].copy_from_slice(&v.photo.gamma_s);out[5..8].copy_from_slice(&v.photo.heat_erg_per_absorber_s);out[8..11].copy_from_slice(&v.absorbed_per_h);out[11]=v.binding_ev_per_h;out[12]=v.heat_ev_per_h;Ok(out)
    }
    pub(crate) fn c4i_scaled(&self,f:f64)->Self{
        assert!(f>=0.&&f.is_finite());let mut s=self.clone();
        for v in &mut s.template.number{*v*=f;}for v in &mut s.template.energy_ref{*v*=f;}for v in &mut s.nodes{v.number*=f;}s
    }
    pub(crate) fn c4af_event_tangent(&self,a:[f64;3],_nh:f64,dt:f64,scheme:u8)->([f64;13],[[f64;3];13]){
        let model=HHeModel::controlled_fixture();let mut primal=[0.;13];let mut out=[[0.;3];13];let mut corr=[[0.;3];13];let cd=model.c_cm_s*dt;
        for n in &self.nodes{
            let x=cd*sum((0..3).map(|i|a[i]*n.sigma[i]));let (e,phi,psi)=exponential_factors(x);
            let (dp,dpsi)=if x<0.05{
                let mut f=0.;let mut g=0.;let mut p=1.;let mut fact=1.;
                for k in 1..=14{fact*= (k+1) as f64;let sign=if k%2==0{1.}else{-1.};f+=sign*k as f64*p/fact;g+=sign*k as f64*p/(fact*(k+2) as f64);p*=x;}(f,g)
            }else{let dp=(e-phi)/x;(dp,(-dp-psi)/x)};
            let (mean,dm)=match scheme{0=>{let p=1./(1.+x);(p,-p*p)},1=>(phi,dp),_=>(psi,dpsi)};
            let mean_stock=match scheme{0=>n.number/(1.+x),_=>n.number*mean};
            for j in 0..3 {
                let event=dt*model.c_cm_s*a[j]*n.sigma[j]*mean_stock;
                primal[8+j]+=event;primal[12]+=event*n.excess_ev[j];
            }
            for j in 0..3{
                let dx=cd*n.sigma[j];let dmean=n.number*dm*dx;let mut v=[0.;13];
                for i in 0..3{let event=cd*n.sigma[i]*(a[i]*dmean+if i==j{n.number*mean}else{0.});v[8+i]=event;v[12]+=event*n.excess_ev[i];}
                for i in [8,9,10,12]{compensated_add(&mut out[i][j],&mut corr[i][j],v[i]);}
            }
        }(primal,out)
    }
    pub(crate) fn c4ae_event_tangent(&self,a:[f64;3],nh:f64,dt:f64,scheme:u8)->([f64;13],[[f64;3];13]){
        let model=HHeModel::controlled_fixture();let mut primal=[0.;13];let mut out=[[0.;3];13];let mut corr=[[0.;3];13];let cd=model.c_cm_s*dt;
        for n in &self.nodes{
            let x=cd*sum((0..3).map(|i|a[i]*n.sigma[i]));let (e,phi,psi)=exponential_factors(x);
            let (dp,dpsi)=if x<0.05{
                let mut f=0.;let mut g=0.;let mut p=1.;let mut fact=1.;
                for k in 1..=14{fact*= (k+1) as f64;let sign=if k%2==0{1.}else{-1.};f+=sign*k as f64*p/fact;g+=sign*k as f64*p/(fact*(k+2) as f64);p*=x;}(f,g)
            }else{let dp=(e-phi)/x;(dp,(-dp-psi)/x)};
            let (ds,mean,dm)=match scheme{0=>{let p=1./(1.+x);(-p*p,p,-p*p)},1=>(-e,phi,dp),_=>(dp,psi,dpsi)};
            let opacity=sum((0..3).map(|i|a[i]*n.sigma[i]));
            // Primal uses precisely the original evaluate_temporal multiplication order.
            let x0=dt*model.c_cm_s*opacity;
            let (e0,p0,s0)=exponential_factors(x0);
            let mean_stock=match scheme{0=>n.number/(1.+x0),1=>n.number*p0,_=>n.number*s0};
            let _=e0;
            for j in 0..3 {
                let event=dt*model.c_cm_s*a[j]*n.sigma[j]*mean_stock;
                primal[8+j]+=event;primal[12]+=event*n.excess_ev[j];
            }
            for j in 0..3{
                let dx=cd*n.sigma[j];let dn=n.number*ds*dx;let dmean=n.number*dm*dx;let mut v=[0.;13];v[0]=dn;v[1]=n.q*dn;
                for i in 0..3{v[2+i]=model.c_cm_s*nh*n.sigma[i]*dmean;v[5+i]=v[2+i]*n.excess_ev[i]*model.ev_erg;let event=cd*n.sigma[i]*(a[i]*dmean+if i==j{n.number*mean}else{0.});v[8+i]=event;v[11]+=event*model.threshold_ev[i];v[12]+=event*n.excess_ev[i];}
                for i in 0..13{compensated_add(&mut out[i][j],&mut corr[i][j],v[i]);}
            }
        }(primal,out)
    }
    pub(crate) fn c4i_tangent(&self,a:[f64;3],nh:f64,dt:f64,scheme:u8)->[[f64;3];13]{
        let model=HHeModel::controlled_fixture();let mut out=[[0.;3];13];let mut corr=[[0.;3];13];let cd=model.c_cm_s*dt;
        for n in &self.nodes{
            let x=cd*sum((0..3).map(|i|a[i]*n.sigma[i]));let (e,phi,psi)=exponential_factors(x);
            let (dp,dpsi)=if x<0.05{
                let mut f=0.;let mut g=0.;let mut p=1.;let mut fact=1.;
                for k in 1..=14{fact*= (k+1) as f64;let sign=if k%2==0{1.}else{-1.};f+=sign*k as f64*p/fact;g+=sign*k as f64*p/(fact*(k+2) as f64);p*=x;}(f,g)
            }else{let dp=(e-phi)/x;(dp,(-dp-psi)/x)};
            let (ds,mean,dm)=match scheme{0=>{let p=1./(1.+x);(-p*p,p,-p*p)},1=>(-e,phi,dp),_=>(dp,psi,dpsi)};
            for j in 0..3{
                let dx=cd*n.sigma[j];let dn=n.number*ds*dx;let dmean=n.number*dm*dx;let mut v=[0.;13];v[0]=dn;v[1]=n.q*dn;
                for i in 0..3{v[2+i]=model.c_cm_s*nh*n.sigma[i]*dmean;v[5+i]=v[2+i]*n.excess_ev[i]*model.ev_erg;let event=cd*n.sigma[i]*(a[i]*dmean+if i==j{n.number*mean}else{0.});v[8+i]=event;v[11]+=event*model.threshold_ev[i];v[12]+=event*n.excess_ev[i];}
                for i in 0..13{compensated_add(&mut out[i][j],&mut corr[i][j],v[i]);}
            }
        }out
    }
    pub(crate) fn evaluate_for_cell_count(
        &self,
        cells: usize,
        absorber_cm3: [f64; 3],
        n_h_cm3: f64,
        dt_s: f64,
    ) -> Result<AbsorptionResult, ForwardError> {
        if self.template.number.len() != cells {
            return Err(bad("AXBI_COVARIANT_CACHE_SHAPE"));
        }
        self.evaluate(absorber_cm3, n_h_cm3, dt_s)
    }
    pub fn node_count(&self) -> usize {
        self.nodes.len()
    }
    pub fn buffer_capacity_bytes(&self) -> usize {
        self.template.buffer_capacity_bytes()
            + self.nodes.capacity() * std::mem::size_of::<AbsorptionNode>()
    }
    /// Geometry and reconstruction are frozen; only trial opacities change.
    pub fn evaluate(
        &self,
        absorber_cm3: [f64; 3],
        n_h_cm3: f64,
        dt_s: f64,
    ) -> Result<AbsorptionResult, ForwardError> {
        self.evaluate_temporal(absorber_cm3,n_h_cm3,dt_s,0)
    }
    /// Old photons decay exponentially and new photons are born uniformly in
    /// proper time with frozen geometry and trial material opacities.
    /// Use time-averaged occupations for the integrated reaction ledger.
    pub fn evaluate_continuous_birth(&self,birth:&Self,absorber_cm3:[f64;3],n_h_cm3:f64,dt_s:f64)->Result<AbsorptionResult,ForwardError>{
        if self.template.number.len()!=birth.template.number.len()||dt_s<=0.{return Err(bad("AXBI_CONTINUOUS_BIRTH_DOMAIN"))}
        let mut a=self.evaluate_temporal(absorber_cm3,n_h_cm3,dt_s,1)?;
        let b=birth.evaluate_temporal(absorber_cm3,n_h_cm3,dt_s,2)?;
        for j in 0..a.state.number.len(){
            let n0=a.state.number[j];let n1=b.state.number[j];
            if n1==0.{continue}
            if n0==0.{
                add_support(&mut a.state,j,n1,b.state.energy_ref[j],b.state.support_lo[j],b.state.support_hi[j]);continue
            }
            let lo=a.state.support_lo[j].min(b.state.support_lo[j]);let hi=a.state.support_hi[j].max(b.state.support_hi[j]);
            let n=n0+n1;
            let lower=(a.state.energy_ref[j]-lo*n0)+(b.state.energy_ref[j]-lo*n1);
            let upper=(hi*n0-a.state.energy_ref[j])+(hi*n1-b.state.energy_ref[j]);
            let u=if lower<=upper{lo.mul_add(n,lower)}else{hi.mul_add(n,-upper)};
            a.state.number[j]=n;a.state.energy_ref[j]=u;a.state.support_lo[j]=lo;a.state.support_hi[j]=hi;
        }
        for j in 0..3{
            a.photo.gamma_s[j]+=b.photo.gamma_s[j];
            a.photo.heat_erg_per_absorber_s[j]+=b.photo.heat_erg_per_absorber_s[j];
            a.absorbed_per_h[j]+=b.absorbed_per_h[j];
        }
        a.binding_ev_per_h+=b.binding_ev_per_h;a.heat_ev_per_h+=b.heat_ev_per_h;
        Ok(a)
    }
    fn evaluate_temporal(&self,absorber_cm3:[f64;3],n_h_cm3:f64,dt_s:f64,scheme:u8)->Result<AbsorptionResult,ForwardError>{
        if !absorber_cm3.iter().all(|&x| nonnegative(x))
            || !n_h_cm3.is_finite()
            || n_h_cm3 <= 0.0
            || !nonnegative(dt_s)
        {
            return Err(bad("AXBI_COVARIANT_OPACITY_DOMAIN"));
        }
        let model = HHeModel::controlled_fixture();
        let mut state = self.template.clone();
        state.number.fill(0.0);
        state.energy_ref.fill(0.0);
        let mut out = AbsorptionResult {
            state,
            photo: IgmPhotoInput::default(),
            absorbed_per_h: [0.0; 3],
            binding_ev_per_h: 0.0,
            heat_ev_per_h: 0.0,
        };
        let mut count_correction = vec![0.0; out.state.number.len()];
        let mut energy_correction = vec![0.0; out.state.number.len()];
        let upper_anchor: Vec<_> = (0..out.state.number.len())
            .map(|k| {
                self.template.energy_ref[k] - self.template.support_lo[k] * self.template.number[k]
                    > self.template.support_hi[k] * self.template.number[k]
                        - self.template.energy_ref[k]
            })
            .collect();
        for node in &self.nodes {
            let opacity = sum((0..3).map(|j| absorber_cm3[j] * node.sigma[j]));
            let denominator = 1.0 + dt_s * model.c_cm_s * opacity;
            if !denominator.is_finite() || denominator < 1.0 {
                return Err(bad("AXBI_COVARIANT_BE_DOMAIN"));
            }
            let (surviving,mean_stock)=if scheme==0{
                let v=node.number/denominator;(v,v)
            }else{
                let (e,phi,psi)=exponential_factors(dt_s*model.c_cm_s*opacity);
                if scheme==1{(node.number*e,node.number*phi)}
                else{(node.number*phi,node.number*psi)}
            };
            compensated_add(
                &mut out.state.number[node.cell],
                &mut count_correction[node.cell],
                surviving,
            );
            let offset = if upper_anchor[node.cell] {
                self.template.support_hi[node.cell] - node.q
            } else {
                node.q - self.template.support_lo[node.cell]
            };
            compensated_add(
                &mut out.state.energy_ref[node.cell],
                &mut energy_correction[node.cell],
                surviving * offset,
            );
            for j in 0..3 {
                let rate = model.c_cm_s * n_h_cm3 * node.sigma[j] * mean_stock;
                out.photo.gamma_s[j] += rate;
                out.photo.heat_erg_per_absorber_s[j] += rate * node.excess_ev[j] * model.ev_erg;
                let event = dt_s * model.c_cm_s * absorber_cm3[j] * node.sigma[j] * mean_stock;
                out.absorbed_per_h[j] += event;
                out.binding_ev_per_h += event * model.threshold_ev[j];
                out.heat_ev_per_h += event * node.excess_ev[j];
            }
        }
        for k in 0..out.state.number.len() {
            if out.state.number[k] == 0.0 {
                out.state.support_lo[k] = 0.0;
                out.state.support_hi[k] = 0.0;
            } else if upper_anchor[k] {
                out.state.energy_ref[k] =
                    out.state.support_hi[k].mul_add(out.state.number[k], -out.state.energy_ref[k]);
            } else {
                out.state.energy_ref[k] =
                    out.state.support_lo[k].mul_add(out.state.number[k], out.state.energy_ref[k]);
            }
        }
        if !out
            .state
            .number
            .iter()
            .chain(&out.state.energy_ref)
            .all(|&x| nonnegative(x))
            || !out
                .photo
                .gamma_s
                .iter()
                .chain(&out.photo.heat_erg_per_absorber_s)
                .chain(&out.absorbed_per_h)
                .all(|&x| nonnegative(x))
            || !nonnegative(out.binding_ev_per_h)
            || !nonnegative(out.heat_ev_per_h)
        {
            return Err(bad("AXBI_COVARIANT_BE_NONFINITE"));
        }
        Ok(out)
    }
}
#[derive(Clone, Debug)]
pub struct AbsorptionResult {
    pub state: PhotonState,
    pub photo: IgmPhotoInput,
    pub absorbed_per_h: [f64; 3],
    pub binding_ev_per_h: f64,
    pub heat_ev_per_h: f64,
}
#[derive(Clone, Debug)]
pub struct CovariantTransport {
    reference: GeometrySnapshot,
    source: AxbiSource,
    edges: Vec<f64>,
    source_norms: Vec<f64>,
    prepare_pool: Arc<OrderedWorkerPool>,
    general_history: Option<Arc<crate::general_history::GeneralHistory>>,
}
fn shape(e: f64) -> f64 {
    let m = HHeModel::controlled_fixture();
    let kt = 50000.0 * m.kb_erg_k / m.ev_erg;
    e * e / (e / kt).exp_m1()
}
fn source_moments(lo: f64, hi: f64) -> (f64, f64) {
    let center = 0.5 * (lo + hi);
    let half = 0.5 * (hi - lo);
    let n = sum((0..8).map(|i| W8[i] * half * shape(center + half * X8[i])));
    let u = sum((0..8).map(|i| {
        let e = center + half * X8[i];
        W8[i] * half * shape(e) * e
    }));
    (n, u)
}
impl CovariantTransport {
    pub fn new(
        source: &AxbiSource,
        reference: GeometrySnapshot,
        n_energy: usize,
        q_min: f64,
        q_max: f64,
    ) -> Result<Self, ForwardError> {
        reference.volume_factor()?;
        if !(1..=1024).contains(&n_energy)
            || !q_min.is_finite()
            || q_min <= 0.0
            || !q_max.is_finite()
            || q_max <= q_min
            || q_max > 50000.0
            || source.angular_cells.is_empty()
            || source.spectral_cells.is_empty()
        {
            return Err(bad("AXBI_COVARIANT_GRID_DOMAIN"));
        }
        let span = (q_max / q_min).ln();
        let mut edges: Vec<_> = (0..=n_energy)
            .map(|i| q_min * (span * i as f64 / n_energy as f64).exp())
            .collect();
        edges[0] = q_min;
        edges[n_energy] = q_max;
        if edges.windows(2).any(|p| p[0] >= p[1]) {
            return Err(bad("AXBI_COVARIANT_GRID_RESOLUTION"));
        }
        let source_norms: Vec<_> = source
            .spectral_cells
            .iter()
            .map(|c| source_moments(c.lower_ev, c.upper_ev).0)
            .collect();
        if source_norms.iter().any(|n| !n.is_finite() || *n <= 0.0) {
            return Err(bad("AXBI_COVARIANT_SOURCE_DOMAIN"));
        }
        Ok(Self {
            reference,
            source: source.clone(),
            edges,
            source_norms,
            prepare_pool: Arc::new(OrderedWorkerPool::new(1)?),
            general_history: None,
        })
    }
    /// Construct the persistent pool once, before a production run. Clones share
    /// the bounded pool; Newton residuals never create worker threads.
    pub fn with_threads(mut self, width: usize) -> Result<Self, ForwardError> {
        self.prepare_pool = Arc::new(OrderedWorkerPool::new(width)?);
        Ok(self)
    }
    pub fn transport_threads(&self) -> usize {
        self.prepare_pool.width()
    }
    pub(crate) fn shared_pool(&self) -> Arc<OrderedWorkerPool> {
        Arc::clone(&self.prepare_pool)
    }
    /// Append high cells without changing any existing edge bits.
    pub fn extend_high_cells(mut self,extra:usize)->Result<Self,ForwardError>{
        let n=self.n_energy();
        if n+extra>1024{return Err(bad("AXBI_COVARIANT_GRID_RESOLUTION"))}
        let ratio=(self.edges[n]/self.edges[0]).ln()/n as f64;
        let top=self.edges[n];
        for k in 1..=extra{let q=top*(ratio*k as f64).exp();
            if !q.is_finite()||q>50000.||q<=*self.edges.last().unwrap(){return Err(bad("AXBI_COVARIANT_GRID_DOMAIN"))}
            self.edges.push(q);
        }
        Ok(self)
    }
    pub fn n_energy(&self) -> usize {
        self.edges.len() - 1
    }
    pub fn cell_count(&self) -> usize {
        self.n_energy() * self.source.angular_cells.len()
    }
    pub fn edges(&self) -> &[f64] {
        &self.edges
    }
    pub fn empty_state(&self) -> PhotonState {
        PhotonState {
            number: vec![0.0; self.cell_count()],
            energy_ref: vec![0.0; self.cell_count()],
            support_lo: vec![0.0; self.cell_count()],
            support_hi: vec![0.0; self.cell_count()],
        }
    }
    pub fn validate_state(&self, state: &PhotonState) -> Result<(), ForwardError> {
        if [
            &state.number,
            &state.energy_ref,
            &state.support_lo,
            &state.support_hi,
        ]
        .iter()
        .any(|a| a.len() != self.cell_count())
        {
            return Err(bad("AXBI_COVARIANT_STATE_SHAPE"));
        }
        for k in 0..self.cell_count() {
            let (n, u, lo, hi) = (
                state.number[k],
                state.energy_ref[k],
                state.support_lo[k],
                state.support_hi[k],
            );
            if ![n, u, lo, hi].iter().all(|&v| nonnegative(v)) {
                return Err(bad("AXBI_COVARIANT_STATE_DOMAIN"));
            }
            if n == 0.0 {
                if u != 0.0 || lo != 0.0 || hi != 0.0 {
                    return Err(bad("AXBI_COVARIANT_EMPTY_SUPPORT"));
                }
            } else {
                let i = k % self.n_energy();
                let mean = support_mean(lo, hi, n, u);
                if lo < self.edges[i]
                    || hi > self.edges[i + 1]
                    || lo > hi
                    || !mean.is_finite()
                    || (lo == hi && u != lo * n)
                    || (lo != hi && (u < lo * n || u > hi * n || mean < lo || mean > hi))
                {
                    return Err(bad("AXBI_COVARIANT_SUPPORT_DOMAIN"));
                }
            }
        }
        Ok(())
    }
    pub fn with_general_history(mut self,h:crate::general_history::GeneralHistory)->Result<Self,ForwardError>{
        if h.len()!=self.source.angular_cells.len(){return Err(bad("GENERAL_HISTORY_SIZE"))}
        self.general_history=Some(Arc::new(h));Ok(self)
    }
    pub fn general_history(&self)->Option<&crate::general_history::GeneralHistory>{self.general_history.as_deref()}
    pub(crate) fn restore_general_history(&mut self,h:crate::general_history::GeneralHistory){self.general_history=Some(Arc::new(h));}

    pub fn set_general_interval(&mut self,p:Vec<crate::general_history::HistoryPoint>)->Result<(),ForwardError>{
        let h=self.general_history.as_mut().ok_or(bad("GENERAL_HISTORY_MODE"))?;
        Arc::make_mut(h).replace_interval(p)
    }

    pub fn ray_geometry(&self, now: &GeometrySnapshot) -> Result<Vec<RayGeometry>, ForwardError> {
        if let Some(h)=&self.general_history {
            if now.scale_factors[0]!=now.scale_factors[1] || now.scale_factors[1]!=now.scale_factors[2]{return Err(bad("GENERAL_HISTORY_CLOCK"))}
            return Ok(h.rays(now.scale_factors[0])?.0);
        }
        now.volume_factor()?;
        let isotropic = self
            .reference
            .scale_factors
            .windows(2)
            .all(|x| x[0] == x[1])
            && now.scale_factors.windows(2).all(|x| x[0] == x[1]);
        let mut result = Vec::with_capacity(self.source.angular_cells.len());
        for a in &self.source.angular_cells {
            let (scale, mu, jac) = if isotropic {
                (
                    self.reference.scale_factors[0] / now.scale_factors[0],
                    a.mu,
                    1.0,
                )
            } else {
                let ray =
                    CharacteristicRay::new(1.0, [(1.0 - a.mu * a.mu).sqrt(), 0.0, a.mu], 0.0)?;
                let moved = ray.pullback(&self.reference, now)?;
                (
                    moved.energy_ev,
                    moved.direction[2],
                    ray.solid_angle_jacobian(&self.reference, now)?,
                )
            };
            if !scale.is_finite() || scale <= 0.0 || !nonnegative(a.count_fraction * jac) {
                return Err(bad("AXBI_COVARIANT_GEOMETRY_DOMAIN"));
            }
            result.push(RayGeometry {
                scale,
                mu,
                angular_weight: a.count_fraction * jac,
            });
        }
        let norm = sum(result.iter().map(|g| g.angular_weight));
        if !norm.is_finite() || norm <= 0.0 {
            return Err(bad("AXBI_COVARIANT_ANGLE_DOMAIN"));
        }
        for g in &mut result {
            g.angular_weight /= norm;
        }
        Ok(result)
    }
    pub fn inventory(
        &self,
        state: &PhotonState,
        now: &GeometrySnapshot,
    ) -> Result<(f64, f64), ForwardError> {
        self.validate_state(state)?;
        let rays = self.ray_geometry(now)?;
        let n = sum(state.number.iter().copied());
        let u = sum(state
            .energy_ref
            .iter()
            .enumerate()
            .map(|(k, &u)| u * rays[k / self.n_energy()].scale));
        if !nonnegative(n) || !nonnegative(u) {
            return Err(bad("AXBI_COVARIANT_INVENTORY"));
        }
        Ok((n, u))
    }
    /// Test/point-source helper: a true delta keeps equal physical support.
    pub fn add_delta(
        &self,
        state: &mut PhotonState,
        ray: usize,
        q: f64,
        number: f64,
    ) -> Result<(), ForwardError> {
        self.validate_state(state)?;
        if ray >= self.source.angular_cells.len()
            || !nonnegative(number)
            || !q.is_finite()
            || q < self.edges[0]
            || q > *self.edges.last().unwrap()
        {
            return Err(bad("AXBI_COVARIANT_DELTA_DOMAIN"));
        }
        if number == 0.0 {
            return Ok(());
        }
        let i = self
            .edges
            .partition_point(|&e| e <= q)
            .saturating_sub(1)
            .min(self.n_energy() - 1);
        let k = ray * self.n_energy() + i;
        let mut next = state.clone();
        add_support(&mut next, k, number, q * number, q, q);
        self.validate_state(&next)?;
        *state = next;
        Ok(())
    }
    pub fn inject(
        &self,
        state: &mut PhotonState,
        now: &GeometrySnapshot,
        zbar: f64,
        dt_s: f64,
    ) -> Result<SourceLedger, ForwardError> {
        self.validate_state(state)?;
        if !nonnegative(dt_s) {
            return Err(bad("AXBI_COVARIANT_SOURCE_DT"));
        }
        let amount = self.source.at_redshift(zbar)?.per_h_s * dt_s;
        if !nonnegative(amount) {
            return Err(bad("AXBI_COVARIANT_SOURCE_AMOUNT"));
        }
        let rays = self.ray_geometry(now)?;
        // Check full emission support before any mutation or partial deposition.
        for ray in &rays {
            for c in &self.source.spectral_cells {
                if c.lower_ev / ray.scale < self.edges[0]
                    || c.upper_ev / ray.scale > *self.edges.last().unwrap()
                {
                    return Err(bad("AXBI_COVARIANT_SOURCE_OUTSIDE_GRID"));
                }
            }
        }
        let mut next = state.clone();
        let mut ledger = SourceLedger::default();
        for (j, ray) in rays.iter().enumerate() {
            for (s, c) in self.source.spectral_cells.iter().enumerate() {
                let amp = amount * ray.angular_weight * c.photon_fraction / self.source_norms[s];
                if amp == 0.0 {
                    continue;
                }
                for i in 0..self.n_energy() {
                    let lo = c.lower_ev.max(self.edges[i] * ray.scale);
                    let hi = c.upper_ev.min(self.edges[i + 1] * ray.scale);
                    if hi <= lo {
                        continue;
                    }
                    let (n, u) = source_moments(lo, hi);
                    let n = amp * n;
                    let u = amp * u;
                    // Grid-edge roundoff must not expand the cell's support.
                    let qlo = if lo == self.edges[i] * ray.scale {
                        self.edges[i]
                    } else {
                        lo / ray.scale
                    };
                    let qhi = if hi == self.edges[i + 1] * ray.scale {
                        self.edges[i + 1]
                    } else {
                        hi / ray.scale
                    };
                    add_support(
                        &mut next,
                        j * self.n_energy() + i,
                        n,
                        u / ray.scale,
                        qlo,
                        qhi,
                    );
                    ledger.added_photons_per_h += n;
                    ledger.added_energy_ev_per_h += u;
                }
            }
        }
        self.validate_state(&next)?;
        *state = next;
        Ok(ledger)
    }
    pub fn prepare(
        &self,
        state: &PhotonState,
        now: &GeometrySnapshot,
    ) -> Result<PreparedAbsorption, ForwardError> {
        if self.prepare_pool.width() == 1 {
            return self.prepare_legacy_serial(state, now);
        }
        self.validate_state(state)?;
        let rays = Arc::new(self.ray_geometry(now)?);
        let snapshot = Arc::new(state.clone());
        let work_state = Arc::clone(&snapshot);
        let n_energy = self.n_energy();
        let cells = self.prepare_pool.map_ordered(self.cell_count(), move |k| {
            prepare_cell(k, &work_state, rays[k / n_energy].scale)
        })?;
        let mut nodes = Vec::new();
        let mut diagnostics = QuadratureDiagnostics::default();
        // Original cell order and each cell's original node order. Each tail
        // diagnostic has exactly one += per cell in cell_quadrature; replaying
        // these individual terms preserves the original addition association.
        for cell in cells {
            diagnostics.max_count_relative_defect = diagnostics
                .max_count_relative_defect
                .max(cell.diagnostics.max_count_relative_defect);
            diagnostics.max_energy_relative_defect = diagnostics
                .max_energy_relative_defect
                .max(cell.diagnostics.max_energy_relative_defect);
            diagnostics.max_asymptotic_mean_defect_ev = diagnostics
                .max_asymptotic_mean_defect_ev
                .max(cell.diagnostics.max_asymptotic_mean_defect_ev);
            diagnostics.omitted_tail_number_bound_per_h +=
                cell.diagnostics.omitted_tail_number_bound_per_h;
            diagnostics.omitted_tail_energy_bound_ev_per_h +=
                cell.diagnostics.omitted_tail_energy_bound_ev_per_h;
            diagnostics.omitted_tail_endpoint_moment_bound_ev_per_h +=
                cell.diagnostics.omitted_tail_endpoint_moment_bound_ev_per_h;
            nodes.extend(cell.nodes);
        }
        Ok(PreparedAbsorption {
            template: Arc::unwrap_or_clone(snapshot),
            nodes,
            diagnostics,
        })
    }
    pub fn prepare_legacy_serial(
        &self,
        state: &PhotonState,
        now: &GeometrySnapshot,
    ) -> Result<PreparedAbsorption, ForwardError> {
        self.validate_state(state)?;
        let rays = self.ray_geometry(now)?;
        let mut prepared = PreparedAbsorption {
            template: state.clone(),
            nodes: Vec::new(),
            diagnostics: QuadratureDiagnostics::default(),
        };
        let provider = AtomicProvider::reference();
        let species = [Absorber::HI, Absorber::HeI, Absorber::HeII];
        let model = HHeModel::controlled_fixture();
        for k in 0..self.cell_count() {
            let n = state.number[k];
            if n == 0.0 {
                continue;
            }
            let r = rays[k / self.n_energy()].scale;
            let weights = cell_quadrature(
                state.support_lo[k],
                state.support_hi[k],
                n,
                state.energy_ref[k],
                r,
                &mut prepared.diagnostics,
            )?;
            for (q, number) in weights {
                let e = q * r;
                let mut sigma = [0.0; 3];
                let mut excess = [0.0; 3];
                for a in 0..3 {
                    sigma[a] = provider.cross_section(species[a], e)?;
                    if sigma[a] > 0.0 {
                        excess[a] = e - model.threshold_ev[a];
                    }
                }
                prepared.nodes.push(AbsorptionNode {
                    cell: k,
                    q,
                    number,
                    sigma,
                    excess_ev: excess,
                });
            }
        }
        Ok(prepared)
    }
    pub fn evaluate(
        &self,
        prepared: &PreparedAbsorption,
        absorber_cm3: [f64; 3],
        n_h_cm3: f64,
        dt_s: f64,
    ) -> Result<AbsorptionResult, ForwardError> {
        prepared.evaluate_for_cell_count(self.cell_count(), absorber_cm3, n_h_cm3, dt_s)
    }
}
struct PreparedCell {
    nodes: Vec<AbsorptionNode>,
    diagnostics: QuadratureDiagnostics,
}
fn prepare_cell(k: usize, state: &PhotonState, r: f64) -> Result<PreparedCell, ForwardError> {
    prepare_cell_extra(k,state,r,&[],false)
}
fn prepare_cell_extra(k:usize,state:&PhotonState,r:f64,extra:&[f64],fixed:bool)->Result<PreparedCell,ForwardError>{
    let mut diagnostics = QuadratureDiagnostics::default();
    let n = state.number[k];
    if n == 0.0 {
        return Ok(PreparedCell {
            nodes: Vec::new(),
            diagnostics,
        });
    }
    let weights = cell_quadrature_extra(
        state.support_lo[k],
        state.support_hi[k],
        n,
        state.energy_ref[k],
        r,
        &mut diagnostics,
        extra,
        fixed,
    )?;
    let provider = AtomicProvider::reference();
    let species = [Absorber::HI, Absorber::HeI, Absorber::HeII];
    let model = HHeModel::controlled_fixture();
    let mut nodes = Vec::with_capacity(weights.len());
    for (q, number) in weights {
        let e = q * r;
        let mut sigma = [0.0; 3];
        let mut excess = [0.0; 3];
        for a in 0..3 {
            sigma[a] = provider.cross_section(species[a], e)?;
            if sigma[a] > 0.0 {
                excess[a] = e - model.threshold_ev[a];
            }
        }
        nodes.push(AbsorptionNode {
            cell: k,
            q,
            number,
            sigma,
            excess_ev: excess,
        });
    }
    Ok(PreparedCell { nodes, diagnostics })
}

fn add_support(s: &mut PhotonState, k: usize, n: f64, u: f64, lo: f64, hi: f64) {
    if n == 0.0 {
        return;
    }
    if s.number[k] == 0.0 {
        s.support_lo[k] = lo;
        s.support_hi[k] = hi;
    } else {
        s.support_lo[k] = s.support_lo[k].min(lo);
        s.support_hi[k] = s.support_hi[k].max(hi);
    }
    s.number[k] += n;
    s.energy_ref[k] += u;
}

/// Positive quadrature of the bounded exponential, followed by a positive
/// discrete exponential tilt that reproduces the input number and energy.
fn cell_quadrature(lo:f64,hi:f64,n:f64,u:f64,r:f64,diagnostics:&mut QuadratureDiagnostics)->Result<Vec<(f64,f64)>,ForwardError>{
    cell_quadrature_extra(lo,hi,n,u,r,diagnostics,&[],false)
}
fn cell_quadrature_extra(
    lo: f64,
    hi: f64,
    n: f64,
    u: f64,
    r: f64,
    diagnostics: &mut QuadratureDiagnostics,
    extra:&[f64],
    fixed:bool,
) -> Result<Vec<(f64, f64)>, ForwardError> {
    let mean = support_mean(lo, hi, n, u);
    if lo == hi {
        if u != lo * n {
            return Err(bad("AXBI_COVARIANT_DELTA_MOMENT"));
        }
        return Ok(vec![(lo, n)]);
    }
    if mean == lo || mean == hi {
        if mean < lo || mean > hi {
            return Err(bad("AXBI_COVARIANT_DELTA_MOMENT"));
        }
        return Ok(vec![(mean, n)]);
    }
    let width = hi - lo;
    let gap = (mean - lo).min(hi - mean);
    let beta = match positive_reconstruct(lo, hi, mean) {
        Ok(fit) => fit.beta,
        Err(_) => {
            // For |beta|>30, coth(beta)-1 differs from one by <1.76e-26.
            let b = width / (2.0 * gap);
            if !b.is_finite() || b <= 30.0 {
                return Err(bad("AXBI_COVARIANT_RECONSTRUCTION_DOMAIN"));
            }
            diagnostics.max_asymptotic_mean_defect_ev = diagnostics
                .max_asymptotic_mean_defect_ev
                .max(width * (-2.0 * b).exp() / -(-2.0 * b).exp_m1());
            if mean < 0.5 * (lo + hi) {
                -b
            } else {
                b
            }
        }
    };
    let steep = beta.abs();
    let mut points = Vec::new();
    points.push(lo);
    for cut in FIT_THRESHOLDS_EV {
        let q = cut / r;
        if q > lo && q < hi {
            points.push(q);
        }
    }
    for &q in extra {if q>lo&&q<hi{points.push(q);}}
    points.push(hi);
    points.sort_by(f64::total_cmp);
    if !extra.is_empty(){points.dedup_by(|a,b|*a==*b);}

    let mut base = Vec::new();
    // Extra cuts contain 26 explicit uniform panels only in the bounded probe.
    if fixed&&steep>40.{return Err(bad("C4AE_COMMON_DOMAIN"));}
    if steep <= 30.0 || fixed {
        for pair in points.windows(2) {
            let panels = if fixed {1} else {((pair[1] - pair[0]) / width * 2.0 * steep / 3.0)
                .ceil()
                .max(1.0) as usize};
            for p in 0..panels {
                let a = pair[0] + (pair[1] - pair[0]) * p as f64 / panels as f64;
                let b = pair[0] + (pair[1] - pair[0]) * (p + 1) as f64 / panels as f64;
                let half = (b - a) * 0.5;
                for i in 0..8 {
                    let q = (a + b) * 0.5 + half * X8[i];
                    let x = 2.0 * (q - lo) / width - 1.0;
                    let weight = W8[i] * half / width * (beta * x - steep).exp();
                    if weight > 0.0 {
                        base.push((q, weight));
                    }
                }
            }
        }
    } else {
        let endpoint = if beta > 0.0 { hi } else { lo };
        let distance = width / (2.0 * steep);
        let ymax = (2.0 * steep).min(48.0);
        let mut ypoints = vec![0.0, ymax];
        for q in points {
            let y = (endpoint - q) * beta.signum() / distance;
            if y > 0.0 && y < ymax {
                ypoints.push(y);
            }
        }
        for p in 1..16 {
            let y = 3.0 * p as f64;
            if y < ymax {
                ypoints.push(y);
            }
        }
        ypoints.sort_by(f64::total_cmp);
        for pair in ypoints.windows(2) {
            let half = 0.5 * (pair[1] - pair[0]);
            for i in 0..8 {
                let y = 0.5 * (pair[0] + pair[1]) + half * X8[i];
                let q = endpoint - beta.signum() * distance * y;
                let weight = W8[i] * half * (-y).exp();
                if weight > 0.0 {
                    base.push((q, weight));
                }
            }
        }
        let tail = (-48.0_f64).exp() / -(-2.0 * steep).exp_m1();
        diagnostics.omitted_tail_number_bound_per_h += n * tail;
        diagnostics.omitted_tail_energy_bound_ev_per_h += n * hi * tail;
        diagnostics.omitted_tail_endpoint_moment_bound_ev_per_h += n * distance * 49.0 * tail;
    }
    if base.len() > MAX_NODES_PER_CELL || base.is_empty() {
        return Err(bad("AXBI_COVARIANT_QUADRATURE_CAP"));
    }
    let node_lo = base.iter().map(|x| x.0).fold(f64::INFINITY, f64::min);
    let node_hi = base.iter().map(|x| x.0).fold(f64::NEG_INFINITY, f64::max);
    if mean < node_lo || mean > node_hi {
        return Err(bad("AXBI_COVARIANT_QUADRATURE_CAP"));
    }
    let scale = gap;
    let eval = |lambda: f64| -> (Vec<f64>, f64, f64) {
        let logs: Vec<_> = base
            .iter()
            .map(|&(q, w)| w.ln() + lambda * (q - mean) / scale)
            .collect();
        let max = logs.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let weights: Vec<_> = logs.iter().map(|l| (l - max).exp()).collect();
        let total = sum(weights.iter().copied());
        let m = sum(base
            .iter()
            .zip(&weights)
            .map(|(&(q, _), w)| w * ((q - mean) / scale)))
            / total;
        let second = sum(base
            .iter()
            .zip(&weights)
            .map(|(&(q, _), w)| w * ((q - mean) / scale).powi(2)))
            / total;
        (weights, m, (second - m * m).max(0.0))
    };
    let (mut lower, mut upper) = (-1.0, 1.0);
    for _ in 0..32 {
        if eval(lower).1 <= 0.0 {
            break;
        }
        lower *= 2.0;
    }
    for _ in 0..32 {
        if eval(upper).1 >= 0.0 {
            break;
        }
        upper *= 2.0;
    }
    if eval(lower).1 > 0.0 || eval(upper).1 < 0.0 {
        return Err(bad("AXBI_COVARIANT_TILT_BRACKET"));
    }
    let mut lambda = 0.0;
    for _ in 0..80 {
        let (_, m, variance) = eval(lambda);
        if m.abs() < 8.0 * f64::EPSILON {
            break;
        }
        if m < 0.0 {
            lower = lambda;
        } else {
            upper = lambda;
        }
        let candidate = lambda - m / variance;
        lambda = if candidate.is_finite() && candidate > lower && candidate < upper {
            candidate
        } else {
            0.5 * (lower + upper)
        };
    }
    let (weights, _, _) = eval(lambda);
    let norm = sum(weights.iter().copied());
    let result: Vec<_> = base
        .iter()
        .zip(weights)
        .map(|(&(q, _), w)| (q, n * (w / norm)))
        .collect();
    let count_defect = (sum(result.iter().map(|x| x.1)) - n).abs();
    let energy_defect = (sum(result.iter().map(|x| x.0 * x.1)) - u).abs();
    let energy_scale = u.abs().max(n * width);
    if count_defect > 64.0 * f64::EPSILON * n || energy_defect > 128.0 * f64::EPSILON * energy_scale
    {
        return Err(bad("AXBI_COVARIANT_MOMENT_FIT"));
    }
    diagnostics.max_count_relative_defect =
        diagnostics.max_count_relative_defect.max(count_defect / n);
    diagnostics.max_energy_relative_defect = diagnostics
        .max_energy_relative_defect
        .max(energy_defect / energy_scale);
    Ok(result)
}

/// Diagnostic passive-compartment partition. Production callers are unchanged.
#[derive(Clone, Debug)]
pub struct HiPartition {
    pub active: PhotonState,
    pub inactive_number: Vec<f64>,
    pub inactive_energy_ref: Vec<f64>,
    pub diagnostics: QuadratureDiagnostics,
    pub quadrature_nodes: usize,
}
impl CovariantTransport {
    /// Pure restriction at actual HI fit energy. Below-HI photons retain their
    /// original reference cell and both moments; threshold equality is active.
    pub fn partition_below_hi(
        &self,
        state: &PhotonState,
        now: &GeometrySnapshot,
    ) -> Result<HiPartition, ForwardError> {
        self.validate_state(state)?;
        let rays = self.ray_geometry(now)?;
        let mut out = HiPartition {
            active: self.empty_state(),
            inactive_number: vec![0.0; self.cell_count()],
            inactive_energy_ref: vec![0.0; self.cell_count()],
            diagnostics: QuadratureDiagnostics::default(),
            quadrature_nodes: 0,
        };
        for k in 0..self.cell_count() {
            let (n, u, lo, hi) = (
                state.number[k],
                state.energy_ref[k],
                state.support_lo[k],
                state.support_hi[k],
            );
            if n == 0.0 {
                continue;
            }
            let r = rays[k / self.n_energy()].scale;
            if hi * r < FIT_THRESHOLDS_EV[0] {
                out.inactive_number[k] = n;
                out.inactive_energy_ref[k] = u;
                continue;
            }
            if lo * r >= FIT_THRESHOLDS_EV[0] {
                out.active.number[k] = n;
                out.active.energy_ref[k] = u;
                out.active.support_lo[k] = lo;
                out.active.support_hi[k] = hi;
                continue;
            }
            let cut = FIT_THRESHOLDS_EV[0] / r;
            let nodes = cell_quadrature(lo, hi, n, u, r, &mut out.diagnostics)?;
            out.quadrature_nodes += nodes.len();
            let active: Vec<_> = nodes
                .iter()
                .copied()
                .filter(|&(q, _)| q * r >= FIT_THRESHOLDS_EV[0])
                .collect();
            let passive: Vec<_> = nodes
                .iter()
                .copied()
                .filter(|&(q, _)| q * r < FIT_THRESHOLDS_EV[0])
                .collect();
            let (an, au) = restricted_moments(&active, lo.max(cut), hi);
            let (pn, pu) = restricted_moments(&passive, lo, hi.min(cut));
            let nd = (an + pn - n).abs();
            let uscale = u.abs().max(n * (hi - lo));
            let ud = (au + pu - u).abs();
            if nd > 64.0 * f64::EPSILON * n || ud > 128.0 * f64::EPSILON * uscale {
                return Err(bad("AXBI_HI_PARTITION_MOMENT_DEFECT"));
            }
            if an > 0.0 {
                out.active.number[k] = an;
                out.active.energy_ref[k] = au;
                out.active.support_lo[k] = lo.max(cut);
                out.active.support_hi[k] = hi;
            }
            if !nonnegative(pn) || !nonnegative(pu) || pu < lo * pn || pu > hi.min(cut) * pn {
                return Err(bad("AXBI_HI_PARTITION_PASSIVE_SUPPORT"));
            }
            out.inactive_number[k] = pn;
            out.inactive_energy_ref[k] = pu;
        }
        self.validate_state(&out.active)?;
        Ok(out)
    }
}
fn restricted_moments(nodes: &[(f64, f64)], lo: f64, hi: f64) -> (f64, f64) {
    let n = sum(nodes.iter().map(|&(_, n)| n));
    if n == 0.0 {
        return (0.0, 0.0);
    }
    let lower = sum(nodes.iter().map(|&(q, n)| (q - lo) * n));
    let upper = sum(nodes.iter().map(|&(q, n)| (hi - q) * n));
    let u = if lower <= upper {
        lo.mul_add(n, lower)
    } else {
        hi.mul_add(n, -upper)
    };
    (n, u)
}

impl CovariantTransport {
    /// Transactional repeated passive-pool addition in fixed reference cells.
    /// Centered moments preserve endpoint realizability without clipping.
    pub fn merge_inactive(
        &self,
        number: &mut Vec<f64>,
        energy_ref: &mut Vec<f64>,
        added_number: &[f64],
        added_energy_ref: &[f64],
    ) -> Result<(), ForwardError> {
        if [
            number.len(),
            energy_ref.len(),
            added_number.len(),
            added_energy_ref.len(),
        ]
        .iter()
        .any(|&n| n != self.cell_count())
        {
            return Err(bad("AXBI_INACTIVE_MERGE_SHAPE"));
        }
        let mut next_n = vec![0.0; self.cell_count()];
        let mut next_u = vec![0.0; self.cell_count()];
        for k in 0..self.cell_count() {
            let lo = self.edges[k % self.n_energy()];
            let hi = self.edges[k % self.n_energy() + 1];
            let (n0, u0, n1, u1) = (
                number[k],
                energy_ref[k],
                added_number[k],
                added_energy_ref[k],
            );
            if ![n0, u0, n1, u1].iter().all(|&v| nonnegative(v))
                || u0 < lo * n0
                || u0 > hi * n0
                || u1 < lo * n1
                || u1 > hi * n1
            {
                return Err(bad("AXBI_INACTIVE_MERGE_SUPPORT"));
            }
            if n1 == 0.0 {
                next_n[k] = n0;
                next_u[k] = u0;
                continue;
            }
            if n0 == 0.0 {
                next_n[k] = n1;
                next_u[k] = u1;
                continue;
            }
            let n = n0 + n1;
            let lower = (u0 - lo * n0) + (u1 - lo * n1);
            let upper = (hi * n0 - u0) + (hi * n1 - u1);
            let u = if lower <= upper {
                lo.mul_add(n, lower)
            } else {
                hi.mul_add(n, -upper)
            };
            if !nonnegative(n) || !nonnegative(u) || u < lo * n || u > hi * n {
                return Err(bad("AXBI_INACTIVE_MERGE_REALIZABILITY"));
            }
            let scale = (u0 + u1).abs().max(n * (hi - lo));
            if (u - (u0 + u1)).abs() > 128.0 * f64::EPSILON * scale {
                return Err(bad("AXBI_INACTIVE_MERGE_MOMENT_DEFECT"));
            }
            next_n[k] = n;
            next_u[k] = u;
        }
        *number = next_n;
        *energy_ref = next_u;
        Ok(())
    }
}

include!("axbi_heii_split.rs");

include!("axbi_multithreshold.rs");

include!("axbi_reactive_bands.rs");
