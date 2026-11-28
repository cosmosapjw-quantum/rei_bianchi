"""Near-tie cut-order diagnostics and error localization on original raw arrays."""
from pathlib import Path
import numpy as np,json,hashlib
from scipy.linalg import expm
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=D.parent/'r118c4n_dg_jvp/base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ') for l in p.read_text().splitlines()};nr,nc=map(int,a['meta'][:2]);n=a['n'].reshape(nr,3);d=a['d'];S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]])
 cross=[]
 for ep in [0.,.0003]:
  x=(n*d[:,None])@expm(ep*S).T;dp=np.linalg.norm(x,axis=1);nn=x/dp[:,None];vv=np.einsum('ni,ij,nj->n',nn,S,nn);ld=np.log(dp);dld=ld[:,None]-ld;dv=vv[:,None]-vv;ids=np.triu(np.ones_like(dld,dtype=bool),1)&(abs(dv)>1e-10);c=np.abs(dld[ids]/dv[ids]);cross.append(dict(offset=ep,eligible_pairs=int(len(c)),quantiles=np.quantile(c,[0,.01,.1,.5,1]).tolist(),near_crossings=[dict(eps=t,count=int(np.sum(c<t))) for t in [1e-6,1e-7,1e-8,1e-9,1e-10]]))
 rows=[]
 for label in ['FRAME','TOPOLOGY']:
  j=json.loads((D/(label+'.json')).read_text());z=np.load(D/(label+'.npz'))
  for x in j['rows']:
   k=x['case'];best=min(x['tests'],key=lambda y:y['relative']);J=z[k+'_jvp'];fd=z[f"{k}_fd_{best['eps']:g}"];err=(fd-J).reshape(2,nr,nc);nrm=np.linalg.norm(err);gap=float(nrm/np.linalg.norm(J))
   assert abs(gap-best['relative'])<1e-12
   ch=np.sum(err**2,axis=(0,1));ray=np.sum(err**2,axis=(0,2));ix=np.argsort(-ch)[:8];ir=np.argsort(-ray)[:8]
   rows.append(dict(method=label,case=k,eps=best['eps'],array_relative=gap,pressure_relative=best['pressure_relative'],largest_channels=[dict(index=int(i),edge=float(a['e'][i]),error_power_fraction=float(ch[i]/sum(ch))) for i in ix],largest_rays=[dict(index=int(i),error_power_fraction=float(ray[i]/sum(ray))) for i in ir],number_residual=x['number_relative'],energy_residual=x['energy_product_rule']))
  plus=z['base_plus_jvp'];minus=z['base_minus_jvp'];rows.append(dict(method=label,case='base_directional_nonadditivity',relative=float(np.linalg.norm(plus+minus)/max(np.linalg.norm(plus),np.linalg.norm(minus)))))
 o=dict(crossings=cross,rows=rows,snapshot_sha=sha(p),frame_sha=sha(D/'FRAME.npz'),topology_sha=sha(D/'TOPOLOGY.npz'),scope='linearized same canonical edge ray-pair crossing estimates only; shifted pair cuts and finite arithmetic ties not exhaustively certified. Localized native FD difference, not a proof of differentiability.')
 (D/'TIE_AUDIT.json').write_text(json.dumps(o,indent=2,allow_nan=False)+'\n');print(json.dumps(o,indent=2))
if __name__=='__main__':main()
