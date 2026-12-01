import numpy as np
from crossing import gauss2,forecast_survival
t=np.array([-.8,-.1,.4,.9]);p=np.array([.2,.3,.4,.1]);x,w=gauss2(t,p)
assert (w>0).all() and min(x)>-1 and max(x)<1
assert max(abs(w@x**k-p@t**k) for k in range(4))<1e-14
e=np.array([13.6,14.112863291954785]);n=np.array([1e-14,1e-8]);r=.999999
u=forecast_survival(e,n,r,r,13.6);v=forecast_survival(np.array([n@e/n.sum()]),np.array([n.sum()]),r,r,13.6)
assert np.allclose(v-u,n[0],rtol=1e-8,atol=1e-23)
print('Jacobi and cutoff tests passed')
