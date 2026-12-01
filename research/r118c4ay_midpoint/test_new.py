from midpoint_math import photon
import math
n,m,ev=photon(1.,.4)
assert n>0 and abs(n+ev-1)<1e-14 and abs(m-.5*(1+n))<1e-14
try:photon(1.,2.1)
except ValueError:pass
else:raise AssertionError('negative stock not refused')
e=[]
for k in [8,16,32]:
 q=1.
 for _ in range(k):q=photon(q,1/k)[0]
 e.append(abs(q-math.exp(-1)))
assert 1.99<math.log2(e[1]/e[2])<2.01
print('midpoint positivity, ledger and scalar order passed')
