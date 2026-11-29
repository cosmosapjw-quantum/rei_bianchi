"""Actual DG stock, physical cap and coframe pressure source JVP."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';Q=D.parent/'r118c4r_stock_chain';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
def expm(S,p):
 X=p*S;Z=np.eye(3,dtype=ld);v=Z.copy()
 for k in range(1,18):v=v@X/k;Z+=v
 return Z
def main():
 src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n=a['n'].reshape(nr,3);d=a['d'];w0=a['w0'];x=n*d[:,None];cc=(a['e'][1:]+a['e'][:-1])/2;fac=m[7]*ld('8.617333262145e-5')*ld('2.7255')/m[8];Z=np.stack([a['N']+a['dN'],a['V']+a['dV']]);dZ=np.load(Q/'STOCK.npz')['dZ'].astype(ld)
 # Source stores signed distortion stock, not full Planck field.
 def value(x,Z):
  d=np.sqrt(np.sum(x*x,axis=1));n=x/d[:,None];U=fac*d*(Z[1]+np.tile(cc,nr)*Z[0]).reshape(nr,nc).sum(1);N=m[7]*Z[0].sum();return np.r_[U.sum(),np.einsum('i,ij,ik->jk',U,n,n).ravel(),N],U,n,d
 def jvp(x,Z,S,dZ):
  y,U,n,d=value(x,Z);v=np.sum((n@S.T)*n,axis=1);dn=n@S.T-v[:,None]*n;dU=U*v+fac*d*(dZ[1]+np.tile(cc,nr)*dZ[0]).reshape(nr,nc).sum(1);P=np.einsum('i,ij,ik->jk',dU,n,n)+np.einsum('i,ij,ik->jk',U,dn,n)+np.einsum('i,ij,ik->jk',U,n,dn);return np.r_[dU.sum(),P.ravel(),m[7]*dZ[0].sum()]
 S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld);rows=[];arr={'Z':Z,'dZ':dZ,'x':x,'S':S}
 y=value(x,Z)[0];nh0=np.genfromtxt(P/'base_external.csv',names=True,delimiter=',');nh=ld(nh0['nh_m3'][0])*(ld(nh0['a'][0])/m[8])**3;rho0=3*ld('299792458')**2*ld('2.1842852410855023e-18')**2/(8*ld(np.pi)*ld('6.67430e-11'));unit=nh*ld('1.602176634e-19')/rho0
 for label,T,dz in [('geometry',S,np.zeros_like(Z)),('stock',S*0,dZ),('joint',S,dZ)]:
  J=jvp(x,Z,T,dz);tests=[]
  for ep0 in ['1e-3','1e-4','1e-5']:
   ep=ld(ep0);p=value(x@expm(T,ep).T,Z+ep*dz)[0];q=value(x@expm(T,-ep).T,Z-ep*dz)[0];fd=(p-q)/(2*ep);tests.append(dict(eps=float(ep),relative=rel(fd,J),pressure=rel(fd[1:10],J[1:10])));arr[label+'_fd_'+ep0]=fd
  th=ld('.73');c=np.cos(th);s=np.sin(th);R=np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype=ld);Jr=jvp(x@R.T,Z,R@T@R.T,dz);ref=R@J[1:10].reshape(3,3)@R.T;row=dict(case=label,energy_per_H=float(J[0]),pressure_norm_per_H=norm(J[1:10]),critical_density_pressure_norm=norm(J[1:10])*float(unit),number_per_H=float(J[-1]),trace_relative=float(abs(np.trace(J[1:10].reshape(3,3))-J[0])/max(norm(J[1:10]),1e-300)),covariance=rel(Jr[1:10].reshape(3,3),ref),tests=tests);assert row['trace_relative']<1e-12 and row['covariance']<1e-12 and min(t['relative'] for t in tests)<1e-6;rows.append(row);arr[label+'_J']=J;arr[label+'_rotated']=Jr;print(json.dumps(row),flush=True)
 arr['base']=y;out=dict(rows=rows,cap=float(m[7]),a=float(m[8]),critical_density_unit=float(unit),source_sha=sha(src),stock_sha=sha(Q/'STOCK.npz'),scope='actual signed DG stock moment source in eV/H and rho_crit units, geometry/stock local JVP; not full chemistry or all external components')
 np.savez_compressed(D/'STRESS.npz',**arr);(D/'STRESS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
