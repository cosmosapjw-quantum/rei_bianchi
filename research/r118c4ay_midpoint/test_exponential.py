from midpoint_math import exponential
for t in [0.,1e-12,1e-5,.001,.1,2.,100.,1000.]:
 for src in [False,True]:
  n,m,e=exponential(1.,t,src)
  assert n>=0 and m>=0 and e>=0 and abs(n+e-1)<3e-13,(t,src,n,e)
print('fitted exponential stock and source event balances passed')
