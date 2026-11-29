"""Outward interval screening on represented captured ray path, no root merging.
Analytic Lipschitz movement of cuts and minimum branch, p in [-h,h].
mpmath.iv endpoint evaluation, binary64 directed conversion and order statistics."""
from pathlib import Path
import json,numpy as np,mpmath as mp,hashlib,time
D=Path(__file__).resolve().parent;P=D.parent/'r118c4n_dg_jvp';U=D.parent/'r118c4u_cut_groups'
mp.iv.dps=45;iv=mp.iv
def ivx(x):
 n,d=x.as_integer_ratio();return iv.mpf(int(n))/int(d)
def bounds(x):return np.nextafter(float(x.a),-np.inf),np.nextafter(float(x.b),np.inf)
def dn(x):return np.nextafter(x,-np.inf)
def up(x):return np.nextafter(x,np.inf)
def gap(lo,hi):return np.maximum(lo,-hi)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 st=time.monotonic();ld=np.longdouble;src=P/'base_dg_22.txt';a={l.split(' ',1)[0]:np.fromstring(l.split(' ',1)[1],sep=' ',dtype=ld) for l in src.read_text().splitlines()};m=a['meta'];z=np.load(U/'CUTS.npz');d=z['d_capture'];n=z['n'];S=np.array([[.6,.13,.07],[.13,-.4,.11],[.07,.11,-.2]],dtype=ld);h=iv.mpf('1e-10')
 # exact represented binary inputs, analytic path exp(p S), theta exp(.3p), Tr exp(.2p).
 sn=iv.sqrt(sum(ivx(x)**2 for x in S.flat));Leta=iv.mpf('.15')+4*sn
 de=np.array([bounds(iv.ln(ivx(x))) for x in d]);ee=np.array([bounds(iv.ln(ivx(x))) for x in a['e']]);nn=[]
 for r in n:
  rr=[ivx(x) for x in r];norm=iv.sqrt(sum(x*x for x in rr));nn.append([x/norm for x in rr])
 c0=dn(de[:,0,None]+ee[None,:,0]).ravel();c1=up(de[:,1,None]+ee[None,:,1]).ravel()
 lo,hi=map(ivx,m[2:4]);l0,l1=bounds(lo);u0,u1=bounds(hi);cutmove=bounds(sn*h)[1]
 L=dn(c0-cutmove);H=up(c1+cutmove);near_cap=0;capmin=np.inf;shiftmin=np.inf;minmin=np.inf;counts=0;refuse=0
 # distinct canonical-bin separation lower bound
 sep=float(np.min(dn(ee[1:,0]-ee[:-1,1])));drange=float(up(de[:,1].max()-de[:,0].min()))
 for i in range(len(n)):
  for j in range(len(n)):
   if i==j:continue
   # exact unit-chord norm gives positive eta, avoids cancellation in 1-mu.
   ch=iv.sqrt(sum((x-y)**2 for x,y in zip(nn[i],nn[j])))
   for gh in a['zh'][a['zh']>0]:
    eta0=ivx(gh)*iv.sqrt(2*ivx(m[4]))*ch;elo,ehi=bounds(eta0*iv.exp(iv.mpf([-1,1])*Leta*h))
    assert elo>0
    # difference between same canonical-bin cuts; all distinct bins separated.
    g0=dn(dn(dn(de[:,0,None]-de[None,:,1])-ehi)-2*cutmove);g1=up(up(up(de[:,1,None]-de[None,:,0])-elo)+2*cutmove)
    sg=min(float(np.min(gap(g0,g1))),float(dn(dn(dn(sep-drange)-ehi)-2*cutmove)));shiftmin=min(shiftmin,sg)
    # Four relevant cap boundaries c=lo,hi,lo+eta,hi-eta.
    gaps=[]
    for bl,bh in [(l0,l1),(u0,u1),(dn(l0+elo),up(l1+ehi)),(dn(u0-ehi),up(u1-elo))]:
     gaps.append(float(np.min(gap(dn(L-bh),up(H-bl)))))
    cg=min(gaps);capmin=min(capmin,cg)
    if cg<=0 or sg<=0:refuse+=1;continue
    # Membership stable, sort interval endpoints separately (order-stat enclosure).
    cL=np.r_[L,dn(L-ehi)];cH=np.r_[H,up(H-elo)];topL=dn(u0-ehi);topH=up(u1-elo)
    inside=(cL>l1)&(cH<topL);outside=(cH<l0)|(cL>topH);assert np.all(inside|outside)
    sl=np.sort(np.r_[l0,cL[inside],topL]);sh=np.sort(np.r_[l1,cH[inside],topH])
    # y*=log(3 eta Tr/expm1(eta)); derivative bound |dlog ratio|<=eta.
    star=iv.ln(3*eta0*ivx(m[5])/(iv.exp(eta0)-1));dy=bounds(h*(iv.mpf('.2')+iv.mpf(ehi)*Leta))[1];a0,a1=bounds(star);a0=dn(a0-dy);a1=up(a1+dy)
    for gl in a['zl']:
     wlo,whi=bounds((1+ivx(gl))/2)
     # interpolate ordered endpoint intervals using interval multiplication
     aL=dn(sl[:-1]);aH=up(sh[:-1]);bL=dn(sl[1:]);bH=up(sh[1:]);w0=dn(1-whi);w1=up(1-wlo)
     low=dn(dn(np.minimum(w0*aL,w1*aL))+dn(np.minimum(wlo*bL,whi*bL)))
     high=up(up(np.maximum(w0*aH,w1*aH))+up(np.maximum(wlo*bH,whi*bH)))
     mg=float(np.min(gap(dn(low-a1),up(high-a0))));minmin=min(minmin,mg)
     if mg<=0:near_cap+=1
    counts+=1
 out=dict(h=1e-10,pair_gh_checked=counts,topology_refused=refuse,min_refused=near_cap,shift_gap_lower=shiftmin,cap_gap_lower=capmin,minimum_gap_lower=minmin,source_sha=sha(src),cuts_sha=sha(U/'CUTS.npz'),seconds=time.monotonic()-st,scope='outward screen for captured represented input and analytic exp(p S) path only, same-edge events not eliminated, no general event completeness')
 assert counts>0 and refuse==near_cap==0 and min(shiftmin,capmin,minmin)>0
 (D/'FILTER.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
