import numpy as np
def gauss2(t,p):
    t=np.asarray(t,float);p=np.asarray(p,float);p=p/p.sum()
    m=p@t;v=p@((t-m)**2);w=p@((t-m)**3)
    if v<=0:raise ValueError('degenerate measure')
    J=np.array([[m,np.sqrt(v)],[np.sqrt(v),m+w/v]])
    x,Q=np.linalg.eigh(J);return x,Q[0]**2
def forecast_survival(e,n,r1,r2,cut):
    mid=e*r1;return np.array([n[mid>=cut].sum(),n[mid*r2>=cut].sum()])
