"""Actual native-source long-double decomposition and SO(3) covariance."""
from pathlib import Path
import numpy as np,json,ctypes as ct,hashlib,subprocess as sp,tempfile,os,time
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain';V=D.parent/'r118c4s_tie_frame'
os.environ.setdefault('OMP_NUM_THREADS','4');ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def expm(S,p):
 X=p*S;Z=np.eye(3,dtype=ld);v=Z.copy()
 for k in range(1,16):v=v@X/k;Z+=v
 return Z
def main():
 src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n=a['n'].reshape(nr,3);d=a['d'];w0=a['w0'];e=a['e'];cc=(e[1:]+e[:-1])/2;dc=np.tile(cc,nr);L=nr*nc;AB=np.stack([a['A'],a['B']]);dAB=np.load(Q/'STOCK.npz')['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld)
 opp=np.argmin(n@n.T,axis=1);x=d[:,None]*n;x=(x-x[opp])/2;w0=(w0+w0[opp])/2;zero=np.zeros_like(S);d0=np.zeros_like(dAB)
 def geom(p):
  y=x@expm(S,p).T;d=np.sqrt(np.sum(y*y,axis=1));n=y/d[:,None];w=w0/d**3;w/=w.sum();return d,n,w
 def tangent(G,T):
  d,n,w=G;v=np.sum((n@T.T)*n,axis=1);dn=n@T.T-v[:,None]*n;dw=-3*w*(v-w@v);return v,dn,dw
 def pressure(R,J,G,T):
  d,n,w=G;v,dn,_=tangent(G,T);U=(np.repeat(d,nc)*(R[1]+dc*R[0])).reshape(nr,nc).sum(1);dU=(np.repeat(d,nc)*(J[1]+dc*J[0])+np.repeat(d*v,nc)*(R[1]+dc*R[0])).reshape(nr,nc).sum(1);return np.einsum('i,ij,ik->jk',dU,n,n)+np.einsum('i,ij,ik->jk',U,dn,n)+np.einsum('i,ij,ik->jk',U,n,dn)
 arrays={};rows=[];rot=[];start=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4t_rei_') as tmp:
  so=Path(tmp)/'split.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(D/'split.cpp'),'-o',str(so)];sp.run(cmd,check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');scalar=ct.c_longdouble;types=[ct.c_int,ct.c_int]+[ptr]*7+[scalar]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[scalar,ptr,ptr,ptr,ptr,scalar,ptr];lib.dg_dual.restype=ct.c_int
  def ev(G,ab,theta,tr,T,DA,vt,vr):
   d,n,w=G;v,dn,dw=tangent(G,T);out=np.zeros((2,L),dtype=ld);J=out.copy();parts=np.zeros((2,2,2,L),dtype=ld)
   args=[nr,nc,e,d,n.ravel(),w,w0,ab[0],ab[1],m[2],m[3],theta,tr,len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],out[0],out[1],J[0],J[1],v,vt,dn.ravel(),dw,DA[0],DA[1],vr,parts.ravel()]
   assert lib.dg_dual(*args)==0;assert np.array_equal(parts[:,0].sum(0),out) and np.array_equal(parts[:,1].sum(0),J);return out,J,parts
  def path(p,sg=0):
   return ev(geom(p),AB+p*dAB,m[4]*np.exp(ld('.3')*p),m[5]*np.exp(ld('.2')*p),sg*S,sg*dAB,sg*.3,sg*.2)
  for label,p,sg,epss in [('base_minus',ld(0),-1,['1e-8','1e-10','1e-12']),('separated_minus',ld('-1e-7'),-1,['1e-9','1e-11'])]:
   R,J,A=path(p,sg);base,_,B=path(p);tests=[]
   for ep0 in epss:
    ep=ld(ep0);RP,_,C=path(p+sg*ep);fd=(C[:,0]-B[:,0])/ep;fdall=(RP-base)/ep
    err=fd-A[:,1];tot=fdall-J;nn=np.linalg.norm(np.asarray(tot,dtype=float));pow=np.sum(tot.reshape(2,nr,nc)**2,axis=(0,1));idx=np.argsort(-pow)[:6]
    row=dict(eps=float(ep),total_relative=rel(fdall,J),direct_relative=rel(fd[0],A[0,1]),common_relative=rel(fd[1],A[1,1]),direct_error=norm(err[0]),common_error=norm(err[1]),total_error=norm(tot),error_cancellation=norm(tot)/max(norm(err[0])+norm(err[1]),1e-300),top_channels=[int(i) for i in idx],top_fraction=float(pow[idx].sum()/max(pow.sum(),ld(1e-300))))
    tests.append(row);arrays[f'{label}_{ep0}_fd']=fd;arrays[f'{label}_{ep0}_total_fd']=fdall
   row=dict(case=label,primal_gap=rel(R,base),direct_tangent_norm=norm(A[0,1]),common_tangent_norm=norm(A[1,1]),total_tangent_norm=norm(J),tests=tests);rows.append(row);arrays[label+'_parts']=A;arrays[label+'_J']=J;print(json.dumps(row),flush=True)
   np.savez_compressed(D/'PARTIAL.npz',**arrays)
  # Keep actual shifted geometry and both physical direction and tensor strain covariant.
  p=ld('.0003');G=geom(p);T=S;ab=AB+p*dAB;theta=m[4]*np.exp(ld('.3')*p);tr=m[5]*np.exp(ld('.2')*p)
  R,J,A=ev(G,ab,theta,tr,T,dAB,.3,.2);Pi=pressure(R,J,G,T);arrays['covariance_Pi']=Pi;arrays['covariance_parts']=A
  th=ld('.73');c=np.cos(th);s=np.sin(th);rots=[np.array([[0,1,0],[0,0,1],[1,0,0]],dtype=ld),np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype=ld)]
  for k,U in enumerate(rots):
   GG=(G[0],np.ascontiguousarray(G[1]@U.T),G[2]);TT=U@T@U.T;RR,JJ,AA=ev(GG,ab,theta,tr,TT,dAB,.3,.2);PP=pressure(RR,JJ,GG,TT);ref=U@Pi@U.T
   row=dict(rotation=k,orthogonality=norm(U@U.T-np.eye(3,dtype=ld)),primal=rel(RR,R),array_jvp=rel(JJ,J),pressure_covariance=rel(PP,ref),direct_jvp=rel(AA[0,1],A[0,1]),common_jvp=rel(AA[1,1],A[1,1]),pressure_trace=float(np.trace(PP)));rot.append(row);arrays[f'rot_{k}_Pi']=PP;arrays[f'rot_{k}_ref']=ref;print(json.dumps(row),flush=True)
  old=np.load(V/'TIE.npz');prior_gap=rel(arrays['base_minus_J'],old['paired_-1_J'])
 np.savez_compressed(D/'RESULT.npz',**arrays);(D/'RESULT.json').write_text(json.dumps(dict(rows=rows,rotations=rot,prior_jvp_gap=prior_gap,source_sha=sha(src),kernel_sha=sha(D/'split.cpp'),prior_kernel_sha=sha(V/'wide.cpp'),seconds=time.monotonic()-start,scope='actual 32x129 source-derived long-double kernel, separated direct and common projection; same-kernel one-sided secants and SO(3) tensor covariance; not original binary64 parity or full owner'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
