from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ac_native_hybrid';N=D.parent/'r118c4n_dg_jvp'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def patch():
 drv=(Y/'instrumented_driver.rs').read_text()
 start=drv.index('        let gas = IgmGasState::new(',drv.index('    fn evaluate(\n',drv.index('impl ResidualContext {')))
 end=drv.index('        let mut residual = [0.0; 4];',start)
 orig=drv[start:end]
 a=orig[:orig.index('        let absorption =')]
 a=a[:a.index('        let absorbers =')]+a[a.index('        let c = HHeModel::controlled_fixture();'):];b=orig[orig.index('        let mut point = AxbiProvider.point'):].replace(' / self.a, photo)?',' / self.a, crate::igm_thermal::IgmPhotoInput::default())?').replace('            stocks.ff=Some(sp);\n','')
 assert 'photo)?' not in b
 func='    fn c4ad_partial(&self,unknown:[f64;4],dt:f64)->Result<[f64;4],ForwardError>{\n'+a+b+'        self.c4ac_nonphoto_residual(unknown,dt,&point.rhs)\n    }\n'
 drv=drv.replace('impl ResidualContext {\n','impl ResidualContext {\n'+func,1)
 a='let nr=context.c4ac_nonphoto_residual(x,dt,&rhs)?;'
 b=a+'''
                let fast=std::env::var_os("C4AD_FACTORED").is_some();
                if fast {
                    let pr=context.c4ad_partial(x,dt)?;
                    let gap=(0..4).map(|i|(pr[i]-nr[i]).abs()).fold(0.,f64::max);
                    if pr!=nr {return Err(err("C4AD_NONPHOTO_BASE_PARITY"));}
                    eprintln!("C4AD_BASE,{gap:.17e}");
                }
'''
 assert drv.count(a)==1;drv=drv.replace(a,b)
 a='move |unknown|{let (_,_,r)=cc.evaluate(unknown,dt)?;cc.c4ac_nonphoto_residual(unknown,dt,&r)}'
 b='''move |unknown|{
                        if !fast {let (_,_,r)=cc.evaluate(unknown,dt)?;return cc.c4ac_nonphoto_residual(unknown,dt,&r);}
                        let pr=cc.c4ad_partial(unknown,dt)?;
                        static CHECK:std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
                        let k=CHECK.fetch_add(1,std::sync::atomic::Ordering::Relaxed);
                        // Separate diagnostic evaluations (not the charged numerical column).
                        if k<16 {let (_,_,r)=cc.evaluate(unknown,dt)?;let fr=cc.c4ac_nonphoto_residual(unknown,dt,&r)?;
                            let gap=(0..4).map(|i|(pr[i]-fr[i]).abs()).fold(0.,f64::max);
                            eprintln!("C4AD_PARITY,{k},{gap:.17e}");
                            if pr!=fr{return Err(err("C4AD_NONPHOTO_TRIAL_PARITY"));}
                        }
                        eprintln!("C4AD_PARTIAL,{k}");Ok(pr)
                    }'''
 assert drv.count(a)==1;drv=drv.replace(a,b)
 # Native extra-cut wrapper, no change for original empty extra partition.
 tr=(N/'instrumented_transport.rs').read_text()
 a='fn cell_quadrature(\n';assert tr.count(a)==1
 tr=tr.replace(a,'''fn cell_quadrature(lo:f64,hi:f64,n:f64,u:f64,r:f64,diagnostics:&mut QuadratureDiagnostics)->Result<Vec<(f64,f64)>,ForwardError>{
    cell_quadrature_extra(lo,hi,n,u,r,diagnostics,&[])
}
fn cell_quadrature_extra(
''')
 a='    diagnostics: &mut QuadratureDiagnostics,\n) -> Result<Vec<(f64, f64)>, ForwardError> {'
 assert tr.count(a)==1;tr=tr.replace(a,'    diagnostics: &mut QuadratureDiagnostics,\n    extra:&[f64],\n) -> Result<Vec<(f64, f64)>, ForwardError> {')
 a='    points.push(hi);\n    points.sort_by(f64::total_cmp);'
 assert tr.count(a)==1;tr=tr.replace(a,'''    for &q in extra {if q>lo&&q<hi{points.push(q);}}
    points.push(hi);
    points.sort_by(f64::total_cmp);
    if !extra.is_empty(){points.dedup_by(|a,b|*a==*b);}
''')
 a='fn prepare_cell(k: usize, state: &PhotonState, r: f64) -> Result<PreparedCell, ForwardError> {'
 assert tr.count(a)==1;tr=tr.replace(a,a+'\n    prepare_cell_extra(k,state,r,&[])\n}\nfn prepare_cell_extra(k:usize,state:&PhotonState,r:f64,extra:&[f64])->Result<PreparedCell,ForwardError>{')
 a='let weights = cell_quadrature(\n        state.support_lo[k],';assert tr.count(a)==1
 tr=tr.replace(a,'let weights = cell_quadrature_extra(\n        state.support_lo[k],')
 a='        &mut diagnostics,\n    )?;\n    let provider = AtomicProvider::reference();'
 assert tr.count(a)==1;tr=tr.replace(a,'        &mut diagnostics,\n        extra,\n    )?;\n    let provider = AtomicProvider::reference();')
 a='impl PreparedAbsorption {\n'
 assert tr.count(a)==1;tr=tr.replace(a,a+'''    pub(crate) fn c4ad_pair(&self,k:usize,mean:f64,m0:f64,m1:f64,r0:f64,r1:f64,a:[f64;3],nh:f64,dt:f64,id:usize,mode:usize,h:f64)->Result<(),ForwardError>{
        let n=self.template.number[k];let lo=self.template.support_lo[k];let hi=self.template.support_hi[k];
        let extra:Vec<f64>=FIT_THRESHOLDS_EV.iter().flat_map(|t|[*t/r0,*t/r1]).collect();
        let make=|m:f64,r:f64|->Result<Self,ForwardError>{
            let state=PhotonState{number:vec![n],energy_ref:vec![self.template.energy_ref[k]+n*(m-mean)],support_lo:vec![lo],support_hi:vec![hi]};
            let cell=prepare_cell_extra(0,&state,r,&extra)?;
            Ok(Self{template:state,nodes:cell.nodes,diagnostics:cell.diagnostics})
        };
        let p=make(m0,r0)?;let q=make(m1,r1)?;
        let po=p.c4i_summary(a,nh,dt,2)?;let qo=q.c4i_summary(a,nh,dt,2)?;
        let p0=self.c4j_local_cell(k,r0,m0-mean,0.)?;let q0=self.c4j_local_cell(k,r1,m1-mean,0.)?;
        let b0=p0.c4i_summary(a,nh,dt,2)?;let b1=q0.c4i_summary(a,nh,dt,2)?;
        let mut line=format!("C4AD_CUT,{id},{mode},{h:.17e},{},{},{},{}",p0.nodes.len(),q0.nodes.len(),p.nodes.len(),q.nodes.len());
        for v in po.into_iter().chain(qo).chain(b0).chain(b1){line.push_str(&format!(",{v:.17e}"));}
        eprintln!("{line}");
        Ok(())
    }
''')
 a='Ok(q)=>q.c4k_dump(id,mode,h,r,m,a,nh,dt,2)?,'
 assert drv.count(a)==1;drv=drv.replace(a,'''Ok(q)=>{
                                            q.c4k_dump(id,mode,h,r,m,a,nh,dt,2)?;
                                            if std::env::var_os("C4AD_CUT").is_some(){match p.c4ad_pair(k,mean,m0,m,r0,r,a,nh,dt,id,mode,h){Ok(())=>{},Err(e)=>eprintln!("C4AD_CUT_REFUSED,{id},{mode},{h:.17e},{e:?}")}}
                                        },''')
 (D/'instrumented_driver.rs').write_text(drv);(D/'instrumented_transport.rs').write_text(tr)
 (D/'PATCH.json').write_text(json.dumps(dict(prior_driver=sha(Y/'instrumented_driver.rs'),prior_transport=sha(N/'instrumented_transport.rs'),driver=sha(D/'instrumented_driver.rs'),transport=sha(D/'instrumented_transport.rs')),indent=2)+'\n')
if __name__=='__main__':patch()
