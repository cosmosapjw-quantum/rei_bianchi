"""Frame-consistent analytic ray direction, normalized weight, log d and theta JVP."""
from pathlib import Path
import numpy as np,json,ctypes as ct,hashlib,subprocess as sp,tempfile,os,time
from scipy.linalg import expm
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp'
os.environ.setdefault('OMP_NUM_THREADS','4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(a,b):return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-300))
def main():
 src=P/'original_dg_rhs.cpp';p=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ') for l in p.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n0=a['n'].reshape(nr,3);d0=a['d'];w0=a['w0'];wbase=a['w'];dc=np.tile((a['e'][1:]+a['e'][:-1])/2,nr);Q=lambda z:z[1]+dc*z[0];total=lambda x:float(np.sum(x,dtype=np.longdouble));norm1=lambda x:total(abs(x))
 S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]]);assert abs(np.trace(S))<1e-15
 def geom(p):
  if p==0.:return d0.copy(),n0.copy(),wbase.copy()
  x=(n0*d0[:,None])@expm(p*S).T;d=np.linalg.norm(x,axis=1);n=x/d[:,None];w=w0/d**3;w/=w.sum();return d,n,w
 def tangent(d,n,w,sign=1.):
  S1=sign*S;v=np.einsum('ni,ij,nj->n',n,S1,n);dn=n@S1.T-v[:,None]*n;dw=-3*w*(v-w@v);return v,dn,dw
 def pressure(R,d,n):
  U=(np.repeat(d,nc)*Q(R)).reshape(nr,nc).sum(1);return np.einsum('i,ij,ik->jk',U,n,n)
 rows=[];arrays={};tm=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4q_dg_') as tmp:
  so=Path(tmp)/'dg.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(src),str(D/'topology.cpp'),'-o',str(so)];sp.run(cmd,check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
  types=[ct.c_int,ct.c_int]+[ptr]*7+[ct.c_double]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_rhs.argtypes=types+[ptr,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[ct.c_double,ptr,ptr];lib.dg_rhs.restype=lib.dg_dual.restype=ct.c_int
  def evaluate(d,n,w,theta,vd=None,vt=0.,dn=None,dw=None):
   out=np.zeros((2,nr*nc));dv=out.copy();args=[nr,nc,a['e'],d,n.ravel(),w,w0,a['A'],a['B'],m[2],m[3],theta,m[5],len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],out[0],out[1]]
   if vd is None:rc=lib.dg_rhs(*args,np.zeros(6))
   else:rc=lib.dg_dual(*args,dv[0],dv[1],vd,vt,dn.ravel(),dw)
   assert rc==0,(rc,theta);return out,dv
  expected=np.stack([a['rhsN'],a['rhsV']]);base,_=evaluate(*geom(0.),m[4]);basegap=rel(base,expected);assert basegap<1e-12
  # Shift away from actual near-coincident ray cuts; base one-sided comparisons explicitly track tie difficulty.
  for label,offset,sign,vt,epss in [('shifted_joint',.0003,1.,.3,[1e-7,3e-8]),('base_plus',0.,1.,.3,[1e-8,1e-9,1e-10]),('base_minus',0.,-1.,-.3,[1e-8,1e-9,1e-10])]:
   d,n,w=geom(offset);v,dn,dw=tangent(d,n,w,sign);theta=m[4]*np.exp(.3*offset)
   R,J=evaluate(d,n,w,theta,v,vt,dn,dw);ref,_=evaluate(d,n,w,theta);primal=rel(R,ref)
   weight=np.repeat(d,nc);dweight=weight*np.repeat(v,nc);part=weight*Q(J);mov=dweight*Q(R);den=max(norm1(part)+norm1(mov),1e-300)
   U=(weight*Q(R)).reshape(nr,nc).sum(1);dU=(part+mov).reshape(nr,nc).sum(1)
   dPi=np.einsum('i,ij,ik->jk',dU,n,n)+np.einsum('i,ij,ik->jk',U,dn,n)+np.einsum('i,ij,ik->jk',U,n,dn)
   tests=[]
   for ep in epss:
    dp,np1,wp=geom(offset+sign*ep);Rp,_=evaluate(dp,np1,wp,theta*np.exp(vt*ep))
    if label=='shifted_joint':
     dm,nm,wm=geom(offset-sign*ep);Rm,_=evaluate(dm,nm,wm,theta*np.exp(-vt*ep));fd=(Rp-Rm)/(2*ep);fP=(pressure(Rp,dp,np1)-pressure(Rm,dm,nm))/(2*ep)
    else:fd=(Rp-ref)/ep;fP=(pressure(Rp,dp,np1)-pressure(ref,d,n))/ep
    tests.append(dict(eps=ep,relative=rel(fd,J),pressure_relative=rel(fP,dPi),fd_norm=float(np.linalg.norm(fd))));arrays[f'{label}_fd_{ep:g}']=fd
   row=dict(case=label,offset=offset,sign=sign,primal_relative=primal,jvp_norm=float(np.linalg.norm(J)),number_relative=abs(total(J[0]))/max(norm1(J[0]),1e-300),energy_fixed_weight=abs(total(part))/den,energy_product_rule=abs(total(part+mov))/den,pressure_trace_gap=abs(np.trace(dPi)-total(part+mov))/den,pressure_norm=float(np.linalg.norm(dPi)),n_dot_dn=float(np.max(abs(np.sum(n*dn,axis=1)))),sum_dw=float(abs(dw.sum())),tests=tests)
   rows.append(row);arrays[label+'_primal']=R;arrays[label+'_jvp']=J;arrays[label+'_pressure']=dPi;print(json.dumps(row),flush=True)
   np.savez_compressed(D/'TOPOLOGY_PREFIX.npz',**arrays);(D/'TOPOLOGY_PREFIX.json').write_text(json.dumps(dict(rows=rows,native_base_gap=basegap),indent=2)+'\n')
 np.savez_compressed(D/'TOPOLOGY.npz',**arrays);(D/'TOPOLOGY.json').write_text(json.dumps(dict(rows=rows,native_base_gap=basegap,source_sha=sha(src),snapshot_sha=sha(p),dual_sha=sha(D/'topology.cpp'),seconds=time.monotonic()-tm,scope='controlled volume-preserving frame perturbation of actual DG source snapshot, canonical stock held fixed; not live stock/chemistry update'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
