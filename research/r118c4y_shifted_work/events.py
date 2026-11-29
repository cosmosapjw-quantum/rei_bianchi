"""Selected-pair shifted-edge/cap/min event probes on native captured DG data.
Numerical root screening only; no claim of certified transcendental completeness."""
from pathlib import Path
import numpy as np,json,ctypes as ct,subprocess as sp,tempfile,os,time,hashlib,mpmath as mp
from scipy.optimize import brentq
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';U=D.parent/'r118c4u_cut_groups';Q=D.parent/'r118c4r_stock_chain';X=D.parent/'r118c4x_full_events';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(a,b):return float(np.sqrt(np.sum((a-b)**2,dtype=ld))/max(np.sqrt(np.sum(b*b,dtype=ld)),1e-300))
def main():
 st=time.monotonic();src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);L=nr*nc
 z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];w0=z['w0'];AB=np.stack([a['A'],a['B']]);dAB=np.load(Q/'STOCK.npz')['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld)
 e=np.log(a['e']);zh=a['zh'][a['zh']>0];zl=a['zl'];th=m[4];tr=m[5];lo,hi=m[2:4];pair=(0,1)
 sn=np.linalg.norm(S.astype(float),2);n0=n/np.sqrt(np.sum(n*n,axis=1))[:,None];v0=np.einsum('ni,ij,nj->n',n0,S,n0)
 def geom(p):
  F=np.eye(3,dtype=ld);V=F.copy()
  for k in range(1,17):V=(V@S)*ld(p)/k;F+=V
  nn=n@F.T;r=np.sqrt(np.sum(nn*nn,axis=1));nn/=r[:,None];return np.log(d*r/np.sqrt(np.sum(n*n,axis=1))),nn
 def eta(p,nn,i,j):return zh*np.sqrt(4*th*np.exp(ld('.3')*p)*max(ld(0),1-nn[i]@nn[j]))
 # All-pair screen on prior tiny path. Distinct canonical bins have gaps much larger than eta.
 l0,nn=geom(0);canonical_gap=float(np.min(np.diff(e)));hsmall=ld('1e-10');shift_min=1.;cap_min=1.;min_min=1.;shift_candidates=0;cap_candidates=0;min_candidates=0
 allcuts=np.r_[lo,np.sort((e[None,:]+l0[:,None]).ravel()),hi];allcuts=allcuts[(allcuts>=lo)&(allcuts<=hi)]
 for i in range(nr):
  for j in range(nr):
   if i==j:continue
   for et in eta(0,nn,i,j):
    if et==0:continue
    g=abs(l0[:,None]-l0[None,:]-et);bound=hsmall*(2*sn+et*(.15+4*sn))
    shift_min=min(shift_min,float(g.min()));shift_candidates+=int(np.count_nonzero(g<=bound))
    cap=np.min(abs(np.r_[allcuts[1:-1]-lo,allcuts[1:-1]-hi,allcuts[1:-1]-lo-et,allcuts[1:-1]-hi+et]));cap_min=min(cap_min,float(cap));cap_candidates+=int(cap<=bound)
    cc=np.sort(np.r_[allcuts,allcuts-et,lo,hi-et]);cc=cc[(cc>=lo)&(cc<=hi-et)];ys=(cc[:-1,None]*(1-zl)+cc[1:,None]*(1+zl))/2
    star=np.log(3*et*tr/np.expm1(et));gmin=float(np.min(abs(ys-star)));min_min=min(min_min,gmin);min_candidates+=int(gmin<=hsmall*(2*sn+1))
 screen=dict(pairs=nr*(nr-1),h=float(hsmall),minimum_shift_gap=shift_min,minimum_cap_gap=cap_min,minimum_min_gap=min_min,shift_candidates=shift_candidates,cap_candidates=cap_candidates,min_candidates=min_candidates,canonical_gap=canonical_gap,scope='numerical screening, derivative magnitude screen; exact cap coincidences excluded from interior cap list')
 h=float(1.25*eta(0,nn,*pair)[0]/(v0.max()-v0.min()));assert h<.002 and canonical_gap>4*sn*h+4*float(eta(0,nn,*pair)[-1])+float(np.ptp(l0))
 mp.mp.dps=55;mq=lambda x:mp.mpf(np.format_float_scientific(ld(x),precision=24,unique=False));nm=[mp.matrix([mq(x) for x in row]) for row in n];sm=mp.matrix([[mq(x) for x in row] for row in S]);dm=[mq(x) for x in d];em=[mp.log(mq(x)) for x in a['e']]
 def geommp(p):
  F=mp.eye(3);V=F.copy()
  for k in range(1,17):V=V*sm*p/k;F+=V
  vv=[F@x for x in nm];rr=[mp.sqrt((x.T*x)[0]) for x in vv];nn=[x/r for x,r in zip(vv,rr)];ll=[mp.log(di*r/mp.sqrt((x.T*x)[0])) for di,r,x in zip(dm,rr,nm)];et=[mq(t)*mp.sqrt(4*mq(th)*mp.exp(mp.mpf('.3')*p)*(1-(nn[pair[0]].T*nn[pair[1]])[0])) for t in zh]
  return ll,et
 lm0,etm0=geommp(mp.mpf(0));lm1,etm1=geommp(mp.mpf(h))
 # Root function uses fixed captured binary128 path (16-term matrix exponential).
 def isolate(f,l,r,fl,fr):
  if fl==0:return l
  if fr==0:return r
  assert fl*fr<0
  try:
   x=mp.findroot(f,(l,r),solver='secant',tol=mp.mpf('1e-45'),verify=False)
   if l<=x<=r and abs(f(x))<mp.mpf('1e-35'):return x
  except Exception:pass
  for _ in range(130):
   t=(l+r)/2;ft=f(t)
   if fl*ft>0:l=t;fl=ft
   else:r=t
  return (l+r)/2
 def topology(lcap,hcap):
  events=[];roots=[]
  # Same canonical index, unshifted and shifted families. Both sign directions of shifted equality.
  for k in [-1]+list(range(len(zh))):
   for i in range(nr):
    for j in range(i+1 if k<0 else 0,nr):
     if i==j:continue
     g0=lm0[i]-lm0[j]-(etm0[k] if k>=0 else 0);g1=lm1[i]-lm1[j]-(etm1[k] if k>=0 else 0)
     if g0*g1>=0:continue
     def f(t):
      l,et=geommp(t);return l[i]-l[j]-(et[k] if k>=0 else 0)
     r=isolate(f,mp.mpf(0),mp.mpf(h),g0,g1);roots.append(r);events.append(dict(kind='same' if k<0 else 'shift',i=i,j=j,z=k,t=mp.nstr(r,42),residual=mp.nstr(abs(f(r)),8)))
  # Canonical/shifted cuts hitting either cap. Include global cap membership and pair shifted membership.
  for k in [-1]+list(range(len(zh))):
   for sgn,cap in [(0,lcap),(0,hcap)] if k<0 else [(1,lcap),(-1,hcap)]:
    for i in range(nr):
     for j in range(nc+1):
      g0=em[j]+lm0[i]-mq(cap)-sgn*(etm0[k] if k>=0 else 0);g1=em[j]+lm1[i]-mq(cap)-sgn*(etm1[k] if k>=0 else 0)
      if g0*g1>=0:continue
      def f(t):
       l,et=geommp(t);return em[j]+l[i]-mq(cap)-sgn*(et[k] if k>=0 else 0)
      r=isolate(f,mp.mpf(0),mp.mpf(h),g0,g1);roots.append(r);events.append(dict(kind='cap',i=i,j=j,z=k,side=sgn,t=mp.nstr(r,42),residual=mp.nstr(abs(f(r)),8)))
  return events,roots
 def cuts(p,k,lcap,hcap):
  l,nn=geom(p);et=eta(p,nn,*pair)[k];c=(l[:,None]+e).ravel();idx=np.where((c>lcap)&(c<hcap))[0];c=c[idx]
  vv=np.r_[lcap,hcap-et,c,c-et];ii=np.r_[-1,-2,idx,idx+nr*(nc+1)];ok=(vv>=lcap)&(vv<=hcap-et);o=np.argsort(vv[ok],kind='stable');return vv[ok][o],ii[ok][o]
 def vals(p,k,ids,lcap,hcap):
  l,nn=geom(p);et=eta(p,nn,*pair)[k];j=ids%(nr*(nc+1));c=l[j//(nc+1)]+e[j%(nc+1)]-et*(ids>=nr*(nc+1));return np.where(ids==-1,lcap,np.where(ids==-2,hcap-et,c))
 def star(p,k,Tr):
  l,nn=geom(p);et=eta(p,nn,*pair)[k];return np.log(3*et*Tr*np.exp(ld('.2')*p)/np.expm1(et))
 def partition(roots):
  z=[mp.mpf(0)]
  for r in sorted(roots):
   if r-z[-1]>mp.mpf('1e-30') and r<mp.mpf(h):z.append(r)
  return z+[mp.mpf(h)]
 def min_events(cuts0,lcap,hcap,Tr):
  roots=[];events=[]
  for x,y in zip(cuts0,cuts0[1:]):
   l,r=ld(str(x)),ld(str(y));mid=(l+r)/2
   if r-l<1e-17:continue
   for k in range(len(zh)):
    c,ids=cuts(mid,k,lcap,hcap);vl=vals(l,k,ids,lcap,hcap);vr=vals(r,k,ids,lcap,hcap)
    gl=(vl[:-1,None]*(1-zl)+vl[1:,None]*(1+zl))/2-star(l,k,Tr);gr=(vr[:-1,None]*(1-zl)+vr[1:,None]*(1+zl))/2-star(r,k,Tr)
    for a0,b0 in np.argwhere(gl*gr<0):
     ii=ids[a0:a0+2].copy();zz=zl[b0]
     def f(t):
      a1,b1=vals(ld(t),k,ii,lcap,hcap);return float((a1*(1-zz)+b1*(1+zz))/2-star(ld(t),k,Tr))
     l1,r1=float(l),float(r)
     if f(l1)*f(r1)>=0:continue
     t=brentq(f,l1,r1,xtol=1e-19,rtol=1e-14);roots.append(mp.mpf(t));events.append(dict(kind='min',z=k,ids=ii.tolist(),gl=int(b0),t=repr(t),residual=abs(f(t))))
  return events,roots
 # Controlled cap and Tr switch: choose an interior cut and actual nearest GL node at p=.43h.
 pm=ld('.43')*h;lc=geom(pm)[0][3]+e[2];cv,_=cuts(pm,0,lc,hi);ys=(cv[:-1,None]*(1-zl)+cv[1:,None]*(1+zl))/2;yt=ys.flat[np.argmin(abs(ys-star(pm,0,tr)))];Trc=tr*np.exp(yt-star(pm,0,tr))
 print('screen',json.dumps(screen),'h',h,'pair',pair,'controlled',float(lc),float(Trc),flush=True)
 rows=[];out={};ker=X/'event_full.cpp'
 with tempfile.TemporaryDirectory(prefix='c4y_events_') as tmp:
  so=Path(tmp)/'event.so';sp.run(['g++','-O3','-std=gnu++17','-fopenmp','-fPIC','-shared',str(ker),'-lquadmath','-o',str(so)],check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');ip=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS');sc=ct.c_longdouble
  lib.event_run.argtypes=[ct.c_int,ct.c_int]+[ptr]*6+[sc]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr]+[ptr]*3+[ct.c_int,ptr,ct.c_int,ip,ct.c_int,ptr,ptr,ct.c_int,ptr];lib.event_run.restype=ct.c_int
  for name,lcap,hcap,Tr in [('actual',lo,hi,tr),('controlled',lc,hi,Trc)]:
   events,rr=topology(lcap,hcap);cc=partition(rr);me,mr=min_events(cc,lcap,hcap,Tr);events+=me;cc=partition(rr+mr);print(name,'event counts',{k:sum(v['kind']==k for v in events) for k in ['same','shift','cap','min']},'segments',len(cc)-1,flush=True)
   for mode,cuts0,order in [('unsegmented',[mp.mpf(0),mp.mpf(h)],4),('same_only',partition([mp.mpf(v['t']) for v in events if v['kind']=='same']),2),('all_mid',cc,1),('all_gauss',cc,2)]:
    gl,gw=np.polynomial.legendre.leggauss(order);nodes=[];weights=[]
    for x,y in zip(cuts0,cuts0[1:]):
     for g,w in zip(gl,gw):nodes.append((x+y)/2+mp.mpf(float(g))*(y-x)/2);weights.append(mp.mpf(float(w))*(y-x)/(2*mp.mpf(h)))
    nodes=np.array([str(v) for v in nodes],dtype=ld);weights=np.array([str(v) for v in weights],dtype=ld);eps=np.array([h],dtype=ld);pairs=np.array([pair[0]*nr+pair[1]],np.int32);r0=np.zeros((16+4*len(nodes))*L,dtype=ld)
    args=[nr,nc,a['e'],d,n.ravel(),w0,AB[0],AB[1],lcap,hcap,th,Tr,len(a['zh']),a['zh'],a['wh'],len(zl),zl,a['wl'],S.ravel(),dAB[0],dAB[1],1,eps,1,pairs,1,nodes,weights,len(nodes),r0];rc=lib.event_run(*args);assert rc==0,(name,mode,rc)
    r0=r0.reshape(-1,2,2,L);fd,base,_,pred=r0[:4];row=dict(case=name,mode=mode,nodes=len(nodes),weight_sum=float(weights.sum()),direct=rel(pred[0],fd[0]),common=rel(pred[1],fd[1]),total=rel(pred.sum(0),fd.sum(0)),base_total=rel(base.sum(0),fd.sum(0)));rows.append(row);out[name+'_'+mode+'_out']=r0[:4];out[name+'_'+mode+'_nodes']=nodes;out[name+'_'+mode+'_weights']=weights;print(json.dumps(row),flush=True)
   out[name+'_events_json']=np.array(json.dumps(events));out[name+'_partitions']=np.array([str(v) for v in cc])
  # Original unmodified double DG kernel on raw captured native state, all pairs.
  so=Path(tmp)/'native.so';orig=P/'original_dg_rhs.cpp';sp.run(['g++','-O3','-std=gnu++17','-fopenmp','-fPIC','-shared',str(orig),'-o',str(so)],check=True,timeout=120);f=ct.CDLL(str(so)).dg_rhs;dp=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');f.argtypes=[ct.c_int,ct.c_int]+[dp]*7+[ct.c_double]*4+[ct.c_int,dp,dp,ct.c_int,dp,dp,dp,dp,dp];f.restype=ct.c_int
  b={k:np.array(v,float) for k,v in a.items()};N=np.zeros(L);V=np.zeros(L);diag=np.zeros(16);rc=f(nr,nc,*[b[k] for k in ['e','d','n','w','w0','A','B']],*map(float,m[2:6]),len(b['zh']),b['zh'],b['wh'],len(zl),b['zl'],b['wl'],N,V,diag);assert rc==0,rc
  parity=dict(N=rel(N,b['rhsN']),V=rel(V,b['rhsV']),original_sha=sha(orig));out['native_N']=N;out['native_V']=V;print('native_parity',parity,flush=True)
 np.savez_compressed(D/'EVENTS.npz',**out);(D/'EVENTS.json').write_text(json.dumps(dict(screen=screen,pair=pair,h=h,controlled_ymin=float(lc),controlled_Tr=float(Trc),rows=rows,parity=parity,source_sha=sha(src),kernel_sha=sha(ker),seconds=time.monotonic()-st,scope='one ordered pair actual geometry and controlled cap/Tr switch; all-pair tiny path numerical screen and original raw native parity; no certified general event completeness'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
