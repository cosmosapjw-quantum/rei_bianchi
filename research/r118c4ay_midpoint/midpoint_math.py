import math
def photon(n,t):
    if not 0<=t<=2 or n<0:raise ValueError('midpoint positivity domain')
    return n*(1-t/2)/(1+t/2),n/(1+t/2),t*n/(1+t/2)
def exponential(n,t,source=False):
    if t<0 or n<0:raise ValueError('exponential domain')
    if t<1e-3:
        p1=1-t/2+t*t/6-t**3/24+t**4/120
        p2=.5-t/6+t*t/24-t**3/120+t**4/720
    else:
        p1=-math.expm1(-t)/t;p2=(1-p1)/t
    avg=n*(p2 if source else p1);end=n*(p1 if source else math.exp(-t))
    return end,avg,t*avg
