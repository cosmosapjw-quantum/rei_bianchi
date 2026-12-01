import math
def accept(e,tol):
    return math.isfinite(e) and 0<=e<=tol
def factor(e,tol,p):
    if e==0:return 2.
    if not math.isfinite(e) or e<0:return .25
    return min(2.,max(.25,.85*(tol/e)**(1/(p+1))))
