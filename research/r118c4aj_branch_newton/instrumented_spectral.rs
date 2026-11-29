//! Isotropic FLRW reference x=E/(k_B T_gamma), signed occupation distortion.
//! Research subflow: no angular transport or implicit general gas coupling.
use crate::{ff_balance::gaunt, ForwardError};
fn bad() -> ForwardError {
    ForwardError::InvalidInput("SPECTRAL_FF_DOMAIN")
}
#[derive(Clone, Debug)]
pub struct SpectralFf {
    x: Vec<f64>,
    delta: Vec<f64>,
    dl: f64,
    c3o_cov:Vec<f64>,
    c3o_cov_work:f64,
}
#[derive(Debug, Clone, Copy)]
pub struct Exchange {
    pub net: f64,
    pub emission: f64,
    pub thin_net: f64,
    pub planck_abs: f64,
    pub max_tau: f64,
    pub thick_cells: usize,
    pub absolute_ratio: f64,
}
fn mixed(t: f64, f: f64, u: f64) -> Result<f64, ForwardError> {
    let g2 = 13.605693122994 / (8.617333262145e-5 * t);
    Ok((1. - f) * gaunt(g2, u)? + f * gaunt(4. * g2, u)?)
}
fn norm(t: f64, f: f64) -> Result<f64, ForwardError> {
    let lo = 1e-10_f64.ln();
    let dl = (60_f64.ln() - lo) / 2048.;
    let mut v = 0.;
    for i in 0..=2048 {
        let x = (lo + dl * i as f64).exp();
        let w = if i == 0 || i == 2048 {
            1.
        } else if i % 2 == 0 {
            2.
        } else {
            4.
        };
        v += w * x * (-x).exp() * mixed(t, f, x)?;
    }
    Ok(v * dl / 3.)
}
fn pl(x: f64) -> f64 {
    1. / x.exp_m1()
}
impl SpectralFf {
    pub fn new(xmin: f64, xmax: f64, n: usize) -> Result<Self, ForwardError> {
        if !xmin.is_finite() || !xmax.is_finite() || xmin <= 0. || xmax <= xmin || n < 16 {
            return Err(bad());
        }
        let dl = (xmax / xmin).ln() / n as f64;
        Ok(Self {
            x: (0..n)
                .map(|i| xmin * ((i as f64 + 0.5) * dl).exp())
                .collect(),
            delta: vec![0.; n],
            dl,
            c3o_cov:vec![0.;n],
            c3o_cov_work:0.,
        })
    }
    pub fn nodes(&self) -> &[f64] {
        &self.x
    }
    pub fn distortion(&self) -> &[f64] {
        &self.delta
    }
    /// Load a signed distortion only on the same immutable frequency grid.
    /// The caller binds grid identity; invalid payloads leave state unchanged.
    pub fn restore_distortion(&mut self, d: &[f64]) -> Result<(), ForwardError> {
        if d.len() != self.x.len()
            || d.iter()
                .zip(&self.x)
                .any(|(&v, &x)| !v.is_finite() || v + pl(x) < 0. || !(v + pl(x)).is_finite())
        {
            return Err(bad());
        }
        self.delta.copy_from_slice(d);
        Ok(())
    }
    fn phase(&self, x: f64, bb: f64) -> f64 {
        bb * 15. / std::f64::consts::PI.powi(4) * x.powi(4) * self.dl
    }
    pub fn energy(&self, bb: f64) -> Result<f64, ForwardError> {
        if !bb.is_finite() || bb <= 0. || self.x.len() != self.delta.len() {
            return Err(bad());
        }
        Ok(self
            .x
            .iter()
            .zip(&self.delta)
            .map(|(&x, &d)| self.phase(x, bb) * d)
            .sum())
    }
    /// B is the original gross integrated emission per H over the frozen step.
    /// Absolute normalization replaces B only when explicitly selected.
    pub fn advance(
        &mut self,
        t: f64,
        tc: f64,
        frac: f64,
        b: f64,
        bb: f64,
        absolute: bool,
    ) -> Result<Exchange, ForwardError> {
        if ![t, tc, frac, b, bb].iter().all(|x| x.is_finite())
            || t <= 0.
            || tc <= 0.
            || bb <= 0.
            || b < 0.
            || !(0. ..=1.).contains(&frac)
            || self.x.len() != self.delta.len()
        {
            return Err(bad());
        }
        let gnorm = norm(t, frac)?;
        let ratio = 1.4255566872911698e-27 * gnorm
            / (1.43e-27 * (1.1 + 0.34 * (-(5.5 - t.log10()).powi(2) / 3.).exp()));
        let b = if absolute { b * ratio } else { b };
        let r = tc / t;
        let mut q = Exchange {
            net: 0.,
            emission: 0.,
            thin_net: 0.,
            planck_abs: 0.,
            max_tau: 0.,
            thick_cells: 0,
            absolute_ratio: ratio,
        };
        let mut next = self.delta.clone();
        for (i, &x) in self.x.iter().enumerate() {
            let u = r * x;
            let p = self.phase(x, bb);
            let g = mixed(t, frac, u)?;
            let amp = b / gnorm * u * g * self.dl;
            let birth = amp * (-u).exp();
            let tau = amp * (-(-u).exp_m1()) / p;
            let fp = pl(x);
            let fe = pl(u);
            let d = self.delta[i];
            if ![tau, d, fp, fe, p].iter().all(|v| v.is_finite()) || tau < 0. || fp + d < 0. {
                return Err(bad());
            }
            let dd = (fe - fp - d) * (-(-tau).exp_m1());
            // When relaxation rounds to complete thermalization, use exact target
            // distortion rather than subtracting nearly equal large occupations.
            next[i] = if tau > 36. {
                fe - fp + (d - (fe - fp)) * (-tau).exp()
            } else {
                d + dd
            };
            if next[i] + fp < 0. || !next[i].is_finite() {
                return Err(bad());
            }
            q.net += p * (next[i] - d);
            q.emission += birth;
            let abs = p * tau * fp;
            q.planck_abs += abs;
            q.thin_net += birth - abs;
            q.max_tau = q.max_tau.max(tau);
            q.thick_cells += usize::from(tau >= 1.);
        }
        self.delta = next;
        Ok(q)
    }
}

/// Isotropic reference blackbody energy per H in eV, with nH in cm^-3.
pub fn blackbody_per_h(tc: f64, nh: f64) -> Result<f64, ForwardError> {
    let a = 8. * std::f64::consts::PI.powi(5) * 1.380649e-23_f64.powi(4)
        / (15. * 6.62607015e-34_f64.powi(3) * 299792458_f64.powi(3));
    let e = a * tc.powi(4) / (nh * 1e6) / 1.602176634e-19;
    if !e.is_finite() || e <= 0. {
        return Err(bad());
    }
    Ok(e)
}

// C3J isolated shadow only. Number weights x^3 dl match this native FF grid.
impl SpectralFf {
    fn c3j_sweep(&mut self, theta:f64, dt:f64, parity:usize, bb:f64)->Result<f64,ForwardError>{
        let mut energy=0.;
        for i in (parity..self.x.len()-1).step_by(2){
            let j=i+1;let xi=self.x[i];let xj=self.x[j];let dx=xj-xi;
            let ci=xi.powi(3)*self.dl;let cj=xj.powi(3)*self.dl;
            let fi0=pl(xi);let fj0=pl(xj);let u=self.delta[i];let v=self.delta[j];
            let fi=fi0+u;let fj=fj0+v;
            if fi<0.||fj<0.||!fi.is_finite()||!fj.is_finite(){return Err(bad())}
            let dd=dx/theta;let q=(-dd).exp();let b=-(-dd).exp_m1();let g=(xi*xj).powi(2)*dd/(dx*b);
            let j0=-g*fi0*(1.+fj0)*(-dx).exp()*(dx*(1.-1./theta)).exp_m1();
            let extra=g*b*self.c3o_cov[i];
            let flux=extra+j0+g*((1.+b*fi0)*v+(-q+b*fj0)*u+b*u*v);
            let m=ci*fi+cj*fj;let aa=g*b/(ci*cj);
            let bbcoef=g*(-(1.+b*fi)/cj+(-q+b*fj)/ci);
            let bt=g*(-1./cj-q/ci+b*m/(ci*cj));let cc=g*m/cj;
            let disc=(bt*bt+4.*aa*cc+4.*aa*extra).sqrt();let z=-(-disc*dt).exp_m1();
            let den=disc*(2.-z)-bbcoef*z;
            if !den.is_finite()||den<=0.{return Err(bad())}
            let mut transfer=2.*flux*z/den;
            let lo=-ci*fi;let hi=cj*fj;let tol=64.*f64::EPSILON*m;
            if !transfer.is_finite()||transfer<lo-tol||transfer>hi+tol{return Err(bad())}
            transfer=transfer.max(lo).min(hi);
            self.delta[i]+=transfer/ci;self.delta[j]-=transfer/cj;
            energy-=bb*15./std::f64::consts::PI.powi(4)*dx*transfer;
            // stable separate first-order attribution (not difference of rounded transfers)
            self.c3o_cov_work-=bb*15./std::f64::consts::PI.powi(4)*dx*extra*dt;
        }
        Ok(energy)
    }
    pub fn advance_compton(&mut self,theta:f64,clock:f64,bb:f64)->Result<f64,ForwardError>{
        if theta<=0.||clock<0.||bb<=0.||![theta,clock,bb].iter().all(|v|v.is_finite()){return Err(bad())}
        // Trial only: if a later sweep fails leave receiver byte-identical.
        let mut trial=self.clone();
        let mut q=trial.c3j_sweep(theta,clock/2.,0,bb)?;
        q+=trial.c3j_sweep(theta,clock,1,bb)?;
        q+=trial.c3j_sweep(theta,clock/2.,0,bb)?;
        if trial.delta.iter().zip(&trial.x).any(|(v,x)|!v.is_finite()||v+pl(*x)<0.){return Err(bad())}
        *self=trial;Ok(q)
    }
    pub fn set_c3o_covariance(&mut self,cov:&[f64])->Result<(),ForwardError>{
        if cov.len()!=self.x.len()||cov.iter().any(|v|!v.is_finite()){return Err(bad())}
        self.c3o_cov.copy_from_slice(cov);Ok(())
    }
    pub fn c3o_cov_work(&self)->f64{self.c3o_cov_work}
    pub fn c3j_number(&self)->f64{
        self.x.iter().zip(&self.delta).map(|(x,d)|x.powi(3)*self.dl*d).sum()
    }
}
#[cfg(test)]
mod c3j_checks {
    use super::*;
    #[test]
    fn covariance_response_and_conservation(){
        let mut s=SpectralFf::new(1e-3,10.,128).unwrap();
        let mut c=vec![0.;128];c[60]=1e-4;
        s.set_c3o_covariance(&c).unwrap();
        let q=s.advance_compton(1.,1e-9,1e7).unwrap();
        assert!(q<0. && s.c3o_cov_work()<0.);
        assert!((s.energy(1e7).unwrap()-q).abs()<1e-14);
        assert!(s.c3j_number().abs()<1e-20);
        let d=s.distortion().to_vec();assert!(s.set_c3o_covariance(&[0.]).is_err());assert_eq!(d,s.distortion());
    }
    #[test]
    fn equilibrium_and_conservation(){
        let mut s=SpectralFf::new(1e-10,60.,1024).unwrap();
        assert_eq!(s.advance_compton(1.,1e-8,1e7).unwrap(),0.);
        assert!(s.distortion().iter().all(|x|*x==0.));
        let q=s.advance_compton(0.3,1e-8,1e7).unwrap();
        assert!(q<0.);assert!((s.energy(1e7).unwrap()-q).abs()<1e-13*q.abs());
        assert!(s.c3j_number().abs()<1e-21);
        let d=s.distortion().to_vec();assert!(s.advance_compton(-1.,1e-8,1e7).is_err());assert_eq!(d,s.distortion());
    }
}

// C4AG diagnostic only: immutable source state and native finite subflow responses.
impl SpectralFf {
    pub(crate) fn c4ag_capture(&self,id:usize,t:f64,tc:f64,frac:f64,b:f64,bb:f64,clock:f64)->Result<(),ForwardError>{
        eprintln!("C4AG_SPEC,{id},{t:.17e},{tc:.17e},{frac:.17e},{b:.17e},{bb:.17e},{clock:.17e},{:.17e},{}",self.dl,self.x.len());
        let run=|t:f64,f:f64,b:f64,clock:f64|->Result<(Self,[f64;3]),ForwardError>{
            let mut q=self.clone();
            let c1=q.advance_compton(t/tc,clock/2.,bb)?;
            let ff=q.advance(t,tc,f,b,bb,false)?.net;
            let c2=q.advance_compton(t/tc,clock/2.,bb)?;
            Ok((q,[c1,ff,c2]))
        };
        let (base,q)=run(t,frac,b,clock)?;
        eprintln!("C4AG_SPEC_BASE,{id},{:.17e},{:.17e},{:.17e}",q[0],q[1],q[2]);
        for i in 0..self.x.len(){eprintln!("C4AG_SPEC_NODE,{id},{i},{:.17e},{:.17e},{:.17e},{:.17e}",self.x[i],self.delta[i],self.c3o_cov[i],base.delta[i]);}
        for dir in 0..5{
            let (a,f,z,d)=match dir{0=>(1.,0.,0.,0.),1=>(0.,frac*(1.-frac),0.,0.),2=>(0.,0.,1.,0.),3=>(0.,0.,0.,1.),_=>(1.,0.2*frac*(1.-frac),0.7,0.3)};
            for ep in [1e-3,1e-5,1e-7]{
                for sign in [-1.,1.]{
                    let e=sign*ep;
                    match run(t*(1.+a*e),frac+f*e,b*(1.+z*e),clock*(1.+d*e)){
                        Ok((s,q))=>{
                            eprintln!("C4AG_SPEC_FD,{id},{dir},{e:.17e},{:.17e},{:.17e},{:.17e}",q[0],q[1],q[2]);
                            if dir==4 && ep==1e-5{
                                for (i,v) in s.delta.iter().enumerate(){eprintln!("C4AG_SPEC_FD_NODE,{id},{dir},{e:.17e},{i},{v:.17e}");}
                            }
                        },
                        Err(_)=>eprintln!("C4AG_SPEC_REFUSED,{id},{dir},{e:.17e}"),
                    }
                }
            }
        }
        Ok(())
    }
}

impl SpectralFf {
 pub(crate) fn c4ah_snapshot(&self,id:usize){
  eprintln!("C4AH_GRID,{id},{:.17e},{}",self.dl,self.x.len());
  for i in 0..self.x.len(){eprintln!("C4AH_NODE,{id},{i},{:.17e},{:.17e},{:.17e}",self.x[i],self.delta[i],self.c3o_cov[i]);}
 }
}

// C4AI isolated shadow: four-wide derivative of the existing finite source.
#[derive(Clone, Copy, Debug)]
struct J4 { v:f64, d:[f64;4] }
impl J4 {
    fn new(v:f64)->Self{Self{v,d:[0.;4]}}
    fn basis(v:f64,k:usize)->Self{let mut s=Self::new(v);s.d[k]=1.;s}
    fn map(self,v:f64,a:f64)->Self{Self{v,d:self.d.map(|x|a*x)}}
    fn exp(self)->Self{let v=self.v.exp();self.map(v,v)}
    fn exp_m1(self)->Self{self.map(self.v.exp_m1(),self.v.exp())}
    fn ln(self)->Self{self.map(self.v.ln(),1./self.v)}
    fn log10(self)->Self{self.map(self.v.log10(),1./(self.v*std::f64::consts::LN_10))}
    fn sqrt(self)->Self{let v=self.v.sqrt();self.map(v,0.5/v)}
    fn powf(self,p:f64)->Self{if p==0.{return Self::new(1.)}self.map(self.v.powf(p),p*self.v.powf(p-1.))}
    fn powi(self,p:i32)->Self{if p==0{return Self::new(1.)}self.map(self.v.powi(p),p as f64*self.v.powi(p-1))}
    fn finite(self)->bool{self.v.is_finite()&&self.d.iter().all(|x|x.is_finite())}
}
impl std::ops::Neg for J4 {type Output=Self;fn neg(self)->Self{Self{v:-self.v,d:self.d.map(|x|-x)}}}
impl std::ops::Add for J4 {type Output=Self;fn add(self,b:Self)->Self{Self{v:self.v+b.v,d:std::array::from_fn(|i|self.d[i]+b.d[i])}}}
impl std::ops::Sub for J4 {type Output=Self;fn sub(self,b:Self)->Self{self+(-b)}}
impl std::ops::Mul for J4 {type Output=Self;fn mul(self,b:Self)->Self{Self{v:self.v*b.v,d:std::array::from_fn(|i|self.d[i]*b.v+self.v*b.d[i])}}}
impl std::ops::Div for J4 {type Output=Self;fn div(self,b:Self)->Self{let v=self.v/b.v;Self{v,d:std::array::from_fn(|i|(self.d[i]-v*b.d[i])/b.v)}}}
macro_rules! c4ai_mix_op {
 ($tr:ident,$method:ident) => {
 impl std::ops::$tr<f64> for J4 {type Output=J4;fn $method(self,b:f64)->J4{self.$method(J4::new(b))}}
 impl std::ops::$tr<J4> for f64 {type Output=J4;fn $method(self,b:J4)->J4{J4::new(self).$method(b)}}
 }
}
c4ai_mix_op!(Add,add);c4ai_mix_op!(Sub,sub);c4ai_mix_op!(Mul,mul);c4ai_mix_op!(Div,div);
fn c4ai_bad()->ForwardError{ForwardError::InvalidInput("C4AJ_JVP_DOMAIN")}
fn c4aj_bad(t:&'static str)->ForwardError{ForwardError::InvalidInput(t)}
fn c4ai_poly(x:J4,cs:&[f64])->J4{cs.iter().enumerate().fold(J4::new(0.),|v,(i,c)|v+*c*x.powi(i as i32))}
fn c4ai_cap(a:J4)->J4{if a.v<69.07755278982137{(-a).exp()}else{J4::new((-69.07755278982137_f64).exp())}}
fn c4ai_near(x:f64,b:f64)->bool{(x-b).abs()<=1e-10*b.abs().max(1.)}
fn c4ai_rates(t:J4)->Result<[J4;15],ForwardError>{
    if !(1.<t.v && t.v<1e6){return Err(c4aj_bad("C4AJ_RATE_DOMAIN"))} if c4ai_near(t.v,5500.) || c4ai_near(t.v,9284.) {return Err(c4aj_bad("C4AJ_RATE_KNOT"))}
    let te=t/11605.;let l=te.ln();let low=te.v<=0.8;
    for a in [118348.,13179.,473638.,470000.,94000.] {if c4ai_near(a/t.v,69.07755278982137){return Err(c4aj_bad("C4AJ_RATE_CAP"))}}
    let mut k1=c4ai_poly(l,&[-32.71396786375,13.53655609057,-5.739328757388,1.563154982022,-0.2877056004391,0.03482559773736999,-0.00263197617559,0.0001119543953861,-2.039149852002e-6]).exp();
    if low && (k1.v/1e-20-1.).abs()<1e-10{return Err(c4aj_bad("C4AJ_CI_FLOOR"))}
    if low && k1.v<1e-20{k1=J4::new(1e-20)}
    let k3=if low{J4::new(1e-20)}else{c4ai_poly(l,&[-44.09864886561001,23.91596563469,-10.75323019821,3.058038757198,-0.5685118909884001,0.06795391233790001,-0.005009056101857001,0.0002067236157507,-3.649161410833e-6]).exp()};
    let k5=if low{J4::new(1e-20)}else{c4ai_poly(l,&[-68.71040990212001,43.93347632635,-18.48066993568,4.701626486759002,-0.7692466334492,0.08113042097303,-0.005324020628287001,0.0001975705312221,-3.165581065665e-6]).exp()};
    let rrhe=3.92e-13/te.powf(0.6353);
    let k2=if t.v<=5500.{rrhe}else{c4ai_poly(l,&[-28.61303380689232,-0.7241125657826851,-0.02026044731984691,-0.002380861877349834,-0.0003212605213188796,-0.00001421502914054107,4.989108920299513e-6,5.755614137575758e-7,-1.856767039775261e-8,-3.071135243196595e-9]).exp()};
    let k6=3.36e-10/t.sqrt()/(t/1e3).powf(0.2)/(1.+(t/1e6).powf(0.7));
    let dr=if low{J4::new(0.)}else{1.54e-9*(1.+0.3/(8.099328789667/te).exp())/((40.49664394833662/te).exp()*te.powf(1.5))};
    let ce0=7.5e-19*c4ai_cap(118348./t)/(1.+(t/1e5).sqrt());
    let ce1=9.1e-27*c4ai_cap(13179./t)*t.powf(-0.1687)/(1.+(t/1e5).sqrt());
    let ce2=5.54e-17*c4ai_cap(473638./t)*t.powf(-0.3970)/(1.+(t/1e5).sqrt());
    let la=2.*157807./t;let rh=1.778e-29*t*la.powf(1.965)/(1.+(la/0.541).powf(0.502)).powf(2.697);
    let la=2.*285335./t;let rh1=3e-14*1.3806504e-16*t*la.powf(0.654);
    let la=2.*631515./t;let rh2=8.*1.778e-29*t*la.powf(1.965)/(1.+(la/0.541).powf(0.502)).powf(2.697);
    let dc=if low{J4::new(0.)}else{1.24e-13*t.powf(-1.5)*c4ai_cap(470000./t)*(1.+0.3*c4ai_cap(94000./t))};
    let ff=1.43e-27*t.sqrt()*(1.1+0.34*(-(5.5-t.log10()).powi(2)/3.).exp());
    let out=[k1,k3,k5,k2,rrhe,k6,dr,ce0,ce1,ce2,rh,rh1,rh2,dc,ff];if out.iter().all(|v|v.finite()){Ok(out)}else{Err(c4ai_bad())}
}
static C4AI_TABLE:std::sync::OnceLock<Vec<f64>>=std::sync::OnceLock::new();
fn c4ai_gaunt(g:J4,u:J4,margin:&mut f64)->Result<J4,ForwardError>{
    let x=(g.log10()+6.)/0.2;let y=(u.log10()+16.)/0.2;
    if !(0. ..=80.).contains(&x.v)||!(0. ..=145.).contains(&y.v){return Err(c4aj_bad("C4AJ_GAUNT_DOMAIN"))}
    let table=C4AI_TABLE.get_or_init(||include_str!("../../../research/r118c3b_ff_balance/gauntff.dat").lines().filter_map(|l|{let a=l.split('#').next().unwrap().split_whitespace().collect::<Vec<_>>();if a.len()==81{Some(a.into_iter().map(|s|s.parse::<f64>().unwrap()).collect::<Vec<_>>())}else{None}}).take(146).flatten().collect());
    if table.len()!=81*146{return Err(c4ai_bad())}
    let i=(x.v.floor() as usize).min(79);let j=(y.v.floor() as usize).min(144);let a=x-i as f64;let b=y-j as f64;
    for r in [a,b]{if r.d.iter().any(|v|*v!=0.){*margin=margin.min(r.v.abs().min((1.-r.v).abs()));}}
    if *margin<1e-10{return Err(c4aj_bad("C4AJ_GAUNT_KNOT"))}
    let at=|i,j|table[j*81+i];Ok((1.-b)*((1.-a)*at(i,j)+a*at(i+1,j))+b*((1.-a)*at(i,j+1)+a*at(i+1,j+1)))
}
fn c4ai_mix(t:J4,f:J4,u:J4,margin:&mut f64)->Result<J4,ForwardError>{
 let g=13.605693122994/(8.617333262145e-5*t);Ok((1.-f)*c4ai_gaunt(g,u,margin)?+f*c4ai_gaunt(4.*g,u,margin)?)
}
impl SpectralFf{
 fn c4ai_sweep(&self,d:&mut[J4],theta:J4,dt:J4,par:usize,bb:f64)->Result<J4,ForwardError>{
  let mut energy=J4::new(0.);
  for i in (par..self.x.len()-1).step_by(2){
   let j=i+1;let xi=self.x[i];let xj=self.x[j];let dx=xj-xi;let ci=xi.powi(3)*self.dl;let cj=xj.powi(3)*self.dl;
   let fi0=pl(xi);let fj0=pl(xj);let u=d[i];let v=d[j];let fi=fi0+u;let fj=fj0+v;
   if fi.v<0.||fj.v<0.||!fi.finite()||!fj.finite(){return Err(c4ai_bad())}
   let dd=dx/theta;let q=(-dd).exp();let b=-(-dd).exp_m1();let g=(xi*xj).powi(2)*dd/(dx*b);
   let j0=-g*fi0*(1.+fj0)*(-dx).exp()*(dx*(1.-1./theta)).exp_m1();
   let extra=g*b*self.c3o_cov[i];let flux=extra+j0+g*((1.+b*fi0)*v+(-q+b*fj0)*u+b*u*v);
   let m=ci*fi+cj*fj;let aa=g*b/(ci*cj);let bc=g*(-(1.+b*fi)/cj+(-q+b*fj)/ci);
   let bt=g*(-1./cj-q/ci+b*m/(ci*cj));let cc=g*m/cj;
   let disc=(bt*bt+4.*aa*cc+4.*aa*extra).sqrt();let z=-(-disc*dt).exp_m1();let den=disc*(2.-z)-bc*z;
   if den.v<=0.||!den.finite(){return Err(c4aj_bad("C4AJ_PAIR_DENOM"))}
   let tr=2.*flux*z/den;let lo=-ci*fi;let hi=cj*fj;
   // Do not differentiate a clipped or exactly active positivity branch.
   if !tr.finite()||tr.v<=lo.v||tr.v>=hi.v{return Err(c4aj_bad("C4AJ_PAIR_CLIP_OR_TIE"))}
   d[i]=u+tr/ci;d[j]=v-tr/cj;
   energy=energy-bb*15./std::f64::consts::PI.powi(4)*dx*tr;
  }
  Ok(energy)
 }
 fn c4ai_comp(&self,d:&mut[J4],theta:J4,clock:J4,bb:f64)->Result<J4,ForwardError>{
  let a=self.c4ai_sweep(d,theta,clock/2.,0,bb)?;let b=self.c4ai_sweep(d,theta,clock,1,bb)?;let c=self.c4ai_sweep(d,theta,clock/2.,0,bb)?;Ok(a+b+c)
 }
 fn c4ai_ff(&self,d:&mut[J4],t:J4,tc:f64,f:J4,b:J4,bb:f64,margin:&mut f64)->Result<J4,ForwardError>{
  let l0=1e-10_f64.ln();let dq=(60_f64.ln()-l0)/2048.;let mut norm=J4::new(0.);
  for i in 0..=2048{let x=(l0+dq*i as f64).exp();let w=if i==0||i==2048{1.}else if i%2==0{2.}else{4.};norm=norm+w*x*(-x).exp()*c4ai_mix(t,f,J4::new(x),margin)?;}
  norm=norm*dq/3.;
  let mut net=J4::new(0.);let mut thick=0usize;
  for (i,&x) in self.x.iter().enumerate(){
   let u=tc/t*x;let phase=self.phase(x,bb);let amp=b/norm*u*c4ai_mix(t,f,u,margin)?*self.dl;let tau=amp*(-(-u).exp_m1())/phase;
   if !tau.finite()||tau.v<0.{return Err(c4aj_bad("C4AJ_FF_TAU_DOMAIN"))} if c4ai_near(tau.v,36.){return Err(c4aj_bad("C4AJ_FF_TAU_SWITCH"))}
   let fp=pl(x);let fe=1./u.exp_m1();let old=d[i];let inc=(fe-fp-old)*(-(-tau).exp_m1());
   let new=if tau.v>36.{thick+=1;fe-fp+(old-(fe-fp))*(-tau).exp()}else{old+inc};if new.v+fp<0.||!new.finite(){return Err(c4aj_bad("C4AJ_FF_STOCK"))}
   // Original value is stock subtraction, but derivative is increment itself.
   net=net+J4{v:phase*(new.v-old.v),d:inc.d.map(|v|phase*v)};d[i]=new;
  }if std::env::var_os("C4AJ_HOT_PROBE").is_some() && t.v>100.{eprintln!("C4AJ_FF_THICK,{:.17e},{thick}",t.v);}Ok(net)
 }
 pub(crate) fn c4ai_nonphoto_jac(&self,u:[f64;4],nh:f64,nhe:f64,dt:f64,tc:f64)->Result<([f64;4],[[f64;4];4],f64),ForwardError>{
  if !(nh>0.&&nhe>0.&&dt>0.&&tc>0.&&u[0]>0.&&u[0]<1.&&u[1]>=0.&&u[2]>=0.&&u[1]+u[2]<1.&&u[3]>0.){return Err(c4ai_bad())}
  let [x,y,z,w]=std::array::from_fn(|i|J4::basis(u[i],i));let ev=1.602176634e-12;let kb=1.380649e-16;
  let ne=nh*x+nhe*(y+2.*z);let ion=nh*x+nhe*y+4.*nhe*z;let t=2.*nh*w*ev/(3.*kb*(nh+nhe+ne));let frac=4.*nhe*z/ion;
  if ne.v<=0.||ion.v<=0.{return Err(c4ai_bad())}
  let rt=c4ai_rates(t)?;
  let absorbers=[nh*(1.-x),nhe*(1.-y-z),nhe*y];let ions=[nh*x,nhe*y,nhe*z];
  let ci:[J4;3]=std::array::from_fn(|i|ne*absorbers[i]*rt[i]);let rr:[J4;3]=std::array::from_fn(|i|ne*ions[i]*rt[i+3]);let dr=ne*ions[1]*rt[6];
  let d0=ci[0]-rr[0];let d1=ci[1]-rr[1]-dr;let d2=ci[2]-rr[2];
  let chi=[13.598434599702,24.587389011,54.41776];
  let mut kin=J4::new(0.);for i in 0..3{kin=kin+ci[i]*chi[i]*ev+ne*ions[i]*rt[10+i]}
  kin=kin+ne*ions[1]*rt[13]+ne*absorbers[0]*rt[7]+ne*ne*ions[1]*rt[8]+ne*ions[1]*rt[9];
  let k=dt*kin/(nh*ev);let b=ne*ion*rt[14]*dt/(nh*ev);
  let clock=8.617333262145e-5*t/510998.9499961642*299792458.*6.6524587051e-29*ne*1e6*dt;
  let bb=blackbody_per_h(tc,nh)?;let mut d=self.delta.iter().map(|v|J4::new(*v)).collect::<Vec<_>>();
  let mut margin=f64::INFINITY;
  let q1=self.c4ai_comp(&mut d,t/tc,clock/2.,bb)?;
  let ff=self.c4ai_ff(&mut d,t,tc,frac,b,bb,&mut margin)?;
  let q2=self.c4ai_comp(&mut d,t/tc,clock/2.,bb)?;
  let g=[dt*d0/nh,dt*(d1-d2)/nhe,dt*d2/nhe,-k-q1-ff-q2];
  if !g.iter().all(|v|v.finite()){return Err(c4ai_bad())}
  Ok((g.map(|v|v.v),std::array::from_fn(|i|std::array::from_fn(|j|if i==j{1.-g[i].d[j]}else{-g[i].d[j]})),margin))
 }
}
