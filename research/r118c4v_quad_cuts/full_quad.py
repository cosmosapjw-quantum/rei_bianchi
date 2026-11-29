"""Binary128 sub-crossing finite differences on selected actual ray pairs, full grid."""
from pathlib import Path
import numpy as np,json,ctypes as ct,subprocess as sp,tempfile,os,time,hashlib,mpmath as mp
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';U=D.parent/'r118c4u_cut_groups';Q=D.parent/'r118c4r_stock_chain';ld=np.longdouble
os.environ.setdefault('OMP_NUM_THREADS','4')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(a,b):return norm(a-b)/max(norm(b),1e-300)
def main():
 src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];nr,nc=map(int,m[:2]);L=nr*nc
 z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];w0=z['w0'];AB=np.stack([a['A'],a['B']]);dAB=np.load(Q/'STOCK.npz')['dAB'].astype(ld);S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld)
 # Preserve stored 80-bit values exactly via round-trip decimal conversion.
 mp.mp.dps=70;mq=lambda x:mp.mpf(np.format_float_scientific(x,precision=24,unique=False))
 dd=list(map(mq,d));nn=[[mq(x) for x in r] for r in n];SS=[[mq(x) for x in r] for r in S];v=[sum(r[i]*SS[i][j]*r[j] for i in range(3) for j in range(3))/sum(x*x for x in r) for r in nn];cross=[]
 for i in range(nr):
  for j in range(i+1,nr):
   g=mp.log(dd[i]/dd[j]);s=v[i]-v[j]
   if g!=0 and abs(g)<mp.mpf('3e-16') and abs(s)>mp.mpf('1e-10'):cross.append(dict(i=i,j=j,gap=mp.nstr(g,35),slope=mp.nstr(s,35),linear_crossing=mp.nstr(-g/s,35)))
 eps=np.array(['1e-18'],dtype=ld);pairs0=[(i,j) for i in range(nr) for j in range(nr) if i!=j];pairs=np.array([i*nr+j for i,j in pairs0],dtype=np.int32);rows=[];arr={'eps':eps,'pairs':np.array(pairs0),'d':d,'n':n,'w0':w0}
 start=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='c4v_quad_') as tmp:
  so=Path(tmp)/'quad.so';cmd=['g++','-O3','-std=gnu++17','-fopenmp','-fPIC','-shared',str(D/'quad.cpp'),'-lquadmath','-o',str(so)];sp.run(cmd,check=True,timeout=120);lib=ct.CDLL(str(so));ptr=np.ctypeslib.ndpointer(dtype=ld,flags='C_CONTIGUOUS');ip=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS');sc=ct.c_longdouble
  lib.quad_run.argtypes=[ct.c_int,ct.c_int]+[ptr]*6+[sc]*4+[ct.c_int,ptr,ptr,ct.c_int,ptr,ptr]+[ptr]*3+[ct.c_int,ptr,ct.c_int,ip,ct.c_int,ptr];lib.quad_run.restype=ct.c_int
  for sg in [-1]:
   out=np.zeros((8+len(eps)*4)*L,dtype=ld);args=[nr,nc,a['e'],d,n.ravel(),w0,AB[0],AB[1],m[2],m[3],m[4],m[5],len(a['zh']),a['zh'],a['wh'],len(a['zl']),a['zl'],a['wl'],S.ravel(),dAB[0],dAB[1],sg,eps,len(eps),pairs,len(pairs),out];rc=lib.quad_run(*args);assert rc==0,rc
   A=out[:8*L].reshape(2,2,2,L);F=out[8*L:].reshape(len(eps),2,2,L);J=A[:,1].sum(0)
   row=dict(direction=sg,tests=[dict(eps=float(h),direct=rel(fd[0],A[0,1]),common=rel(fd[1],A[1,1]),total=rel(fd.sum(0),J)) for h,fd in zip(eps,F)],direct_norm=norm(A[0,1]),common_norm=norm(A[1,1]),total_norm=norm(J));rows.append(row);arr[f'{sg}_parts']=A;arr[f'{sg}_fd']=F;print(json.dumps(row),flush=True)
   np.savez_compressed(D/'FULL_PARTIAL.npz',**arr)
 out=dict(rows=rows,near_crossings=cross,source_sha=sha(src),prior_sha=sha(U/'CUTS.npz'),kernel_sha=sha(D/'quad.cpp'),seconds=time.monotonic()-start,scope='binary128 finite differences before rounding, actual represented C4U normalized geometry, all 992 distinct ordered ray pairs and full 32-ray edge and 129-cell projection; minus direction only, source-derived binary128 not original binary64 parity')
 np.savez_compressed(D/'FULL_QUAD.npz',**arr);(D/'FULL_QUAD.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
