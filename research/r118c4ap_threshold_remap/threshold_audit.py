"""Source-bound remap-only experiment; uniform first-pair reconstruction is counterfactual."""
import numpy as np,math,json,hashlib,subprocess as sp,os,sys
from pathlib import Path
from numpy.polynomial.legendre import leggauss
D=Path(__file__).resolve().parent;H=Path.home();TMP=H/'r118c4ap_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def read(p):return np.genfromtxt(p,delimiter=',',names=True,dtype=None,encoding='utf-8')
def deposit(E,out,e,n):
 if n==0:return (0.,0.)
 if e<E[0]:return (n,n*e)
 assert e<=E[-1],(e,E[-1]);j=np.searchsorted(E,e,side='left')
 if E[j]==e or j==0:out[j]+=n
 else:
  w=(e-E[j-1])/(E[j]-E[j-1]);out[j-1]+=n*(1-w);out[j]+=n*w
 return (0.,0.)
def remap(E,N,R):
 n=N.copy();lost=np.zeros(2);work=0.
 for rr in R:
  v=np.zeros_like(n)
  for k,r in enumerate(rr):
   for e,z in zip(E,n[k]):
    lost+=deposit(E,v[k],e*r,z);work+=z*(e-e*r)
  n=v
 return n,lost,work
def uniform(E,n):
 m=math.fsum(n[:2])
 if m==0:return m,E[0],E[0]
 x=math.fsum(n[:2]*E[:2])/m;w=max(0.,min(x-E[0],E[1]-x));return m,x-w,x+w
def initialize(E,N,ref):
 # subdivide continuous first-pair interval and project each piece by exact mean.
 out=np.zeros((len(N),len(ref)));interval=[]
 for k,n in enumerate(N):
  m,l,u=uniform(E,n);interval.append([m,l,u])
  for en,z in zip(E[2:],n[2:]):assert deposit(ref,out[k],en,z)==(0.,0.)
  if m==0:continue
  if u==l:assert deposit(ref,out[k],l,m)==(0.,0.);continue
  for a,b in zip(ref[:-1],ref[1:]):
   lo=max(a,l);hi=min(b,u)
   if hi>lo:assert deposit(ref,out[k],(lo+hi)/2,m*(hi-lo)/(u-l))==(0.,0.)
 assert np.max(abs(out.sum(1)-N.sum(1)))<1e-13*np.max(N.sum(1))
 assert np.max(abs(out@ref-N@E))<1e-13*np.max(N@E)
 return out,np.array(interval)
def provider(binary,energies,name):
 v=np.unique(np.asarray(energies));p=D/(name+'_SIGMA_INPUT.txt');np.savetxt(p,v,fmt='%.17e')
 q=D/(name+'_SIGMA.csv')
 with q.open('w') as f:sp.run([str(binary),'sigma',str(p)],stdout=f,check=True,timeout=60)
 z=np.loadtxt(q,delimiter=',',ndmin=2);assert np.array_equal(z[:,0],v) and np.all(z[:,1]>=0)
 return {a:b for a,b in z}
def continuous(E,N,interval,R):
 # exact continuous first-pair and unchanged higher delta atoms under one characteristic.
 lost=np.zeros(2);work=0.;en=[];mass=[];gx,gw=leggauss(32)
 for k,r in enumerate(R):
  m,l,u=interval[k];work+=(1-r)*float(N[k]@E)
  if m:
   if u==l:
    z=l*r
    if z<E[0]:lost+=np.array([m,m*z])
    else:en.append(z);mass.append(m)
   else:
    t=np.clip(E[0]/r,l,u);dn=m*(t-l)/(u-l);de=r*m*(t*t-l*l)/(2*(u-l));lost+=np.array([dn,de])
    if t<u:
     en.extend(r*((t+u)/2+(u-t)*gx/2));mass.extend(m*(u-t)/(u-l)*gw/2)
  for x,n in zip(E[2:],N[k,2:]):
   z=x*r
   if z<E[0]:lost+=np.array([n,n*z])
   else:en.append(z);mass.append(n)
 return np.asarray(en),np.asarray(mass),lost,work
def main():
 b=TMP/'target/release/examples/c4ap_threshold';rows=[];raw={}
 for case in ['ZERO','PLUS']:
  s=read(D/f'{case}_STOCK.csv');nr=int(s['ray'].max())+1;ne=int(s['node'].max())+1;N=s['stock'].reshape(nr,ne);E=s['energy'].reshape(nr,ne)[0];sig=s['sigma'].reshape(nr,ne)[0];assert E[0]==13.6 and np.all(np.diff(E)>0)
  ratios=read(D/f'{case}_RATIOS.csv');native=read(D/f'{case}_NATIVE.csv');ns=read(D/f'{case}_NATIVE_STOCK.csv');assert np.all(N>=0)
  grids={n:np.r_[np.linspace(E[0],E[1],n+1),E[2:]] for n in [1,2,4,8,32,128]}
  init={};iv=None
  for n,grid in grids.items():init[n],iv=initialize(E,N,grid)
  allE=list(np.concatenate(list(grids.values())));refs={}
  for span in [1,64]:
   rr=ratios[(ratios['span']==span)&(ratios['split']==1)]['ratio'].reshape(1,nr)[0]
   en,mass,lost,work=continuous(E,N,iv,rr);allE.extend(en);refs[span]=(en,mass,lost,work)
  sigmap=provider(b,allE,case)
  assert np.allclose(np.array([sigmap[x] for x in E]),sig,rtol=1e-14,atol=0.)
  N0=float(N.sum());U0=float(np.sum(N*E));out=[]
  for span in [1,64]:
   en,mass,bl,bw=refs[span];assert abs(math.fsum(mass)+bl[0]-N0)<1e-12*N0;assert abs(math.fsum(en*mass)+bl[1]+bw-U0)<1e-12*U0
   refRate=float(np.dot(mass,[sigmap[v] for v in en]));q0=native[(native['span']==span)&(native['split']==1)][0];fac=2.99792458e10*q0['nH']*(1-q0['xHII'])
   for split in [1,2,4,8]:
    rs=ratios[(ratios['span']==span)&(ratios['split']==split)]['ratio'].reshape(split,nr)
    q=native[(native['span']==span)&(native['split']==split)][0];assert q['a_end']==q0['a_end']
    v,lo,work=remap(E,N,rs);x=ns[(ns['span']==span)&(ns['split']==split)]['stock'].reshape(nr,ne)
    assert np.max(abs(v-x))<2e-14*max(float(N.max()),1e-300)
    # Native ledger increment is a difference of large cumulative counters.
    # Match original per-node stock exactly; assess subtraction separately.
    assert np.array_equal(v,x)
    assert abs(lo[0]-q['boundary_number'])<5e-12*N0 and abs(lo[1]-q['boundary_energy'])<5e-12*U0 and abs(work-q['photon_work'])<5e-12*U0
    for lane,grid,start,ns0 in [('native',E,N,0)]+[('subcell',grids[k],init[k],k) for k in grids]:
     y,L,W=remap(grid,start,rs);num=float(y.sum());U=float(np.sum(y*grid));assert np.all(y>=0) and abs(num+L[0]-N0)<1e-12*N0 and abs(U+L[1]+W-U0)<1e-12*U0
     rate=float(np.sum(y*np.array([sigmap[a] for a in grid])))*fac
     out.append(dict(span=span,split=split,lane=lane,first_interval_subdivisions=ns0,boundary_N=float(L[0]),boundary_U=float(L[1]),photon_work=float(W),rate_per_H_s=rate,reference_boundary_N=float(bl[0]),reference_rate_per_H_s=refRate*fac,boundary_error_per_H=float(L[0]-bl[0]),rate_relative_to_continuous=float((rate-refRate*fac)/max(refRate*fac,1e-300)),number_balance=float(num+L[0]-N0),energy_balance=float(U+L[1]+W-U0),native_cumulative_subtraction_N=float(lo[0]-q['boundary_number']),native_cumulative_subtraction_U=float(lo[1]-q['boundary_energy'])))
   raw[case+f'_continuous_{span}_energy']=en;raw[case+f'_continuous_{span}_mass']=mass
  rows.append(dict(case=case,nr=nr,ne=ne,first_interval=E[:2].tolist(),initial_photons=N0,first_node_stock=float(N[:,0].sum()),first_pair_stock=float(N[:,:2].sum()),uniform_width_min=float(np.min(iv[:,2]-iv[:,1])),uniform_width_max=float(np.max(iv[:,2]-iv[:,1])),rows=out))
  raw[case+'_intervals']=iv
 np.savez_compressed(D/'THRESHOLD.npz',**raw);put(D/'THRESHOLD.json',dict(scope='actual checkpoint geometry-only remaps, native parity; counterfactual uniform first-pair number/energy closure and exact characteristic reference, independent time subdivision and first-interval refinement. No chemistry or continuum admission.',raw_sha=sha(D/'THRESHOLD.npz'),cases=rows))
if __name__=='__main__':main()
