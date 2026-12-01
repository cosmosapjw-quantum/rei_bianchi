from time_math import refine
r=refine([.51,.4525,.425625,.41265625])
assert len(r['orders'])==2 and abs(r['richardson'][-1]-.4)<abs(.41265625-.4)
assert r['orders'][-1]>1
print('scalar Richardson and observed-order regression passed')
