import numpy as np
from scipy.integrate import quad
from numpy.polynomial.legendre import leggauss
from phenomenology import S, primitive, phi, BG, ray_map, deposit, inverse_gamma, tau
def close(x,y,tol=1e-12):
 assert np.max(np.abs(np.asarray(x)-np.asarray(y)))<tol,(x,y)
def main():
 close(S(9.,9.,2.),.5)
 close(S(9.+np.arange(5),9.,2.)+S(9.-np.arange(5),9.,2.),1)
 close(primitive(14,9,2)-primitive(4,9,2),5)
 close(quad(lambda y:S(y,9,2),4,14)[0],5)
 for t in [0.,1e-12,1e-5,.1,10.,1000.]:
  p1,p2=phi(t);close(np.exp(-t)+t*p1,1)
  close(p1+t*p2,1);assert p1>=0 and p2>=0
 for b in [-.2,0,.2]:
  mu,w=leggauss(128)
  r,m,j=ray_map(.1,0,.2,b,mu)
  close(w@j,2,1e-11)
  r2,m2,_=ray_map(.2,b,.3,2*b,m)
  r3,m3,_=ray_map(.1,0,.3,2*b,mu)
  close(r*r2,r3);close(m2,m3)
  close(r*np.sqrt(1-m*m),.5*np.exp(b)*np.sqrt(1-mu*mu))
 bg=BG(.01)
 for a in [.05,.1,.2]:
  h,s=bg.hs(a)
  close((h*h-s*s)/BG(0).hs(a)[0]**2,1)
  close(bg.b(a),-BG(-.01).b(a))
  close(bg.time(a)/BG(-.01).time(a),1)
 p=deposit(18.,15.,20.);close(sum(p),1);close(np.dot(p,[15,20]),18.)
 close(np.dot(p,(np.array([15,20])-18)**2),6.)
 close(inverse_gamma(.4,.04,.1,.0),.08/.6)
 assert tau(bg,lambda a:1.,.1,.2)>0
 print("C1 exact identities: PASS")
if __name__=='__main__':main()
