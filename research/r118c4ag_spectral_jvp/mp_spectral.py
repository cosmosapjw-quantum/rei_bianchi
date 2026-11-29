"""Independent MP75 primal secants on actual captured spectral state.
Selected tiny cross-response components that binary64 native subtraction cannot resolve.
"""
from pathlib import Path
import numpy as np,mpmath as m,json,hashlib,math
D=Path(__file__).resolve().parent
m.mp.dps=75
def mf(x):return m.mpf(float(x))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 z=np.load(D/'SPECTRAL.npz');s=json.loads((D/'SPECTRAL.json').read_text());g=[]
 for l in (D/'gauntff.dat').read_text().splitlines():
  a=l.split('#')[0].split()
  if len(a)==81:g.append(list(map(lambda x:mf(float(x)),a)))
  if len(g)==146:break
 assert len(g)==146
 pars={}
 for l in (D/'capture_NATIVE.log').open():
  a=l.strip().split(',')
  if a[0]=='C4AG_SPEC':pars[int(a[1])]=list(map(lambda x:mf(float(x)),a[2:9]))
 C=mf(13.605693122994);kb=mf(8.617333262145e-5);tw=mf(.2);ln10=m.log(10);f15=15/m.pi**4
 def gaunt(g2,u):
  a=(m.log(g2)/ln10+6)/tw;b=(m.log(u)/ln10+16)/tw
  assert 0<=a<=80 and 0<=b<=145
  i=min(int(a),79);j=min(int(b),144);a-=i;b-=j
  return (1-b)*((1-a)*g[j][i]+a*g[j][i+1])+b*((1-a)*g[j+1][i]+a*g[j+1][i+1])
 # fixed source integration grid, use exact represented original q values
 l0=math.log(1e-10);dl0=(math.log(60)-l0)/2048
 q=[mf(math.exp(l0+dl0*i)) for i in range(2049)];ww=[1 if i in [0,2048] else 2 if i%2==0 else 4 for i in range(2049)]
 rows=[]
 for id in [131]:
  x,d0,cov,_=[list(map(mf,q)) for q in z[f'{id}_state'].T];t,tc,f,b,bb,clk,dl=pars[id];fp=[1/m.expm1(q) for q in x];ci=[q**3*dl for q in x];phase=[bb*f15*q**4*dl for q in x]
  def run(j,p):
   tt=t;ff=f;B=b;clock=clk
   if j==1:ff+=p*f*(1-f)
   if j==2:B*=1+p
   if j==3:clock*=1+p
   d=d0.copy();theta=tt/tc
   def sweep(par,dt):
    E=[]
    for i in range(par,len(x)-1,2):
     j=i+1;xi=x[i];xj=x[j];dx=xj-xi;u=d[i];v=d[j];fi=fp[i]+u;fj=fp[j]+v;assert fi>=0 and fj>=0
     dd=dx/theta;q=m.exp(-dd);b=-m.expm1(-dd);g=(xi*xj)**2*dd/(dx*b);j0=-g*fp[i]*(1+fp[j])*m.exp(-dx)*m.expm1(dx*(1-1/theta));extra=g*b*cov[i]
     flux=extra+j0+g*((1+b*fp[i])*v+(-q+b*fp[j])*u+b*u*v);mass=ci[i]*fi+ci[j]*fj;aa=g*b/(ci[i]*ci[j]);bc=g*(-(1+b*fi)/ci[j]+(-q+b*fj)/ci[i]);bt=g*(-1/ci[j]-q/ci[i]+b*mass/(ci[i]*ci[j]));cc=g*mass/ci[j]
     disc=m.sqrt(bt*bt+4*aa*cc+4*aa*extra);z=-m.expm1(-disc*dt);den=disc*(2-z)-bc*z;tr=2*flux*z/den;assert -ci[i]*fi<=tr<=ci[j]*fj
     d[i]+=tr/ci[i];d[j]-=tr/ci[j];E.append(-bb*f15*dx*tr)
    return m.fsum(E)
   def comp():return sweep(0,clock/4)+sweep(1,clock/2)+sweep(0,clock/4)
   E1=comp();g2=C/(kb*tt);mix=lambda q:(1-ff)*gaunt(g2,q)+ff*gaunt(4*g2,q)
   gn=m.fsum(w*q*m.exp(-q)*mix(q) for w,q in zip(ww,q))*mf(dl0)/3;E=[]
   for i,xi in enumerate(x):
    u=tc/tt*xi;g=mix(u);amp=B/gn*u*g*dl;tau=amp*(-m.expm1(-u))/phase[i];delta=(1/m.expm1(u)-fp[i]-d[i])*(-m.expm1(-tau));d[i]+=delta;E.append(phase[i]*delta)
   E2=m.fsum(E);E3=comp();return [E1,E2,E3]
  for j in [1,2,3]:
   deriv=z[f'{id}_{j}_der']
   for ep in [m.mpf('1e-5'),m.mpf('1e-8')]:
    a=run(j,-ep);b0=run(j,ep);ref=[(b-a)/(2*ep) for a,b in zip(a,b0)];err=[float(abs(mf(d)-v)/max(abs(v),m.mpf('1e-300'))) for d,v in zip(deriv,ref)]
    row=dict(id=id,direction=j,epsilon=float(ep),mp_derivative=list(map(float,ref)),binary64_analytic=deriv.tolist(),relative=err);rows.append(row);print(row,flush=True)
 (D/'MP_SPECTRAL.json').write_text(json.dumps(dict(rows=rows,spectral_sha=sha(D/'SPECTRAL.npz'),table_sha=sha(D/'gauntff.dat'),scope='selected actual state, independent high precision primal central differences on fixed Gaunt cells; no chemistry-provider derivative'),indent=2)+'\n')
if __name__=='__main__':main()
