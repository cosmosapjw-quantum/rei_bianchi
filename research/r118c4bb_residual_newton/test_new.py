from residual_math import energy_residual,budget
s,g=energy_residual([1e-12,-2e-12,1e-13,2e-13],.08)
assert abs(s)<=g and g>1e-12
assert abs(budget(1e-9,1,8)*8-1e-9)<1e-24
assert budget(1e-9,0,8)==0
print('gross energy residual and allocation passed')
