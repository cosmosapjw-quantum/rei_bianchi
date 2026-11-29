"""C9 parent finding: check source value ownership independently of residual identity."""
from pathlib import Path
import numpy as np,json,hashlib,provider as p
D=Path(__file__).resolve().parent;z=np.load(D/'CHAIN.npz');rows=[]
for id in [0,44,88,131]:
 nh,nhe,dt,a,*U=z[f'{id}_meta'];u=np.array(U);x,d0,cov=z[f'{id}_nodes'].T;ref=z[f'{id}_native_base'];tc=ref[1];bb=ref[4]
 for line in (D/'capture_NATIVE.log').open():
  v=line.strip().split(',')
  if v[0]=='C4AH_GRID' and int(v[1])==id:dl=float(v[2]);break
 vv,der,stock,dstock,stats=p.run(u,np.zeros(4),nh,nhe,dt,tc,bb,x,d0,cov,dl)
 scale=np.maximum(abs(ref[13:17]),1e-280);scale[3]=abs(ref[9])+sum(abs(ref[10:13]));error=abs(vv[13:17]-ref[13:17]);rel=error/scale;assert max(rel)<5e-12
 # Native qF is measured by subtracting final-old stock. Stable increment retained separately.
 pars=p.provider(u,np.zeros(4),nh,nhe,dt,tc);d=p.J(d0.copy());st=dict(clip=0,thick=0,min_knot=float('inf'))
 c1=p.m.compton(x,d,cov,dl,pars['t']/tc,pars['clock']/2,bb,st);ff,ffs=p.m.ff(x,d,dl,pars['t'],tc,pars['f'],pars['b'],bb,st);c2=p.m.compton(x,d,cov,dl,pars['t']/tc,pars['clock']/2,bb,st)
 stable=-float(pars['k'].v+c1.v+ffs.v+c2.v);qerr=abs(vv[10:13]-ref[10:13]);qscale=np.maximum(abs(ref[10:13]),1e-280);qscale[1]=max(abs(ref[3]),abs(ref[11]),1e-280);qr=qerr/qscale;assert max(qr)<5e-12
 rows.append(dict(id=id,native_source=ref[13:17].tolist(),reconstructed_native_source=vv[13:17].tolist(),source_absolute_error=error.tolist(),source_gross_relative=rel.tolist(),q_absolute_error=qerr.tolist(),q_gross_relative=qr.tolist(),native_stock_subtracted_ff=float(ref[11]),reconstructed_stock_subtracted_ff=float(ff.v),stable_ff=float(ffs.v),stable_minus_stock_ff=float(ffs.v-ff.v),stable_source_energy=stable,stable_minus_native_source_energy=stable-float(ref[16])))
out=dict(rows=rows,all_pass=True,criterion=5e-12,scope='same actual four native states; grouped source-value ownership, with stable versus stock-subtracted FF kept distinct',chain_sha256=hashlib.sha256((D/'CHAIN.npz').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
(D/'VALUE_PARITY.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
