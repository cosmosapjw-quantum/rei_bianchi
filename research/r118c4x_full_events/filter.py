"""VigilODE directed product enclosures on actual represented canonical edges."""
from pathlib import Path
import numpy as np,json,hashlib,ctypes as ct,functools,time
from fractions import Fraction
D=Path(__file__).resolve().parent;U=D.parent/'r118c4u_cut_groups';P=D.parent/'r118c4n_dg_jvp';R=Path.home()/'Downloads/htt_r109_original_rec/research/r118c4x_thomson_feedback';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cast(x):
 y=np.asarray(x,float);l=np.where(y.astype(ld)>x,np.nextafter(y,-np.inf),y);h=np.where(y.astype(ld)<x,np.nextafter(y,np.inf),y)
 assert np.all(l.astype(ld)<=x) and np.all(h.astype(ld)>=x)
 return np.ascontiguousarray(l),np.ascontiguousarray(h)
def main():
 z=np.load(U/'CUTS.npz');d=z['d_capture'];src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};e=a['e'];ix=np.array([(i,k) for i in range(len(d)) for k in range(len(e))],int);x=d[ix[:,0]];y=e[ix[:,1]]
 v=json.loads((R/'VIG_ID.json').read_text());f=Path(v['target'])/'release/libc4x_vig_probe.so';assert sha(f)==v['binary_sha'];lib=ct.CDLL(str(f));lib.probe_env.restype=ct.c_int;assert lib.probe_env()==0
 ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');lib.product_intervals.argtypes=[ptr]*4+[ct.c_size_t,ptr,ptr];lib.product_intervals.restype=ct.c_int
 lo=np.zeros(len(x));hi=lo.copy();rc=lib.product_intervals(*cast(x),*cast(y),len(x),lo,hi);assert rc==0
 exact=[Fraction(*a.as_integer_ratio())*Fraction(*b.as_integer_ratio()) for a,b in zip(x,y)];assert all(Fraction.from_float(l)<=r<=Fraction.from_float(h) for l,r,h in zip(lo,exact,hi))
 cnt=[0,0,0];wrong=0;st=time.monotonic()
 def cmp(i,j):
  nonlocal wrong
  cnt[0]+=1
  if hi[i]<lo[j]:r=-1
  elif hi[j]<lo[i]:r=1
  else:
   cnt[1]+=1;r=int(exact[i]>exact[j])-int(exact[i]<exact[j]);cnt[2]+=r==0
  wrong+=r!=(int(exact[i]>exact[j])-int(exact[i]<exact[j]));return r
 order=sorted(range(len(x)),key=functools.cmp_to_key(cmp));ref=sorted(range(len(x)),key=lambda i:exact[i]);assert order==ref and wrong==0
 old=json.loads((D.parent/'r118c4w_event_work/FILTER.json').read_text());out=dict(edges=len(x),comparisons=cnt[0],fallbacks=cnt[1],ties=cnt[2],wrong=wrong,exact_order=True,max_relative_interval_width=float(np.max((hi-lo)/hi)),prior_fallbacks=old['exact_fallbacks'],seconds=time.monotonic()-st,source_sha=sha(U/'CUTS.npz'),snapshot_sha=sha(src),vigilode_sha=sha(R/'VIG_ID.json'),scope='actual VigilODE FMA outward interval product with explicit longdouble-to-binary64 enclosure, exact represented rational fallback, canonical products only; shifted transcendental cuts excluded')
 np.savez_compressed(D/'FILTER.npz',edges=ix,lo=lo,hi=hi,order=np.array(order));(D/'FILTER.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
