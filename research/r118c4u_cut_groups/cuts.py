"""Finite directional branch diagnostic on actual capture and exact grouped control."""
from pathlib import Path
import ctypes as ct,subprocess as sp,tempfile,os,json,hashlib,time
import numpy as np
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain';T=D.parent/'r118c4t_deposition_covariance'
ld=np.longdouble;os.environ.setdefault('OMP_NUM_THREADS','4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(a):return float(np.sqrt(np.sum(abs(a)**2,dtype=ld)))
def rel(a,b):return norm(a-b)/max(norm(b),1e-300)
def expm(S,p):
 X=p*S;Z=np.eye(3,dtype=ld);v=Z.copy()
 for k in range(1,16):v=v@X/k;Z+=v
 return Z
def main():
 src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n=a['n'].reshape(nr,3);d=a['d'];w0=a['w0'];e=a['e'];L=nr*nc;AB=np.stack([a['A'],a['B']]);dAB=np.load(Q/'STOCK.npz')['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld);opp=np.argmin(n@n.T,axis=1);x=d[:,None]*n;x=(x-x[opp])/2;w0=(w0+w0[opp])/2;d0=np.sqrt(np.sum(x*x,axis=1));n0=x/d0[:,None];d1=d0.copy();groups=[]
 for j in np.argsort(d0):
  if not groups or abs(d0[j]-d0[groups[-1][0]])>ld('3e-16'):groups.append([int(j)])
  else:groups[-1].append(int(j))
 for g in groups:d1[g]=np.mean(d0[g],dtype=ld)
 v=np.sum((n0@S.T)*n0,axis=1);cross=[]
 for i in range(nr):
  for j in range(i+1,nr):
   gap=np.log(d0[i])-np.log(d0[j]);dv=v[i]-v[j]
   if 0<abs(gap)<ld('3e-16') and abs(dv)>ld('1e-10'):cross.append(dict(i=i,j=j,gap=float(gap),slope=float(dv),linear_crossing=float(-gap/dv)))
 def geom(d,p):
  y=n0@expm(S,p).T;f=np.sqrt(np.sum(y*y,axis=1));nn=y/f[:,None]
  if p==0:nn=n0.copy();dd=d.copy()
  else:dd=d*f/np.sqrt(np.sum(n0*n0,axis=1))
  w=w0/dd**3;w/=w.sum();return dd,nn,w
 def tangent(G,S):
  d,n,w=G;v=np.sum((n@S.T)*n,axis=1);dn=n@S.T-v[:,None]*n;dw=-3*w*(v-w@v);return v,dn,dw
 zero=np.zeros_like(S);dAB0=np.zeros_like(dAB);rows=[];arrays={'d_capture':d0,'d_grouped':d1,'n':n0,'w0':w0,'slopes':v};start=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4u_rei_') as tmp:
  for label,source,dd in [('captured_additive',D/'additive.cpp',d0),('grouped_additive',D/'additive.cpp',d1),('grouped_product',T/'split.cpp',d1)]:
   so=Path(tmp)/(label+'.so');sp.run(['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(source),'-o',str(so)],check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');scalar=ct.c_longdouble;types=[ct.c_int,ct.c_int]+[ptr]*7+[scalar]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[scalar,ptr,ptr,ptr,ptr,scalar,ptr];lib.dg_dual.restype=ct.c_int
   def ev(p,sg=0):
    G=geom(dd,p);d,n,w=G;v,dn,dw=tangent(G,sg*S);R=np.zeros((2,L),dtype=ld);J=R.copy();A=np.zeros((2,2,2,L),dtype=ld);ab=AB+p*dAB;theta=m[4]*np.exp(ld('.3')*p);tr=m[5]*np.exp(ld('.2')*p);args=[nr,nc,e,d,n.ravel(),w,w0,ab[0],ab[1],m[2],m[3],theta,tr,len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],R[0],R[1],J[0],J[1],v,sg*.3,dn.ravel(),dw,sg*dAB[0],sg*dAB[1],sg*.2,A.ravel()];assert lib.dg_dual(*args)==0;return R,J,A
   base,_,A0=ev(ld(0));arrays[label+'_base']=base
   for sg in [-1,1] if label=='grouped_additive' else [-1]:
    R,J,A=ev(ld(0),sg);tests=[]
    for ep0 in ['1e-8','1e-10','1e-12']:
     ep=ld(ep0);B,_,P1=ev(sg*ep);fd=(P1[:,0]-A0[:,0])/ep;fdall=(B-base)/ep
     r=dict(eps=float(ep),direct=rel(fd[0],A[0,1]),common=rel(fd[1],A[1,1]),total=rel(fdall,J));tests.append(r);arrays[f'{label}_{sg}_{ep0}_fd']=fd;arrays[f'{label}_{sg}_{ep0}_total']=fdall
    row=dict(case=label,sign=sg,primal_gap=rel(R,base),tests=tests);rows.append(row);arrays[f'{label}_{sg}_parts']=A;arrays[f'{label}_{sg}_J']=J;print(json.dumps(row),flush=True)
   np.savez_compressed(D/'PARTIAL.npz',**arrays)
 old=np.load(T/'RESULT.npz');oldJ=old['base_minus_J'];out=dict(rows=rows,groups=groups,near_crossings=cross,max_d_change=float(np.max(abs(d1-d0))),capture_additive_primal_gap=rel(arrays['captured_additive_base'],old['base_minus_parts'][:,0].sum(0)),capture_additive_jvp_gap=rel(arrays['captured_additive_-1_J'],oldJ),grouped_vs_capture_primal=rel(arrays['grouped_additive_base'],arrays['captured_additive_base']),source_sha=sha(src),additive_sha=sha(D/'additive.cpp'),product_sha=sha(T/'split.cpp'),seconds=time.monotonic()-start,scope='same source finite comparison; grouped d is explicit symmetry control, not exact captured geometry; linear crossing scales only')
 np.savez_compressed(D/'CUTS.npz',**arrays);(D/'CUTS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
