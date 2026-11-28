"""Controlled moving-cut finite directional sensitivity of native DG collision."""
from pathlib import Path
import numpy as np, json, hashlib, ctypes as ct, subprocess, tempfile, os, time
os.environ.setdefault('OMP_NUM_THREADS','4')
D=Path(__file__).resolve().parent; P=D.parent/'r118c4n_dg_jvp'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(i):
 p=P/f'base_dg_{i}.txt'
 return {l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ') for l in p.read_text().splitlines()},sha(p)
def main():
 rows=[];arrays={};src=P/'original_dg_rhs.cpp';tm=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4o_dg_') as tmp:
  so=Path(tmp)/'dg.so';cmd=['g++','-O3','-std=c++17','-fopenmp','-fPIC','-shared',str(src),'-o',str(so)]
  subprocess.run(cmd,check=True);lib=ct.CDLL(str(so));fn=lib.dg_rhs;ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
  fn.restype=ct.c_int;fn.argtypes=[ct.c_int,ct.c_int]+[ptr]*7+[ct.c_double]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr,ptr,ptr,ptr]
  def eval(a,d,theta):
   m=a['meta'];nr,nc=map(int,m[:2]);o=np.zeros(nr*nc);v=o.copy();diag=np.zeros(6)
   args=[nr,nc,a['e'],d,*[a[k] for k in ['n','w','w0','A','B']],m[2],m[3],theta,m[5],len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],o,v,diag]
   rc=fn(*args);assert rc==0,(rc,diag)
   return np.stack([o,v]),diag
  for i in [0,22]:
   a,s=read(i);m=a['meta'];nr,nc=map(int,m[:2]);base,diag=eval(a,a['d'],m[4]);expected=np.stack([a['rhsN'],a['rhsV']]);gap=np.linalg.norm(base-expected)/max(np.linalg.norm(expected),1e-300);assert gap<1e-12,gap
   n=a['n'].reshape(nr,3);v=n[:,0]**2-n[:,1]**2;dc=np.tile((a['e'][:-1]+a['e'][1:])/2,nr);d=np.repeat(a['d'],nc);dv=d*np.repeat(v,nc)
   Q=lambda z:z[1]+dc*z[0];q0=Q(base);total=lambda x:float(np.sum(x,dtype=np.longdouble));norm1=lambda x:total(abs(x))
   arrays[f'base_{i}']=base
   row=dict(collision=i,source_sha=s,native_gap=float(gap),native_diag=diag.tolist(),geometry_direction_norm=float(np.linalg.norm(v)),tests=[])
   if i==22:
    for eps in [.001,.0003,.0001]:
     derivs={}
     for mode,geom,th in [('geometry',1,0),('theta',0,1),('joint',1,1)]:
      dp=a['d']*np.exp(eps*geom*v);dm=a['d']*np.exp(-eps*geom*v)
      rp,gp=eval(a,dp,m[4]*np.exp(eps*th));rm,gm=eval(a,dm,m[4]*np.exp(-eps*th));fd=(rp-rm)/(2*eps);derivs[mode]=fd
      term1=d*Q(fd);term2=geom*dv*q0;scale=max(norm1(term1)+norm1(term2),1e-300)
      wp=np.repeat(dp,nc)*Q(rp);wm=np.repeat(dm,nc)*Q(rm);denergy=(wp-wm)/(2*eps)
      pressure=np.einsum('i,ij,ik->jk',(term1+term2).reshape(nr,nc).sum(1),n,n)
      key=f'{mode}_{eps:g}';arrays[key]=fd
      row['tests'].append(dict(mode=mode,eps=eps,fd_norm=float(np.linalg.norm(fd)),number_relative=abs(total(fd[0]))/max(norm1(fd[0]),1e-300),energy_fixed_weight_relative=abs(total(term1))/scale,energy_product_rule_relative=abs(total(term1+term2))/scale,energy_reweighted_secant_relative=abs(total(denergy))/scale,product_rule_secant_gap=norm1(denergy-term1-term2)/scale,pressure_trace=float(np.trace(pressure)),diag_plus=gp.tolist(),diag_minus=gm.tolist()))
     row.setdefault('additivity',[]).append(dict(eps=eps,relative=float(np.linalg.norm(derivs['joint']-derivs['geometry']-derivs['theta'])/max(np.linalg.norm(derivs['joint']),1e-300))))
    row['convergence']={mode:[float(np.linalg.norm(arrays[f'{mode}_{x:g}']-arrays[f'{mode}_{y:g}'])/max(np.linalg.norm(arrays[f'{mode}_{y:g}']),1e-300)) for x,y in [(.001,.0003),(.0003,.0001)]] for mode in ['geometry','theta','joint']}
   rows.append(row);print(json.dumps(row),flush=True)
 np.savez_compressed(D/'MOVING_CUT.npz',**arrays)
 (D/'MOVING_CUT.json').write_text(json.dumps(dict(rows=rows,source_sha=sha(src),compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],seconds=time.monotonic()-tm,scope='Native moving partition recomputation, controlled log-d/log-theta directions at collision 22, fixed stock and ray directions/weights; finite directional secants only, not analytic JVP or owner chain.'),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
