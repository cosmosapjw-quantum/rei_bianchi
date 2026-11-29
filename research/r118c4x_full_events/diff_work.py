"""Stable differential geometry work on actual DG signed stock, source-owned STF pressure."""
from pathlib import Path
import numpy as np,json,hashlib,mpmath as mp
from scipy.linalg import expm
from numpy.polynomial.legendre import leggauss
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain';U=D.parent/'r118c4u_cut_groups';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def main():
 f=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in f.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);x=a['d'][:,None]*a['n'].reshape(nr,3);cc=(a['e'][1:]+a['e'][:-1])/2;Z=np.stack([a['N']+a['dN'],a['V']+a['dV']]);dZ=np.load(Q/'STOCK.npz')['dZ'].astype(ld);fac=m[7]*ld('8.617333262145e-5')*ld('2.7255')/m[8]
 h=np.genfromtxt(P/'base_history.csv',names=True,delimiter=',',dtype=ld);u=np.log(m[8]);b=np.array([np.interp(float(u),np.asarray(np.log(h['a']),float),np.asarray(h['S'+str(k)],float)) for k in range(5)],dtype=ld);r=ld(1)/np.sqrt(ld(2));t=ld(1)/np.sqrt(ld(6));S=np.array([[r*b[0]-t*b[1],r*b[2],r*b[3]],[r*b[2],-r*b[0]-t*b[1],r*b[4]],[r*b[3],r*b[4],2*t*b[1]]],dtype=ld);assert abs(np.trace(S))<1e-15
 E=lambda Z:fac*(Z[1]+np.tile(cc,nr)*Z[0]).reshape(nr,nc).sum(1)
 def dx(p,S):
  # exp(-p S)-I without cancelling the identity.
  A=-p*S;v=A.copy();D0=v.copy()
  for k in range(2,18):v=v@A/k;D0+=v
  return x@D0.T
 def stable(p,S,E0):
  dd=dx(p,S);v=x+dd;d0=np.sqrt(np.sum(x*x,axis=1));d1=np.sqrt(np.sum(v*v,axis=1));ddn=np.sum(dd*(2*x+dd),axis=1)/(d1+d0)
  return -np.sum(E0*(np.exp(-p)*ddn+np.expm1(-p)*d0),dtype=ld)
 def value(p,S,E0):
  v=x+dx(p,S);d=np.sqrt(np.sum(v*v,axis=1));n=v/d[:,None];U=E0*np.exp(-p)*d;return U.sum(),np.einsum('i,ij,ik->jk',U,n,n)
 mp.mp.dps=75;mq=lambda q:mp.mpf(np.format_float_scientific(q,precision=26,unique=False));xx=[mp.matrix([mq(v) for v in row]) for row in x]
 def ref(p,S,E0):
  A=mp.matrix([[mq(v) for v in row] for row in S]);pp=mq(p);F=mp.expm(-pp*A);return sum(mq(v)*(mp.sqrt((xx0.T*xx0)[0])-mp.exp(-pp)*mp.sqrt(((F*xx0).T*(F*xx0))[0])) for xx0,v in zip(xx,E0))
 rows=[];arr={'x':x,'S':S,'E':E(Z),'dE':E(dZ),'a':m[8]};gl,gw=leggauss(4)
 for case,E0 in [('stock',E(Z)),('stock_direction',E(dZ))]:
  U0,P0=value(ld(0),S,E0);rate=U0+np.sum(S*P0);assert abs(np.trace(P0)-U0)<1e-25
  for eps in ['5.95e-7','1e-10','1e-14','1e-18','1e-22']:
   p=ld(eps);sr=stable(p,S,E0);rr=ld(str(ref(p,S,E0)));na=U0-value(p,S,E0)[0];integ=ld(0)
   for xi,wi in zip(gl,gw):
    U1,P1=value(p*ld((xi+1)/2),S,E0);integ+=p*ld(wi/2)*(U1+np.sum(S*P1))
   row=dict(case=case,eps=float(p),stable=float(sr),reference=float(rr),raw=float(na),stable_relative=float(abs(sr-rr)/max(abs(rr),ld('1e-300'))),raw_relative=float(abs(na-rr)/max(abs(rr),ld('1e-300'))),pressure_integral_relative=float(abs(integ-rr)/max(abs(rr),ld('1e-300'))),instantaneous_relative=float(abs(p*rate-rr)/max(abs(rr),ld('1e-300'))));rows.append(row);assert row['stable_relative']<1e-12 and row['pressure_integral_relative']<1e-12;print(json.dumps(row),flush=True)
 out=dict(rows=rows,source_sha=sha(f),stock_sha=sha(Q/'STOCK.npz'),geometry_sha=sha(P/'base_history.csv'),scope='actual signed stock under controlled fixed-stock expansion and actual interpolated shear, physical eV/H work; pressure contraction with BASS convention, not actual evolving source/chemistry work')
 (D/'DIFF_WORK.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'DIFF_WORK.npz',**arr)
if __name__=='__main__':main()
