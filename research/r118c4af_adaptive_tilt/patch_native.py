from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ae_fused_source'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 tr=(Y/'instrumented_transport.rs').read_text();drv=(Y/'instrumented_driver.rs').read_text()
 i=tr.index('    pub(crate) fn c4ae_event_tangent(');j=tr.index('    pub(crate) fn c4i_tangent(',i)
 src=tr[i:j];f=src.replace('fn c4ae_event_tangent','fn c4af_event_tangent').replace('nh:f64','_nh:f64')
 a='            let (ds,mean,dm)=match scheme';k=f.index(a);l=f.index('            for j in 0..3 {',k)
 f=f[:k]+'''            let (mean,dm)=match scheme{0=>{let p=1./(1.+x);(p,-p*p)},1=>(phi,dp),_=>(psi,dpsi)};
            let mean_stock=match scheme{0=>n.number/(1.+x),_=>n.number*mean};
'''+f[l:]
 a='                let dx=cd*n.sigma[j];';k=f.index(a);l=f.index('            }\n        }(primal,out)',k)
 f=f[:k]+'''                let dx=cd*n.sigma[j];let dmean=n.number*dm*dx;let mut v=[0.;13];
                for i in 0..3{let event=cd*n.sigma[i]*(a[i]*dmean+if i==j{n.number*mean}else{0.});v[8+i]=event;v[12]+=event*n.excess_ev[i];}
                for i in [8,9,10,12]{compensated_add(&mut out[i][j],&mut corr[i][j],v[i]);}
'''+f[l:]
 tr=tr[:i]+f+tr[i:]
 a='let (s,t)=p.c4ae_event_tangent(a,nh,dt,scheme);'
 b='''let (s,t)=if std::env::var_os("C4AF_EVENT_ONLY").is_some(){
                let (s,t)=p.c4af_event_tangent(a,nh,dt,scheme);
                static CHECK_AF:std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
                let k=CHECK_AF.fetch_add(1,std::sync::atomic::Ordering::Relaxed);
                if k<24{let (sp,tp)=p.c4ae_event_tangent(a,nh,dt,scheme);let same=[8,9,10,12].into_iter().all(|i|s[i]==sp[i]&&t[i]==tp[i]);
                    eprintln!("C4AF_EVENT_PARITY,{k},{same}");if !same{return Err(err("C4AF_EVENT_PARITY"));}}
                eprintln!("C4AF_EVENT,{k},{}",p.node_count());(s,t)
            }else{p.c4ae_event_tangent(a,nh,dt,scheme)};'''
 assert drv.count(a)==1;drv=drv.replace(a,b)
 a='        if fixed{for i in 1..27{extra.push(lo+(hi-lo)*i as f64/27.);}}'
 b='''        let panels=if fixed&&std::env::var_os("C4AF_ADAPTIVE").is_some(){((2.*bound(m0).max(bound(m1))/3.).ceil() as usize).max(1)}else{27};
        if fixed{for i in 1..panels{extra.push(lo+(hi-lo)*i as f64/panels as f64);}}
'''
 assert tr.count(a)==1;tr=tr.replace(a,b)
 for a,b in [('prepare_cell_extra(0,&state,r,&extra)?','prepare_cell_extra(0,&state,r,&extra,fixed)?'),('prepare_cell_extra(k,state,r,&[])','prepare_cell_extra(k,state,r,&[],false)'),('r:f64,extra:&[f64])->Result<PreparedCell','r:f64,extra:&[f64],fixed:bool)->Result<PreparedCell'),('        extra,\n    )?;','        extra,\n        fixed,\n    )?;'),('cell_quadrature_extra(lo,hi,n,u,r,diagnostics,&[])','cell_quadrature_extra(lo,hi,n,u,r,diagnostics,&[],false)'),('    extra:&[f64],\n) -> Result<Vec<(f64, f64)>','    extra:&[f64],\n    fixed:bool,\n) -> Result<Vec<(f64, f64)>'),('    let fixed=extra.len()>=26;\n','')]:
  assert tr.count(a)==1,(a,tr.count(a));tr=tr.replace(a,b)
 a='        if fixed&&!same{return Err(bad("C4AE_COMMON_GRID"));}'
 b=a+'''
        eprintln!("C4AF_GRID,{id},{mode},{h:.17e},{fixed},{same},{panels},{},{},{:.17e},{:.17e},{:.17e},{:.17e}",p.nodes.len(),q.nodes.len(),m.0,m.1,mm.0,mm.1);
        if same && std::env::var_os("C4AF_ADAPTIVE").is_some(){
            for (j,(v,w)) in p.nodes.iter().zip(&q.nodes).enumerate(){
                let mut s=format!("C4AF_NODE,{id},{mode},{h:.17e},{j},{:.17e},{:.17e},{:.17e}",v.q,v.number,w.number);
                for x in v.sigma.into_iter().chain(v.excess_ev).chain(w.sigma).chain(w.excess_ev){s.push_str(&format!(",{x:.17e}"));}
                eprintln!("{s}");
            }
        }
'''
 assert tr.count(a)==1;tr=tr.replace(a,b)
 (D/'instrumented_driver.rs').write_text(drv);(D/'instrumented_transport.rs').write_text(tr)
 (D/'PATCH.json').write_text(json.dumps(dict(prior_driver=sha(Y/'instrumented_driver.rs'),prior_transport=sha(Y/'instrumented_transport.rs'),driver=sha(D/'instrumented_driver.rs'),transport=sha(D/'instrumented_transport.rs')),indent=2)+'\n')
if __name__=='__main__':main()
