import numpy as np
from compare import finite_error,survival
E=np.array([13.6,14.11286329]);n=np.array([1e-13,1e-7])
r=.999999
a=survival(E,n,r,r,13.6);b=survival(np.array([n@E/n.sum()]),np.array([n.sum()]),r,r,13.6)
assert np.max(abs((b-a)-n[0]))<1e-22
assert finite_error(1.1,1.,.2)==(True,abs(1.1-1.))
assert finite_error(1.1,1.,.05)[0]==False
print('sequential cutoff and matched finite-error test passed')
