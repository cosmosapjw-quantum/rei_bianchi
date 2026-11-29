"""Avoid isotropic cancellation in frame co-rotation of full material stress."""
from pathlib import Path
import numpy as np,json,hashlib
from total_stress import stf,norm,rel,ld
D=Path(__file__).resolve().parent
def main():
 a=np.load(D/'TOTAL_STRESS.npz');S=a['+0_S'];P=a['+0_P'];Pr=a['+0_Prad'];th=ld('.73');c=np.cos(th);s=np.sin(th);R=np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype=ld)
 rows=[];arr={}
 for ep in [.01,.003]:
  k=f'{ep:g}';dS=(a[f'{ep:+g}_S']-a[f'{-ep:+g}_S'])/(2*ld(str(ep)));dPr=(a[f'{ep:+g}_Prad']-a[f'{-ep:+g}_Prad'])/(2*ld(str(ep)));Q=stf(Pr);dQ=stf(dPr);J=np.einsum('nij,nij->n',dS,Q)+np.einsum('nij,nij->n',S,dQ);Jr=np.einsum('nij,nij->n',R@dS@R.T,R@Q@R.T)+np.einsum('nij,nij->n',R@S@R.T,R@dQ@R.T)
  row=dict(eps=ep,stable_covariance_relative=rel(Jr,J),stable_vs_previous_relative=rel(J,a[k+'_dwork']),stf_response_relative=rel(dQ,stf(a[k+'_dP'])),stable_norm=norm(J));assert row['stable_covariance_relative']<1e-12;rows.append(row);arr[k+'_stable']=J;arr[k+'_rotated']=Jr;print(json.dumps(row))
 np.savez_compressed(D/'STABLE_WORK.npz',**arr);(D/'STABLE_WORK.json').write_text(json.dumps(dict(rows=rows,source_sha=hashlib.sha256((D/'TOTAL_STRESS.npz').read_bytes()).hexdigest(),scope='STF-before-rotation and radiation-only anisotropy; algebraic physical tensor contraction, not native rotated trajectory'),indent=2)+'\n')
if __name__=='__main__':main()
