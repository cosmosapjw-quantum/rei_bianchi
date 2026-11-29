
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
