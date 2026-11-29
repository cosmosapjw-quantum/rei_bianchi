from pathlib import Path
import subprocess as sp,json,hashlib
D=Path(__file__).resolve().parent
src=D.parent/'r118c4ah_provider_chain/igm_rates.rs'
p=src.read_text()
assert 'use crate::ForwardError;' in p
# Actual previous source, unchanged except module wrapper.
dual=(D/'dual.inc').read_text().split('static C4AI_TABLE:')[0]
out='#![allow(dead_code)]\n#[derive(Debug)] enum ForwardError { InvalidInput(&\'static str) }\nmod original {\n'+p+'\n}\n'+dual+'''
fn flat(t:f64)->Result<[f64;15],ForwardError>{
 let v=original::igm_rates(t)?;
 Ok([v.ci_cm3_s[0],v.ci_cm3_s[1],v.ci_cm3_s[2],v.rr_cm3_s[0],v.rr_cm3_s[1],v.rr_cm3_s[2],v.dr_cm3_s,v.ce_erg[0],v.ce_erg[1],v.ce_erg[2],v.rr_cooling_erg_cm3_s[0],v.rr_cooling_erg_cm3_s[1],v.rr_cooling_erg_cm3_s[2],v.dr_cooling_erg_cm3_s,v.freefree_erg_cm3_s])
}
fn main(){
 let mut ts=vec![1.001,10.,100.,190.7,190.9,1000.,1713.1,1713.4,3000.,5499.,5500.,5501.,6856.5,6856.8,9283.,9284.,9285.,2e4,8e4,1e5,9e5];
 for a in [118348.,13179.,473638.,470000.,94000.] { ts.push(a/69.07755278982137); }
 for t in ts {
  match c4ai_rates(J4{v:t,d:[t,0.,0.,0.]}) {
   Ok(r)=>{
    let v=flat(t).unwrap();let ep=1e-6;let p=flat(t*(1.+ep)).unwrap();let m=flat(t*(1.-ep)).unwrap();
    for i in 0..15 {println!("{:.17e},{},{:.17e},{:.17e},{:.17e},{:.17e}",t,i,r[i].v,v[i],r[i].d[0],(p[i]-m[i])/(2.*ep));}
   },Err(_)=>println!("REFUSED,{:.17e}",t)
  }
 }
}
'''
(D/'rate_probe.rs').write_text(out)
sp.run(['rustc','--edition=2021','-O',str(D/'rate_probe.rs'),'-o','/tmp/r118c4ai_rates_probe'],check=True)
r=sp.check_output(['/tmp/r118c4ai_rates_probe'],text=True);(D/'RATE_PROBE.log').write_text(r)
rows=[];ref=[]
for l in r.splitlines():
 a=l.split(',')
 if a[0]=='REFUSED':ref.append(float(a[1]));continue
 t,i,v,own,j,fd=map(float,a)
 rows.append(dict(T=t,channel=int(i),value=v,native=own,derivative=j,fd=fd,value_relative=abs(v-own)/max(abs(v),abs(own),1e-300),derivative_relative=abs(j-fd)/max(abs(j),abs(fd),abs(v)*1e-8,1e-300),derivative_scaled=abs(j-fd)/max(abs(j),abs(fd),abs(v),1e-300)))
res=dict(rows=rows,refused=ref,source_sha=hashlib.sha256(src.read_bytes()).hexdigest(),dual_sha=hashlib.sha256((D/'dual.inc').read_bytes()).hexdigest(),max_value_relative=max(x['value_relative'] for x in rows),max_derivative_scaled=max(x['derivative_scaled'] for x in rows),scope='Actual native rate owner, isolated from spectral transfer and Gaunt/clipping guards; FD in log-temperature, not physical model validation')
(D/'RATE_PROBE.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print({k:v for k,v in res.items() if k!='rows'},len(rows))
