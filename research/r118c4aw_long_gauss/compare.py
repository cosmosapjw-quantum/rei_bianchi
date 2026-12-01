import numpy as np
def finite_error(v,ref,tol):
    err=abs(v-ref);return err<=tol,err
def survival(e,n,r1,r2,cut):
    mid=e*r1;return np.array([n[mid>=cut].sum(),n[mid*r2>=cut].sum()])
