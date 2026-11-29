"""Isolate one minimum branch crossing using captured geometry, actual energy nodes.
Controlled tr(p), theta(p) path with frozen coframe and one positive GH node."""
from pathlib import Path
import numpy as np,json,ctypes as ct,subprocess as sp,tempfile,hashlib,mpmath as mp,time
from scipy.optimize import brentq
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';U=D.parent/'r118c4u_cut_groups';X=D.parent/'r118c4x_full_events';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(a,b):return float(np.sqrt(np.sum((a-b)**2,dtype=ld))/max(np.sqrt(np.sum(b*b,dtype=ld)),1e-300))
def main():
 st=time.monotonic();src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);L=nr*nc;z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];w0=z['w0'];S=np.zeros((3,3),dtype=ld);AB=np.stack([a['A'],a['B']]);dAB=np.zeros_like(AB);i,j=0,1;lo,hi,th,tr=m[2:6];zl=a['zl'];gh=np.where(a['zh']>0)[0][0];zh=np.ascontiguousarray(a['zh'][gh:gh+1]);wh=np.ascontiguousarray(a['wh'][gh:gh+1]);nn=n/np.sqrt(np.sum(n*n,axis=1))[:,None];eta0=zh[0]*np.sqrt(4*th*(1-nn[i]@nn[j]));h=ld('.001');cross=ld('.37')*h
 raw=np.r_[lo,hi,(np.log(d[:,None])+np.log(a['e'])).ravel()];raw=np.sort(raw[(raw>=lo)&(raw<=hi)])
 def eta(p):return eta0*np.exp(ld('.15')*p)
 def cuts(p):
  x=eta(p);c=np.sort(np.r_[raw,raw-x,lo,hi-x]);return np.unique(c[(c>=lo)&(c<=hi-x)])
 def nodes(p):
  c=cuts(p);return c,(c[:-1,None]*(1-zl)+c[1:,None]*(1+zl))/2
 c,ys=nodes(cross);star=np.log(3*eta(cross)*tr*np.exp(ld('.2')*cross)/np.expm1(eta(cross)));gap=c[1:]-c[:-1];dist=np.where(gap[:,None]>.01,abs(ys-star),np.inf);ix,g=np.unravel_index(np.argmin(dist),dist.shape);assert gap[ix]>.01
 # choose tr so a broad-panel actual GL node crosses the min switch at prescribed p.
 yc=ys[ix,g];Tr=np.exp(yc-ld('.2')*cross)*np.expm1(eta(cross))/(3*eta(cross))
 c0,y0=nodes(ld(0));c1,y1=nodes(h);assert len(c0)==len(c1)==len(c)
 def ystar(p):return np.log(3*eta(p)*Tr*np.exp(ld('.2')*p)/np.expm1(eta(p)))
 f0=y0-ystar(0);f1=y1-ystar(h);roots=[];ev=[]
 for a0,b0 in np.argwhere(f0*f1<0):
  f=lambda p:float(nodes(ld(p))[1][a0,b0]-ystar(ld(p)))
  r=brentq(f,0.,float(h),xtol=1e-17);roots.append(ld(r));ev.append(dict(panel=int(a0),gl=int(b0),t=float(r),residual=abs(f(r)),g0=float(f0[a0,b0]),g1=float(f1[a0,b0])))
 assert roots and any(abs(x-cross)<1e-9 for x in roots)
 # Ensure shifted/canonical membership stable by endpoint and maximum gap screen, not global certificate.
 l=np.log(d);gmin=float(np.min(abs(l[:,None]-l[None,:]-eta0)));assert gmin>float(eta(h)-eta0)
 roots=np.unique(np.array(roots,dtype=ld));cc=np.r_[ld(0),roots,h];arr={};rows=[];ker=X/'event_full.cpp'
 print('minimum roots',ev,'Tr',float(Tr),'panel',ix,g,flush=True)
 with tempfile.TemporaryDirectory(prefix='c4y_min_') as tmp:
  so=Path(tmp)/'event.so';sp.run(['g++','-O3','-std=gnu++17','-fopenmp','-fPIC','-shared',str(ker),'-lquadmath','-o',str(so)],check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');ip=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS');sc=ct.c_longdouble
  lib.event_run.argtypes=[ct.c_int,ct.c_int]+[ptr]*6+[sc]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr]+[ptr]*3+[ct.c_int,ptr,ct.c_int,ip,ct.c_int,ptr,ptr,ct.c_int,ptr];lib.event_run.restype=ct.c_int
  for mode,cs in [('unsegmented',np.r_[ld(0),h]),('segmented',cc)]:
   gl,gw=np.polynomial.legendre.leggauss(4);nodes0=np.concatenate([(l+r)/2+(r-l)*gl.astype(ld)/2 for l,r in zip(cs[:-1],cs[1:])]);weights=np.concatenate([(r-l)*gw.astype(ld)/(2*h) for l,r in zip(cs[:-1],cs[1:])]);eps=np.array([h],dtype=ld);pairs=np.array([i*nr+j],np.int32);out=np.zeros((16+4*len(nodes0))*L,dtype=ld)
   args=[nr,nc,a['e'],d,n.ravel(),w0,AB[0],AB[1],lo,hi,th,Tr,len(zh),zh,wh,len(zl),zl,a['wl'],S.ravel(),dAB[0],dAB[1],1,eps,1,pairs,1,nodes0,weights,len(nodes0),out];rc=lib.event_run(*args);assert rc==0,rc
   o=out.reshape(-1,2,2,L);fd,base,_,pred=o[:4];r=dict(mode=mode,nodes=len(nodes0),direct=rel(pred[0],fd[0]),common=rel(pred[1],fd[1]),total=rel(pred.sum(0),fd.sum(0)),base_total=rel(base.sum(0),fd.sum(0)));rows.append(r);arr[mode+'_out']=o[:4];arr[mode+'_weights']=weights;arr[mode+'_nodes']=nodes0;print(json.dumps(r),flush=True)
 np.savez_compressed(D/'MINIMUM.npz',**arr);(D/'MINIMUM.json').write_text(json.dumps(dict(rows=rows,events=ev,h=float(h),pair=[i,j],GH_index=int(gh),controlled_Tr=float(Tr),source_sha=sha(src),kernel_sha=sha(ker),seconds=time.monotonic()-st,scope='controlled min-only crossing on actual fixed geometry and energy quadrature; single positive GH node; numerical branch isolation, no general completeness'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
