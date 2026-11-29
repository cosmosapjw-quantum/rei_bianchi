"""Exact canonical edge ordering with binary64 filter and exact rational fallback."""
from pathlib import Path
import numpy as np,json,hashlib,math,time,functools
from fractions import Fraction
D=Path(__file__).resolve().parent;U=D.parent/'r118c4u_cut_groups';P=D.parent/'r118c4n_dg_jvp';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};e=a['e'];x=np.array([(i,k) for i in range(len(d)) for k in range(len(e))],int);ee=[Fraction(*v.as_integer_ratio()) for v in e];dd=[Fraction(*v.as_integer_ratio()) for v in d];exact=[dd[i]*ee[k] for i,k in x];p=np.array([float(d[i])*float(e[k]) for i,k in x]);u=2**-53;cnt=[0,0,0];falses=0;st=time.monotonic()
 # Inputs normal, no underflow/overflow in actual range. Two rounding conversions plus one product.
 assert np.all(np.isfinite(p)) and p.min()>np.finfo(float).tiny*16
 def cmp(i,j):
  nonlocal falses
  cnt[0]+=1;a,b=p[i],p[j];gap=a-b
  # conservative 8u sum; accounts for input rounding, multiplication and subtraction.
  if abs(gap)>8*u*(abs(a)+abs(b)):
   r=int(gap>0)-int(gap<0)
   if r!=(int(exact[i]>exact[j])-int(exact[i]<exact[j])):falses+=1
   return r
  cnt[1]+=1;r=int(exact[i]>exact[j])-int(exact[i]<exact[j]);cnt[2]+=int(r==0);return r
 o=sorted(range(len(p)),key=functools.cmp_to_key(cmp));ref=sorted(range(len(p)),key=lambda i:exact[i]);assert o==ref and falses==0
 # Naive rounded sorting loses nonzero order inside ties; count adjacent exact distinct boundaries unresolved by binary64.
 ties=0;reversed0=0
 for i,j in zip(ref,ref[1:]):
  if exact[i]!=exact[j] and p[i]==p[j]:ties+=1
  if p[i]>p[j]:reversed0+=1
 out=dict(edges=len(p),comparisons=cnt[0],exact_fallbacks=cnt[1],exact_ties=cnt[2],fast_wrong=falses,order_identity=o==ref,naive_false_tie_adjacent=ties,naive_reversed_adjacent=reversed0,seconds=time.monotonic()-st,source_sha=sha(U/'CUTS.npz'),scope='canonical mapped edge products for represented long-double inputs, normal range. Exact rational order; shifted eta/cap cuts and transcendental minimum branches not covered.')
 np.savez_compressed(D/'FILTER.npz',edge=x,rounded=p,order=np.array(o),exact_order=np.array(ref));(D/'FILTER.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
