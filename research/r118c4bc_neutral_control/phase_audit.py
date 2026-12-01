"""Diagnostic inverse-clock registration; original fixed-coordinate gates unchanged."""
from pathlib import Path
import json,numpy as np,hashlib
from three_level import t1_chain,at
from neutral_math import phase
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 z=np.load(D/'THREE_LEVEL.npz');j=json.loads((D/'THREE_LEVEL.json').read_text());assert sha(D/'THREE_LEVEL.npz')==j['raw_sha']
 a,info=t1_chain('ZERO');b,_=t1_chain('PLUS');out=[]
 for mode in ['fixed_a','fixed_t']:
  q=z[mode+'_coordinate'];p=mode+'_x_HII';r1=z[p+'_T1_PLUS']-z[p+'_T1_ZERO'];r2=z[p+'_T2_PLUS']-z[p+'_T2_ZERO'];x2=z[p+'_T2_ZERO']
  delta=r2-r1;above=abs(r2)>=1e-7;fail=above&(abs(delta)>=.1*abs(r2));key='a' if mode=='fixed_a' else 'time_s'
  for i in np.flatnonzero(fail):
   xx=a['x_HII'];ix=np.flatnonzero((xx[:-1]<=x2[i])&(xx[1:]>x2[i]));u=np.log(a['a'])
   if len(ix)==0:
    out.append(dict(mode=mode,coordinate=float(q[i]),status='NO_UPWARD_CROSSING'));continue
   k=ix[np.argmin(abs(a[key][ix]-q[i]))];f=(x2[i]-xx[k])/(xx[k+1]-xx[k]);up=u[k]+f*(u[k+1]-u[k]);q1=float(np.exp(up) if mode=='fixed_a' else a['time_s'][k]+f*(a['time_s'][k+1]-a['time_s'][k]))
   if not (b[key][0]<=q1<=b[key][-1]):
    out.append(dict(mode=mode,coordinate=float(q[i]),status='ALIGNED_OUTSIDE_PLUS'));continue
   xa=float(at(a,mode,np.array([q1]),'x_HII')[0]);xb=float(at(b,mode,np.array([q1]),'x_HII')[0]);assert abs(xa-x2[i])<1e-12
   rr=xb-xa;shift,rem=phase(r1[i],rr,r2[i]);assert abs(shift+rem-delta[i])<1e-20
   out.append(dict(mode=mode,status='COMPLETE',coordinate=float(q[i]),aligned_coordinate=q1,coordinate_shift=q1-float(q[i]),x2=float(x2[i]),r1=float(r1[i]),r2=float(r2[i]),aligned_r1=rr,D12=float(delta[i]),clock_shift_contribution=float(shift),remaining=float(rem),relative_original=abs(float(delta[i]/r2[i])),relative_aligned_diagnostic=abs(float(rem/r2[i]))))
 (D/'PHASE.json').write_text(json.dumps(dict(scope='Diagnostic inverse matching on actual T1 ZERO trajectory, original T2 query coordinates and T1 PLUS at aligned q. Not a replacement of fixed-coordinate observable, nor causal proof of phase error.',raw_sha=j['raw_sha'],T1_archives=info,rows=out),indent=2,allow_nan=False)+'\n')
 print('PHASE',len(out),[(v['mode'],v['coordinate'],v.get('relative_original'),v.get('relative_aligned_diagnostic')) for v in out],flush=True)
if __name__=='__main__':main()
