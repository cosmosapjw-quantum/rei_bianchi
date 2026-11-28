"""Long-double same-kernel secants, exact antipodal fixture and pressure decomposition."""
from pathlib import Path
import numpy as np,json,ctypes as ct,hashlib,subprocess as sp,tempfile,os,time
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain'
os.environ.setdefault('OMP_NUM_THREADS','4')
ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def expm(S,p):
 X=p*S;Z=np.eye(3,dtype=ld);v=Z.copy()
 for k in range(1,14):v=v@X/k;Z+=v
 return Z
def main():
 p=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in p.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n=a['n'].reshape(nr,3);d=a['d'];w0=a['w0'];e=a['e'];cc=(e[1:]+e[:-1])/2;dc=np.tile(cc,nr);z=np.load(Q/'STOCK.npz');AB=np.stack([a['A'],a['B']]);dAB=z['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld)
 opp=np.argmin(n@n.T,axis=1);assert np.array_equal(opp[opp],np.arange(nr))
 x0=d[:,None]*n;xpair=(x0-x0[opp])/2
 pairgap=float(np.max(np.abs(x0+x0[opp])));w0pair=(w0+w0[opp])/2
 def geometry(x,w0,S,p):
  v=x@expm(S,p).T;d=np.sqrt(np.sum(v*v,axis=1));n=v/d[:,None];w=w0/d**3;w/=w.sum();return d,n,w
 def tangent(G,S):
  d,n,w=G;v=np.sum((n@S.T)*n,axis=1);dn=n@S.T-v[:,None]*n;dw=-3*w*(v-w@v);return v,dn,dw
 def press(R,G,S=None,J=None):
  d,n,w=G;U=(np.repeat(d,nc)*(R[1]+dc*R[0])).reshape(nr,nc).sum(1);Pi=np.einsum('i,ij,ik->jk',U,n,n)
  if S is None:return Pi
  v,dn,dw=tangent(G,S);part=np.repeat(d,nc)*(J[1]+dc*J[0]);mov=np.repeat(d*v,nc)*(R[1]+dc*R[0]);dU=(part+mov).reshape(nr,nc).sum(1);A=np.einsum('i,ij,ik->jk',dU,n,n);B=np.einsum('i,ij,ik->jk',U,dn,n)+np.einsum('i,ij,ik->jk',U,n,dn);den=max(np.sum(abs(part)+abs(mov)),ld(1e-300));return A+B,A,B,float(abs(np.sum(part+mov))/den)
 rows=[];arrays={'opposite':opp,'x_captured':x0,'x_pair':xpair,'w0_pair':w0pair};tm=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4s_tie_') as tmp:
  so=Path(tmp)/'wide.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(D/'wide.cpp'),'-o',str(so)];sp.run(cmd,check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');scalar=ct.c_longdouble
  types=[ct.c_int,ct.c_int]+[ptr]*7+[scalar]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[scalar,ptr,ptr,ptr,ptr,scalar];lib.dg_dual.restype=ct.c_int
  def ev(G,w0,ab,theta,tr,S0,dA,vt,vr):
   d,n,w=G;v,dn,dw=tangent(G,S0);out=np.zeros((2,nr*nc),dtype=ld);J=out.copy()
   args=[nr,nc,e,d,n.ravel(),w,w0,ab[0],ab[1],m[2],m[3],theta,tr,len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],out[0],out[1],J[0],J[1],v,vt,dn.ravel(),dw,dA[0],dA[1],vr]
   rc=lib.dg_dual(*args);assert rc==0,rc;return out,J
  zero=np.zeros_like(S);dab0=np.zeros_like(dAB);expected=np.stack([a['rhsN'],a['rhsV']])
  for label,x,wref in [('captured_normalized',x0,w0),('paired',xpair,w0pair)]:
   G=geometry(x,wref,S,ld(0));R0,_=ev(G,wref,AB,m[4],m[5],zero,dab0,0.,0.)
   rawgap=rel(R0,expected);d,n,w=G;paird=float(np.max(abs(d-d[opp])));pairn=float(np.max(abs(n+n[opp])))
   for sg in [-1,1]:
    SS=sg*S;R,J=ev(G,wref,AB,m[4],m[5],SS,sg*dAB,sg*.3,sg*.2);dp,stock,orient,en=press(R,G,SS,J)
    tests=[]
    for ep in [ld('1e-8'),ld('1e-10'),ld('1e-12')]:
     h=sg*ep;Gp=geometry(x,wref,S,h);Rp,_=ev(Gp,wref,AB+h*dAB,m[4]*np.exp(ld('.3')*h),m[5]*np.exp(ld('.2')*h),zero,dab0,0.,0.)
     fd=(Rp-R0)/ep;fP=(press(Rp,Gp)-press(R0,G))/ep
     tests.append(dict(eps=float(ep),array_relative=rel(fd,J),pressure_relative=rel(fP,dp)))
     arrays[f'{label}_{sg}_{float(ep):g}_fd']=fd
    row=dict(case=label,direction=sg,source_primal_gap=rawgap,dual_primal_gap=rel(R,R0),pair_d_gap=paird,pair_n_gap=pairn,energy=en,pressure_trace=float(np.trace(dp)),pressure_stf_norm=norm(dp-np.eye(3,dtype=ld)*np.trace(dp)/3),orientation_fraction=norm(orient)/max(norm(dp),1e-300),tests=tests)
    arrays[f'{label}_{sg}_J']=J;arrays[f'{label}_{sg}_pressure']=dp;arrays[f'{label}_{sg}_pressure_stock']=stock;arrays[f'{label}_{sg}_pressure_orientation']=orient;arrays[f'{label}_{sg}_R']=R
    rows.append(row);print(json.dumps(row),flush=True)
   np.savez_compressed(D/'PARTIAL.npz',**arrays);(D/'PARTIAL.json').write_text(json.dumps(dict(rows=rows),indent=2)+'\n')
  # Independent physical observable: response decomposition for smooth separated cuts.
  G=geometry(xpair,w0pair,S,ld('.0003'));R0,_=ev(G,w0pair,AB,m[4],m[5],zero,dab0,0.,0.)
  T=np.diag(np.array([1.,-1.,0.],dtype=ld));U=np.array([[0.,.5,0.],[.5,0.,0.],[0.,0.,0.]],dtype=ld);obs=[]
  for label,SS,DA,vt,vr in [('diagonal',T,dab0,0.,0.),('off_diagonal',U,dab0,0.,0.),('combined',T+U,dab0,0.,0.),('stock_thermal',zero,dAB,.3,.2)]:
   R,J=ev(G,w0pair,AB,m[4],m[5],SS,DA,vt,vr);dp,stock,orient,en=press(R,G,SS,J);stf=dp-np.eye(3,dtype=ld)*np.trace(dp)/3
   obs.append(dict(case=label,pressure_stf=np.asarray(stf,dtype=float).tolist(),stf_norm=norm(stf),orientation_norm=norm(orient),energy=en,trace=float(np.trace(dp))))
   arrays['obs_'+label]=dp;arrays['obs_'+label+'_J']=J
  linearity=rel(arrays['obs_combined'],arrays['obs_diagonal']+arrays['obs_off_diagonal'])
  out=dict(rows=rows,observable=obs,observable_additivity=linearity,raw_antipodal_gap=pairgap,raw_weight_gap=float(np.max(abs(w0-w0[opp]))),source_sha=sha(p),dual_sha=sha(D/'wide.cpp'),prior_sha=sha(Q/'stock.cpp'),seconds=time.monotonic()-tm,scope='long-double primal and directional source-derived kernel, normalized capture and exact antipodal control; same-kernel secants not independent native binary64 or full owner. Shifted STF pressure response decomposition.')
 np.savez_compressed(D/'TIE.npz',**arrays);(D/'TIE.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
