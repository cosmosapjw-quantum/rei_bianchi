"""Same-edge Doppler event integration using actual binary128 DG kernel."""
from pathlib import Path
import numpy as np,json,ctypes as ct,subprocess as sp,tempfile,os,time,hashlib,mpmath as mp
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';U=D.parent/'r118c4u_cut_groups';Q=D.parent/'r118c4r_stock_chain';V=D.parent/'r118c4v_quad_cuts';ld=np.longdouble
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(a,b):return norm(a-b)/max(norm(b),1e-300)
def main():
 src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);L=nr*nc
 z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];w0=z['w0'];AB=np.stack([a['A'],a['B']]);dAB=np.load(Q/'STOCK.npz')['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld)
 mp.mp.dps=65;mq=lambda x:mp.mpf(np.format_float_scientific(x,precision=24,unique=False));dd=list(map(mq,d));nn=[mp.matrix(list(map(mq,r))) for r in n];SS=mp.matrix([[mq(x) for x in r] for r in S]);T=[nn0.T*nn0 for nn0 in nn];S2=SS*SS;S3=S2*SS
 def logd(i,p):
  # exp(2pS) expansion; terms through degree 8, negligible at |p|<=1e-8.
  v=nn[i];t=v;tot=v.copy()
  for k in range(1,9):t=(2*p/k)*(SS*t);tot+=t
  return mp.log(dd[i])+mp.log((v.T*tot)[0]/T[i][0])/2
 slopes=[(v.T*SS*v)[0]/T[i][0] for i,v in enumerate(nn)]
 pairs0=[(1,3),(3,1),(9,11),(11,9),(13,15),(15,13),(8,12),(12,8)];pairs=np.array([i*nr+j for i,j in pairs0],dtype=np.int32)
 rows=[];arr={'d':d,'n':n,'w0':w0,'pairs':np.array(pairs0)};st=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4w_event_') as tmp:
  so=Path(tmp)/'event.so';sp.run(['g++','-O3','-std=gnu++17','-fopenmp','-fPIC','-shared',str(D/'event.cpp'),'-lquadmath','-o',str(so)],check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');ip=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS');sc=ct.c_longdouble
  lib.event_run.argtypes=[ct.c_int,ct.c_int]+[ptr]*6+[sc]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr]+[ptr]*3+[ct.c_int,ptr,ct.c_int,ip,ct.c_int,ptr,ptr,ct.c_int,ptr];lib.event_run.restype=ct.c_int
  for sg,eh in [(-1,'1e-10'),(1,'1e-10'),(-1,'1e-8')]:
   h=mp.mpf(eh);events=[];roots=[]
   for i in range(nr):
    for j in range(i+1,nr):
     g=mp.log(dd[i]/dd[j]);dv=sg*(slopes[i]-slopes[j])
     if abs(g)>2*h:continue
     if g==0 or dv==0:continue
     f=lambda t:logd(i,sg*t)-logd(j,sg*t)
     if mp.sign(g)!=mp.sign(f(h)):
      lo=mp.mpf(0);hi=h
      for _ in range(100):
       mid=(lo+hi)/2
       if mp.sign(f(mid))==mp.sign(g):lo=mid
       else:hi=mid
      r=(lo+hi)/2;events.append(dict(i=i,j=j,t=mp.nstr(r,38),residual=mp.nstr(abs(f(r)),8),linear=mp.nstr(-g/dv,38)));roots.append(r)
   # Numerically identical roots from antipodal symmetry are coalesced ONLY for quadrature partition; no geometry merging.
   roots.sort();cuts=[mp.mpf(0)]
   for r in roots:
    if r-cuts[-1]>mp.mpf('1e-35'):cuts.append(r)
   cuts.append(h);x=[];wt=[]
   for l,r in zip(cuts,cuts[1:]):
    for z0 in [-1/mp.sqrt(3),1/mp.sqrt(3)]:x.append((l+r)/2+z0*(r-l)/2);wt.append((r-l)/(2*h))
   nodes=np.array([mp.nstr(v,30) for v in x],dtype=ld);weights=np.array([mp.nstr(v,30) for v in wt],dtype=ld);eps=np.array([eh],dtype=ld)
   out=np.zeros((16+4*len(nodes))*L,dtype=ld);args=[nr,nc,a['e'],d,n.ravel(),w0,AB[0],AB[1],m[2],m[3],m[4],m[5],len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],S.ravel(),dAB[0],dAB[1],sg,eps,1,pairs,len(pairs),nodes,weights,len(nodes),out];rc=lib.event_run(*args);assert rc==0,rc
   out=out.reshape(-1,2,2,L);fd,base,mid,pred=out[:4];key=f'{sg}_{eh}'
   def errors(J):return dict(direct=rel(J[0],fd[0]),common=rel(J[1],fd[1]),total=rel(J.sum(0),fd.sum(0)))
   row=dict(sign=sg,eps=float(h),events=events,segments=len(cuts)-1,quadrature_nodes=len(nodes),base=errors(base),midpoint=errors(mid),event=errors(pred),weight_sum=float(weights.sum()));rows.append(row);arr[key+'_out']=out;arr[key+'_nodes']=nodes;arr[key+'_weights']=weights;print(json.dumps({k:v for k,v in row.items() if k!='events'}),flush=True)
 out=dict(rows=rows,source_sha=sha(src),kernel_sha=sha(D/'event.cpp'),prior_sha=sha(V/'quad.cpp'),seconds=time.monotonic()-st,scope='8 ordered pairs full 32x129 edges; same-edge root events, GL2 on smooth intervals, endpoint binary128 reference; not complete shifted-cut/minimum event enumeration')
 np.savez_compressed(D/'EVENT.npz',**arr);(D/'EVENT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
