"""Analytic directional derivative of discrete DG cut quadrature, compared to native C++."""
from pathlib import Path
import numpy as np,json,ctypes as ct,hashlib,subprocess as sp,tempfile,os,time
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp'
os.environ.setdefault('OMP_NUM_THREADS','4')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(a,b):return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-300))
def main():
 src=P/'original_dg_rhs.cpp';p=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ') for l in p.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);n=a['n'].reshape(nr,3);v=n[:,0]**2-n[:,1]**2+.003*np.arange(nr);dc=np.tile((a['e'][1:]+a['e'][:-1])/2,nr);Q=lambda z:z[1]+dc*z[0];total=lambda x:float(np.sum(x,dtype=np.longdouble));norm1=lambda x:total(abs(x))
 rows=[];arrays={};tm=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4p_dg_') as tmp:
  so=Path(tmp)/'dg.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(src),str(D/'dual.cpp'),'-o',str(so)];sp.run(cmd,check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
  types=[ct.c_int,ct.c_int]+[ptr]*7+[ct.c_double]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr];lib.dg_rhs.argtypes=types+[ptr,ptr,ptr];lib.dg_dual.argtypes=types+[ptr]*5+[ct.c_double];lib.dg_rhs.restype=lib.dg_dual.restype=ct.c_int
  def evaluate(d,theta,vd=None,vt=0.):
   out=np.zeros((2,nr*nc));dv=out.copy();args=[nr,nc,a['e'],d,*[a[k] for k in ['n','w','w0','A','B']],m[2],m[3],theta,m[5],len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],out[0],out[1]]
   if vd is None:rc=lib.dg_rhs(*args,np.zeros(6))
   else:rc=lib.dg_dual(*args,dv[0],dv[1],vd,vt)
   assert rc==0,(rc,theta);return out,dv
  expected=np.stack([a['rhsN'],a['rhsV']]);base,_=evaluate(a['d'],m[4]);basegap=rel(base,expected);assert basegap<1e-12
  for label,offset,vd,vt in [('base_theta',0.,np.zeros(nr),1.),('shifted_geometry',.0002,v,0.),('shifted_joint',.0002,v,1.)]:
   d=a['d']*np.exp(offset*v);theta=m[4];r,dr=evaluate(d,theta,vd,vt);ref,_=evaluate(d,theta);primal=rel(r,ref)
   weight=np.repeat(d,nc);dw=weight*np.repeat(vd,nc);part=weight*Q(dr);mov=dw*Q(r);den=max(norm1(part)+norm1(mov),1e-300)
   tests=[]
   for eps in ([.001,.0003,.0001] if label=='base_theta' else [1e-5,3e-6,1e-6]):
    rp,_=evaluate(d*np.exp(eps*vd),theta*np.exp(eps*vt));rm,_=evaluate(d*np.exp(-eps*vd),theta*np.exp(-eps*vt));fd=(rp-rm)/(2*eps)
    tests.append(dict(eps=eps,native_relative=rel(fd,dr),native_fd_norm=float(np.linalg.norm(fd))))
    arrays[f'{label}_fd_{eps:g}']=fd
   row=dict(case=label,offset=offset,primal_relative=primal,derivative_norm=float(np.linalg.norm(dr)),number_relative=abs(total(dr[0]))/max(norm1(dr[0]),1e-300),energy_fixed_weight=abs(total(part))/den,energy_product_rule=abs(total(part+mov))/den,tests=tests)
   rows.append(row);arrays[label+'_primal']=r;arrays[label+'_jvp']=dr;print(json.dumps(row),flush=True)
 np.savez_compressed(D/'DUAL.npz',**arrays);(D/'DUAL.json').write_text(json.dumps(dict(rows=rows,native_base_gap=basegap,source_sha=sha(src),snapshot_sha=sha(p),dual_sha=sha(D/'dual.cpp'),seconds=time.monotonic()-tm,command=cmd,scope='analytic forward derivative of represented discrete quadrature; log d and log theta, fixed directions/weights/stock; shifted geometry to separate cuts; not full owner'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
