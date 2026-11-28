"""Source-derived native DG stock/geometry/thermal/depth chain JVP and local update."""
from pathlib import Path
import numpy as np,json,ctypes as ct,hashlib,subprocess as sp,tempfile,os,time
from scipy.linalg import expm
from numpy.polynomial.legendre import leggauss
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp'
os.environ.setdefault('OMP_NUM_THREADS','4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(x,y):return float(np.linalg.norm(x-y)/max(np.linalg.norm(y),1e-300))
def main():
 src=P/'original_dg_rhs.cpp';snap=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ') for l in snap.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n0=a['n'].reshape(nr,3);d0=a['d'];w0=a['w0'];wbase=a['w'];e=a['e'];cc=(e[:-1]+e[1:])/2;hh=np.diff(e)/2;dc=np.tile(cc,nr)
 # Rebuild original 32-node canonical Gram, from source Grid::coefficients.
 gl,gw=leggauss(32);q=cc[:,None]+hh[:,None]*gl;mu=q*q/np.expm1(q)*hh[:,None]*gw
 gm=np.stack([np.sum(mu*gl**k,axis=1) for k in range(3)])
 gm=gm[:,None,:]*w0[None,:,None];g0,g1,g2=gm.reshape(3,-1);det=g0*g2-g1*g1;hal=np.tile(hh,nr)
 def coeff(Z):
  N,V=Z;v=V/hal
  return np.stack([(g2*N-g1*v)/det,(g0*v-g1*N)/det])
 Z=np.stack([a['N']+a['dN'],a['V']+a['dV']]);AB=coeff(Z);actualAB=np.stack([a['A'],a['B']]);base_coeff=rel(AB,actualAB);assert base_coeff<1e-9
 # Use captured coefficients as exact primal; source-inverted moment tangent.
 S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]]);v0=np.einsum('ni,ij,nj->n',n0,S,n0)
 dZ=Z*np.repeat(.21+.15*v0,nc)[None,:];dAB=coeff(dZ);assert np.min(1+actualAB[0]-abs(actualAB[1]))>0
 def geom(p):
  if p==0.:return d0.copy(),n0.copy(),wbase.copy()
  x=(n0*d0[:,None])@expm(p*S).T;d=np.linalg.norm(x,axis=1);n=x/d[:,None];w=w0/d**3;w/=w.sum();return d,n,w
 def tangent(d,n,w,sign):
  v=np.einsum('ni,ij,nj->n',n,sign*S,n);dn=n@(sign*S).T-v[:,None]*n;dw=-3*w*(v-w@v);return v,dn,dw
 def press(R,d,n):
  U=(np.repeat(d,nc)*(R[1]+dc*R[0])).reshape(nr,nc).sum(1);return np.einsum('i,ij,ik->jk',U,n,n)
 rows=[];arrays={'Z':Z,'dZ':dZ,'AB':actualAB,'dAB':dAB,'gram':gm,'centres':cc,'half':hh};tm=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4r_dg_') as tmp:
  so=Path(tmp)/'dg.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(src),str(D/'stock.cpp'),'-o',str(so)];sp.run(cmd,check=True,timeout=120)
  lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');types=[ct.c_int,ct.c_int]+[ptr]*7+[ct.c_double]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_rhs.argtypes=types+[ptr,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[ct.c_double,ptr,ptr,ptr,ptr,ct.c_double];lib.dg_rhs.restype=lib.dg_dual.restype=ct.c_int
  def evaluate(g,ab,theta,tr,direction=None):
   d,n,w=g;out=np.zeros((2,nr*nc));jvp=out.copy();args=[nr,nc,e,d,n.ravel(),w,w0,ab[0],ab[1],m[2],m[3],theta,tr,len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],out[0],out[1]]
   if direction is None:rc=lib.dg_rhs(*args,np.zeros(6))
   else:
    vd,vt,dn,dw,da,vr=direction;rc=lib.dg_dual(*args,jvp[0],jvp[1],vd,vt,dn.ravel(),dw,da[0],da[1],vr)
   assert rc==0,rc;return out,jvp
  base,_=evaluate(geom(0.),actualAB,m[4],m[5]);native_gap=rel(base,np.stack([a['rhsN'],a['rhsV']]));assert native_gap<1e-10
  for name,offset,sg,geom_active,epss in [('stock_only',0.,1.,False,[1e-3,1e-4,1e-5]),('shifted_plus',.0003,1.,True,[1e-6,1e-7,3e-8]),('base_minus',0.,-1.,True,[1e-8,1e-9,1e-10])]:
   G=geom(offset);d,n,w=G;v,dn,dw=tangent(d,n,w,sg if geom_active else 0.);vt=sg*.3 if geom_active else 0.;vr=sg*.2;vd=sg*.4
   ab=actualAB+offset*dAB;theta=m[4]*np.exp(.3*offset);tr=m[5]*np.exp(.2*offset);depth=m[6]*np.exp(.4*offset)
   R,J=evaluate(G,ab,theta,tr,(v,vt,dn,dw,sg*dAB,vr));ref,_=evaluate(G,ab,theta,tr)
   zbase=Z+offset*dZ;inc=depth*R;dinc=depth*(J+vd*R);dout=sg*dZ+dinc
   # Compare derivative of increment separately; final stock update is weakly sensitive at this depth.
   U=(np.repeat(d,nc)*(R[1]+dc*R[0])).reshape(nr,nc).sum(1);part=np.repeat(d,nc)*(J[1]+dc*J[0]);mov=np.repeat(d*v,nc)*(R[1]+dc*R[0]);den=max(np.sum(abs(part)+abs(mov)),1e-300);dU=(part+mov).reshape(nr,nc).sum(1)
   dp=np.einsum('i,ij,ik->jk',dU,n,n)+np.einsum('i,ij,ik->jk',U,dn,n)+np.einsum('i,ij,ik->jk',U,n,dn)
   diP=depth*(dp+vd*press(R,d,n))
   tests=[]
   for ep in epss:
    def evalp(h):
     pp=offset+sg*h;g=geom(pp) if geom_active else G;tt=theta*np.exp(vt*h);rr=tr*np.exp(vr*h);de=depth*np.exp(vd*h);abp=ab+sg*h*dAB
     x,_=evaluate(g,abp,tt,rr);return de*x,de*press(x,g[0],g[1]),zbase+sg*h*dZ+de*x,float(np.min(1+abp[0]-abs(abp[1])))
    a1,p1,z1,mg1=evalp(ep)
    if name=='base_minus':a2,p2,z2,mg2=depth*ref,depth*press(ref,d,n),zbase+depth*ref,float(np.min(1+ab[0]-abs(ab[1])));fac=ep
    else:a2,p2,z2,mg2=evalp(-ep);fac=2*ep
    fd=(a1-a2)/fac;fdp=(p1-p2)/fac;fdo=(z1-z2)/fac
    tests.append(dict(eps=ep,increment_relative=rel(fd,dinc),pressure_relative=rel(fdp,diP),full_update_relative=rel(fdo,dout),min_margin=min(mg1,mg2)))
    arrays[f'{name}_fd_{ep:g}']=fd;arrays[f'{name}_pressure_fd_{ep:g}']=fdp
   row=dict(case=name,primal_relative=rel(R,ref),increment_norm=float(np.linalg.norm(dinc)),input_tangent_norm=float(np.linalg.norm(dZ)),number_residual=float(abs(J[0].sum())/max(np.sum(abs(J[0])),1e-300)),energy_residual=float(abs(np.sum(part+mov,dtype=np.longdouble))/den),pressure_trace_residual=float(abs(np.trace(dp)-np.sum(part+mov))/den),tests=tests)
   arrays[name+'_increment_jvp']=dinc;arrays[name+'_pressure_jvp']=diP;arrays[name+'_R']=R;arrays[name+'_J']=J;arrays[name+'_d']=d;arrays[name+'_v']=v
   rows.append(row);print(json.dumps(row),flush=True)
 np.savez_compressed(D/'STOCK.npz',**arrays)
 (D/'STOCK.json').write_text(json.dumps(dict(rows=rows,native_base_gap=native_gap,coefficient_parity=base_coeff,source_sha=sha(src),snapshot_sha=sha(snap),dual_sha=sha(D/'stock.cpp'),seconds=time.monotonic()-tm,scope='actual C4N canonical stock collision, controlled joint frame/stock/thermal/optical depth and one-cell signed update; not chemistry or full owner chain'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
