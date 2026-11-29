"""Independent MP80 primal source secants for unresolved tiny HeIII directions.
Fixed captured native states, full provider and full spectral sequence.
"""
from pathlib import Path
import numpy as np,mpmath as m,json,hashlib,math
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ag_spectral_jvp';m.mp.dps=80
def mf(x):return m.mpf(float(x))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 z=np.load(D/'CHAIN.npz');g=[]
 for line in (Y/'gauntff.dat').read_text().splitlines():
  a=line.split('#')[0].split()
  if len(a)==81:g.append(list(map(lambda x:mf(float(x)),a)))
  if len(g)==146:break
 assert len(g)==146
 C=mf(13.605693122994);kb=mf(8.617333262145e-5);tw=mf(.2);ln10=m.log(10);f15=15/m.pi**4;EV=mf(1.602176634e-12);KB=mf(1.380649e-16)
 def gaunt(g2,u):
  a=(m.log(g2)/ln10+6)/tw;b=(m.log(u)/ln10+16)/tw;assert 0<=a<=80 and 0<=b<=145
  i=min(int(a),79);j=min(int(b),144);a-=i;b-=j
  return (1-b)*((1-a)*g[j][i]+a*g[j][i+1])+b*((1-a)*g[j+1][i]+a*g[j+1][i+1])
 l0=math.log(1e-10);dl0=(math.log(60)-l0)/2048;q=[mf(math.exp(l0+dl0*i)) for i in range(2049)];ww=[1 if i in [0,2048] else 2 if i%2==0 else 4 for i in range(2049)]
 rows=[]
 # Independent low-temperature literal provider. Assert actual branch hypotheses.
 def material(U,nh,nhe,dt):
  x,y,z,w=U;ne=nh*x+nhe*(y+2*z);ion=nh*x+nhe*y+4*nhe*z;t=2*nh*w*EV/(3*KB*(nh+nhe+ne));te=t/mf(11605.);assert 1<t<100 and te<mf(.8)
  absorber=[nh*(1-x),nhe*(1-y-z),nhe*y];ions=[nh*x,nhe*y,nhe*z]
  ci=[ne*a*mf(1e-20) for a in absorber];rrhe=mf(3.92e-13)/te**mf(.6353);rr=[rrhe,rrhe,mf(3.36e-10)/m.sqrt(t)/(t/mf(1e3))**mf(.2)/(1+(t/mf(1e6))**mf(.7))];re=[ne*a*b for a,b in zip(ions,rr)]
  net=[a-b for a,b in zip(ci,re)];chem=[dt*net[0]/nh,dt*(net[1]-net[2])/nhe,dt*net[2]/nhe]
  la=mf(2*157807.)/t;rh=mf(1.778e-29)*t*la**mf(1.965)/(1+(la/mf(.541))**mf(.502))**mf(2.697)
  la=mf(2*285335.)/t;rh1=mf(3e-14)*mf(1.3806504e-16)*t*la**mf(.654)
  la=mf(2*631515.)/t;rh2=mf(8.)*mf(1.778e-29)*t*la**mf(1.965)/(1+(la/mf(.541))**mf(.502))**mf(2.697)
  cap=m.exp(-mf(69.07755278982137));den=1+m.sqrt(t/mf(1e5));ce=[mf(7.5e-19)*cap/den,mf(9.1e-27)*cap*t**mf(-.1687)/den,mf(5.54e-17)*cap*t**mf(-.3970)/den]
  K=(m.fsum(a*mf(b)*EV for a,b in zip(ci,[13.598434599702,24.587389011,54.41776]))+ne*m.fsum(a*b for a,b in zip(ions,[rh,rh1,rh2]))+ne*absorber[0]*ce[0]+ne*ne*ions[1]*ce[1]+ne*ions[1]*ce[2])*dt/(nh*EV)
  ff=mf(1.43e-27)*m.sqrt(t)*(mf(1.1)+mf(.34)*m.exp(-(mf(5.5)-m.log10(t))**2/3));B=ne*ion*ff*dt/(nh*EV);frac=4*nhe*z/ion
  clock=kb*t/mf(510998.9499961642)*mf(299792458.)*mf(6.6524587051e-29)*ne*mf(1e6)*dt
  return t,frac,B,clock,K,chem
 for id in [44,131]:
  nh,nhe,dt,a,*U=[mf(v) for v in z[f'{id}_meta']];x,d0,cov=[list(map(mf,q)) for q in z[f'{id}_nodes'].T];base=z[f'{id}_native_base'];tc=mf(base[1]);bb=mf(base[4]);dl=mf(float(np.log(float(x[1]/x[0]))));v=[m.mpf(0),m.mpf(0),U[2]*(1-U[1]-U[2]),m.mpf(0)]
  # Exact represented dl is in native grid header, not recomputed ratio.
  for line in (D/'capture_NATIVE.log').open():
   aa=line.strip().split(',')
   if aa[0]=='C4AH_GRID' and int(aa[1])==id:dl=mf(float(aa[2]));break
  fp=[1/m.expm1(q) for q in x];ci=[q**3*dl for q in x];phase=[bb*f15*q**4*dl for q in x]
  def run(ep):
   tt,ff,B,clock,K,chem=material([u+ep*d for u,d in zip(U,v)],nh,nhe,dt);d=d0.copy();theta=tt/tc
   def sweep(par,delta):
    E=[]
    for i in range(par,len(x)-1,2):
     j=i+1;xi=x[i];xj=x[j];dx=xj-xi;u=d[i];v=d[j];fi=fp[i]+u;fj=fp[j]+v;assert fi>=0 and fj>=0
     dd=dx/theta;q=m.exp(-dd);b=-m.expm1(-dd);g=(xi*xj)**2*dd/(dx*b);j0=-g*fp[i]*(1+fp[j])*m.exp(-dx)*m.expm1(dx*(1-1/theta));extra=g*b*cov[i]
     flux=extra+j0+g*((1+b*fp[i])*v+(-q+b*fp[j])*u+b*u*v);mass=ci[i]*fi+ci[j]*fj;aa=g*b/(ci[i]*ci[j]);bc=g*(-(1+b*fi)/ci[j]+(-q+b*fj)/ci[i]);bt=g*(-1/ci[j]-q/ci[i]+b*mass/(ci[i]*ci[j]));cc=g*mass/ci[j]
     disc=m.sqrt(bt*bt+4*aa*cc+4*aa*extra);z0=-m.expm1(-disc*delta);den=disc*(2-z0)-bc*z0;tr=2*flux*z0/den;assert -ci[i]*fi<=tr<=ci[j]*fj
     d[i]+=tr/ci[i];d[j]-=tr/ci[j];E.append(-bb*f15*dx*tr)
    return m.fsum(E)
   def comp():return sweep(0,clock/4)+sweep(1,clock/2)+sweep(0,clock/4)
   E1=comp();g2=C/(kb*tt);mix=lambda q:(1-ff)*gaunt(g2,q)+ff*gaunt(4*g2,q)
   gn=m.fsum(w*q*m.exp(-q)*mix(q) for w,q in zip(ww,q))*mf(dl0)/3;E=[]
   for i,xi in enumerate(x):
    u=tc/tt*xi;g=mix(u);amp=B/gn*u*g*dl;tau=amp*(-m.expm1(-u))/phase[i];delta=(1/m.expm1(u)-fp[i]-d[i])*(-m.expm1(-tau));d[i]+=delta;E.append(phase[i]*delta)
   E2=m.fsum(E);E3=comp();return chem+[-K-E1-E2-E3]
  der=z[f'{id}_2_derivative'][13:17]
  for ep in [m.mpf('1e-3'),m.mpf('1e-5')]:
   low=run(-ep);high=run(ep);ref=[(b-a)/(2*ep) for a,b in zip(low,high)];err=[float(abs(mf(d)-v)/max(abs(v),m.mpf('1e-80'))) for d,v in zip(der,ref)]
   row=dict(id=id,epsilon=float(ep),mp_source_derivative=list(map(float,ref)),analytic_source_derivative=der.tolist(),relative=err);rows.append(row);print(json.dumps(row),flush=True)
 out=dict(rows=rows,all_pass=all(max(r['relative'])<1e-8 for r in rows),chain_sha=sha(D/'CHAIN.npz'),source_sha=sha(Path(__file__)),table_sha=sha(Y/'gauntff.dat'),mp_dps=80,scope='independent low-temperature original provider primal plus full spectral split, selected actual tiny HeIII directions')
 (D/'MP_CHAIN.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
