from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ad_factored_newton'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 tr=(Y/'instrumented_transport.rs').read_text();drv=(Y/'instrumented_driver.rs').read_text()
 a='    pub(crate) fn c4i_tangent('
 i=tr.index(a);j=tr.index('    pub(crate) fn evaluate_for_cell_count',i)
 src=tr[i:j]
 # Preserve exact evaluation order of tangent for event and heat rows.
 fused=src.replace('pub(crate) fn c4i_tangent','pub(crate) fn c4ae_event_tangent').replace('->[[f64;3];13]{','->([f64;13],[[f64;3];13]){')
 fused=fused.replace('let mut out=[[0.;3];13];','let mut primal=[0.;13];let mut out=[[0.;3];13];')
 a='            for j in 0..3{\n                let dx='
 b='''            let opacity=sum((0..3).map(|i|a[i]*n.sigma[i]));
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
                let dx='''
 assert fused.count(a)==1;fused=fused.replace(a,b).replace('        }out\n','        }(primal,out)\n')
 assert '(primal,out)' in fused
 # Source-only path: no photon-state cloning or reconstruction, derivative/primal same node traversal.
 tr=tr[:i]+fused+tr[i:]
 a='        let s=p.c4i_summary(a,nh,dt,scheme)?;let t=p.c4i_tangent(a,nh,dt,scheme);'
 b='''        let (s,t)=if std::env::var_os("C4AE_FUSED").is_some(){
            let (s,t)=p.c4ae_event_tangent(a,nh,dt,scheme);
            static CHECK:std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
            let k=CHECK.fetch_add(1,std::sync::atomic::Ordering::Relaxed);
            if k<24{
                let sp=p.c4i_summary(a,nh,dt,scheme)?;let tp=p.c4i_tangent(a,nh,dt,scheme);
                let same=[8,9,10,12].into_iter().all(|i|s[i]==sp[i]&&t[i]==tp[i]);
                eprintln!("C4AE_FUSE_PARITY,{k},{same}");
                if !same{return Err(err("C4AE_FUSED_PARITY"));}
            }
            eprintln!("C4AE_FUSE,{k},{}",p.node_count());
            (s,t)
        }else{(p.c4i_summary(a,nh,dt,scheme)?,p.c4i_tangent(a,nh,dt,scheme))};'''
 assert drv.count(a)==1;drv=drv.replace(a,b)
 # Common physical q grid for both bounded beta branches; original fallback for larger beta.
 a='        let extra:Vec<f64>=FIT_THRESHOLDS_EV.iter().flat_map(|t|[*t/r0,*t/r1]).collect();'
 b='''        let mut extra:Vec<f64>=FIT_THRESHOLDS_EV.iter().flat_map(|t|[*t/r0,*t/r1]).collect();
        let bound=|m:f64|(hi-lo)/(2.*(m-lo).min(hi-m));
        let fixed=std::env::var_os("C4AE_COMMON").is_some()&&bound(m0).max(bound(m1))<=40.;
        if fixed{for i in 1..27{extra.push(lo+(hi-lo)*i as f64/27.);}}
'''
 assert tr.count(a)==1;tr=tr.replace(a,b)
 a='        let p=make(m0,r0)?;let q=make(m1,r1)?;'
 b=a+'''
        let same=p.nodes.len()==q.nodes.len()&&p.nodes.iter().zip(&q.nodes).all(|(a,b)|a.q==b.q);
        let mom=|x:&Self|{let n=sum(x.nodes.iter().map(|v|v.number));let u=sum(x.nodes.iter().map(|v|v.q*v.number));
            ((n-x.template.number[0]).abs()/x.template.number[0],(u-x.template.energy_ref[0]).abs()/x.template.energy_ref[0])};
        let m=mom(&p);let mm=mom(&q);
        eprintln!("C4AE_COMMON,{id},{mode},{h:.17e},{fixed},{same},{},{},{:.17e},{:.17e},{:.17e},{:.17e}",p.nodes.len(),q.nodes.len(),m.0,m.1,mm.0,mm.1);
        if fixed&&!same{return Err(bad("C4AE_COMMON_GRID"));}
'''
 assert tr.count(a)==1;tr=tr.replace(a,b)
 a='    if steep <= 30.0 {\n        for pair in points.windows(2) {\n            let panels = ((pair[1] - pair[0]) / width * 2.0 * steep / 3.0)\n                .ceil()\n                .max(1.0) as usize;'
 b='''    // Extra cuts contain 26 explicit uniform panels only in the bounded probe.
    let fixed=extra.len()>=26;
    if fixed&&steep>40.{return Err(bad("C4AE_COMMON_DOMAIN"));}
    if steep <= 30.0 || fixed {
        for pair in points.windows(2) {
            let panels = if fixed {1} else {((pair[1] - pair[0]) / width * 2.0 * steep / 3.0)
                .ceil()
                .max(1.0) as usize};'''
 assert tr.count(a)==1;tr=tr.replace(a,b)
 (D/'instrumented_driver.rs').write_text(drv);(D/'instrumented_transport.rs').write_text(tr)
 (D/'PATCH.json').write_text(json.dumps(dict(prior_driver=sha(Y/'instrumented_driver.rs'),prior_transport=sha(Y/'instrumented_transport.rs'),driver=sha(D/'instrumented_driver.rs'),transport=sha(D/'instrumented_transport.rs')),indent=2)+'\n')
if __name__=='__main__':main()
